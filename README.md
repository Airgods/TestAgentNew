# TestAgent

轻量级分层 Agent 框架：OpenAI 兼容 Chat Completions + Function Calling + SQLite 会话持久化（FTS5 检索）+ 沙箱内文件/终端工具 + 动态 System Prompt + 流式输出 + 可选 HITL。

**当前架构承载**：~500 DAU（保守），硬上限 ~2,000 DAU。100 万 DAU 需完成 Phase 5 完整改造（约 10 周）。详见 [§ 容量评估](#容量评估量化分析) 与 [§ 中间件架构分析](#中间件架构分析)。

包管理与运行使用 [uv](https://docs.astral.sh/uv/)。

---

## 当前能力


| 模块                                       | 状态  | 说明                                                                        |
| ---------------------------------------- | --- | ------------------------------------------------------------------------- |
| 编排中枢 `Agent.run_turn`                    | ✅   | LLM ↔ 工具多轮循环，串行执行 tool_calls，配对 `tool_call_id`                            |
| OpenAI Transport                         | ✅   | `OpenAIChatTransport`（非流式 + 流式）                                           |
| 流式输出                                     | ✅   | `stream_complete()` + `STREAM=true`，`accumulate_openai_stream` 归一化多 chunk |
| PromptBuilder                            | ✅   | 按 toolset / 工具 / 沙箱动态生成 system，非空 `SYSTEM_MESSAGE` 跳过 Builder             |
| 工具组 `phase1`                             | ✅   | `calculate`, `get_utc_time`                                               |
| 工具组 `dev`                                | ✅   | phase1 + `run_command`, `read_file`, `write_file`, `list_dir`             |
| 路径沙箱                                     | ✅   | 所有文件 / 终端操作限制在 `AGENT_HOME` 内                                             |
| 终端命令加固                                   | ✅   | `shell=False`、元字符拦截、命令白名单 + `argv` 回传                                     |
| SQLite 持久化                               | ✅   | `$AGENT_HOME/sessions.db`：`sessions` + `messages` + `messages_fts`        |
| 上下文裁剪                                    | ✅   | `build_messages_for_model()` 保留尾部 N 条 + 系统 recap，配置见 `CONTEXT_*`          |
| FTS5 会话检索                                | ✅   | `memory_search` 工具，模型可跨 / 单 session 关键词召回旧消息（虚表不支持时静默跳过）                  |
| `PERSIST=false`                          | ✅   | `NullMemoryProvider`，纯内存模式                                                |
| 多 Provider 工厂                            | ✅   | `PROVIDER=openai                                                          |
| Anthropic Transport                      | ⏳   | 占位，未实现 Messages API 适配（`factory.py` 已留分支）                                 |
| Human-in-the-loop（关键工具）                  | ⏳   | `Approver` 抽象未落地（Phase 3 计划）                                              |
| `memory_tool` 长期记忆                       | ⏳   | `tools/memory_tool.py` 占位（Phase 3 计划）                                     |
| `gateway/` / `acp_adapter/` / `plugins/` | ⏳   | 空目录（Phase 4 计划）                                                           |
| **DAU 承载** | 500 | 当前架构（单进程 + SQLite），详见 § 容量评估                                            |
| **分布式追踪 / 任务队列 / 缓存** | ⏳ | Phase 5 M1 引入，详见 § 中间件架构分析                                            |


---

## 架构总览

按 **六层单向依赖** 组织：上层只调用下层，同层模块通过组合根装配，运行时由 `Agent.run_turn` 统一调度。

### 1. 逻辑分层

```mermaid
flowchart TB
    L1["L1 接入层<br/>cli · gateway ⏳ · acp_adapter ⏳"]
    L2["L2 组合层<br/>config · agent_factory · toolsets"]
    L3["L3 编排层 agent/<br/>Agent · SessionStore · ToolExecutor<br/>MemoryManager · PromptBuilder · ContextBuilder"]
    L4T["L4 模型端口 agent/transports/<br/>ChatTransport · openai_streaming"]
    L4M["L4 存储端口 agent/memory/<br/>MemoryProvider → SQLite / Null"]
    L5["L5 能力层 tools/<br/>Registry · handlers · path_sandbox · backends"]
    L6["L6 基础设施<br/>OpenAI 兼容 API · SQLite · subprocess / fs"]
    L1 --> L2 --> L3
    L3 --> L4T --> L6
    L3 --> L4M --> L6
    L3 --> L5 --> L6
```



**依赖约束：** `tools/` 不 import `agent/`；`transports/` 不 import `tools/`；`agent/memory/` 不 import `agent/transports/`。

### 2. 组合根装配顺序

`agent_factory.build_agent()` 按固定顺序构造对象图，避免循环依赖：

```mermaid
flowchart LR
    S1["① load_config"] --> S2["② build_registry<br/>toolsets → Registry<br/>+ FTS5 时追加 memory_search"]
    S2 --> S3["③ resolve_system_message<br/>PromptBuilder 或 SYSTEM_MESSAGE"]
    S3 --> S4["④ load_session<br/>set_system_message"]
    S4 --> S5["⑤ build_transport<br/>OpenAIChatTransport"]
    S5 --> S6["⑥ new Agent"]
```



### 3. 运行时依赖图

`Agent` 构造完成后，运行时只与以下四个协作对象交互：

```mermaid
flowchart TB
    AGENT["Agent.run_turn"]

    AGENT --> CB["ContextBuilder<br/>_model_view(): 选窗 + recap"]
    AGENT --> T["ChatTransport<br/>complete / stream_complete"]
    AGENT --> SS["SessionStore<br/>messages 读写"]
    AGENT --> EX["ToolExecutor<br/>tool_calls → tool 消息"]
    AGENT --> MM["MemoryManager<br/>回合结束 persist"]

    EX --> REG["ToolRegistry.dispatch"]
    MM --> SQL["SQLiteMemoryProvider"]
    T --> API["OpenAI 兼容 API"]
```



### 4. 工具执行链（dev 工具组）

工具调用为单向流水线，无回流：

```mermaid
flowchart LR
    A["ToolExecutor"] --> B["Registry.dispatch"]
    B --> C["handler<br/>terminal_tool / file_tools / search_tool"]
    C --> D["path_sandbox / command_policy"]
    D --> E["backend<br/>terminal_local / filesystem / SQLiteMemoryProvider.search"]
    E --> F["AGENT_HOME / sessions.db"]
```



---

## 运行时架构

### 5. 启动流程

```mermaid
flowchart TD
    Start(["cli.py 启动"]) --> CFG["load_config()"]
    CFG --> FACT["build_agent()"]

    FACT --> R["build_registry"]
    R --> R1["register_toolset(phase1|dev)"]
    R1 --> R2{"persist 且 FTS5 可用?"}
    R2 -- 是 --> R3["+ register_search_tool"]
    R2 -- 否 --> R4["跳过 memory_search"]

    R3 --> P["resolve_system_message"]
    R4 --> P
    P --> P1["PromptBuilder 或 SYSTEM_MESSAGE"]

    P1 --> M{"persist?"}
    M -- 是 --> M1["load_session + set_system_message"]
    M -- 否 --> M2["NullMemoryProvider / 内存"]
    M1 --> TR["OpenAIChatTransport"]
    M2 --> TR
    TR --> DONE["Agent 就绪"]
```



**组装结果（内存对象图）：**

```text
Agent
├── _transport         → OpenAIChatTransport
├── _registry          → ToolRegistry
├── _session           → SessionStore | None
├── _memory_manager    → MemoryManager | None
├── _tools             → registry.get_definitions()
├── _executor          → ToolExecutor
├── _context_window    → CONTEXT_WINDOW_MESSAGES
└── _context_summary_after → CONTEXT_SUMMARY_AFTER
```

### 6. 单轮对话时序

```mermaid
sequenceDiagram
    participant CLI as cli.py
    participant Agent as Agent
    participant Store as SessionStore
    participant CB as ContextBuilder
    participant Transport as ChatTransport
    participant API as LLM API
    participant Exec as ToolExecutor
    participant Reg as ToolRegistry
    participant DB as SQLite

    CLI->>Agent: run_turn(user_msg)
    Agent->>Store: append_user

    loop max_iterations
        Agent->>CB: _model_view() 选取窗口
        CB-->>Agent: messages 子集
        Agent->>Transport: complete / stream_complete
        Transport->>API: chat.completions.create
        API-->>Transport: AssistantMessage
        Transport-->>Agent: content + tool_calls?

        alt 含 tool_calls
            Agent->>Store: append assistant
            Agent->>Exec: execute(tool_calls)
            Exec->>Reg: dispatch(name, args) × N
            Reg-->>Agent: N 条 tool 消息
            Agent->>Store: append tool × N
        else 最终文本
            Agent->>Store: append assistant
            Agent->>DB: save_session (full messages)
            Agent-->>CLI: return
        end
    end
```



> `STREAM=true` 时，仅在最终文本轮通过 `on_token` 回调逐 token 输出；工具轮不走终端流式。  
> 上下文裁剪见下文 §9，`tools` 仍为 registry **全量定义**。

### 7. Prompt 与 Tools 的分工


| 渠道                   | 内容                           | 来源                                        |
| -------------------- | ---------------------------- | ----------------------------------------- |
| `messages[0]` system | 角色、工具概览、沙箱规则                 | `prompt_builder.py` 或 `SYSTEM_MESSAGE` 覆盖 |
| `tools` 参数           | 机器可读 schema（name、parameters） | `registry.get_definitions()`              |


两者同时发给模型，职责不重叠。

### 8. 磁盘布局

```text
AGENT_HOME/                    # 默认 ~/.testagent，配置 AGENT_HOME 可改
├── sessions.db                # SQLite：sessions + messages + messages_fts
└── （dev 工具创建的文件）
```

### 9. 上下文裁剪 & FTS5 会话检索

SQLite 始终保留**全量** `messages`；`Agent.run_turn` 在调用模型前用 `agent/context_builder.build_messages_for_model()` 选取一个窗口：

- 保留原 `system` 消息（不动）
- 末尾保留 `CONTEXT_WINDOW_MESSAGES` 条（默认 30）
- 较早的消息折叠成一条 `role: system` 的 recap，紧跟在主 system 之后
- `CONTEXT_SUMMARY_AFTER` 控制是否注入 recap（默认 12；设 0 等同关闭）

```text
[ system ] ──▶ [ recap? ] ──▶ [ tail N messages ]
```

裁剪只影响**本次发往模型的 `messages`**，持久化与工具结果回放都不变。

FTS5 全文检索：

- `agent/memory/sqlite_provider.py` 在 `messages` 表同库创建 `messages_fts` 虚表（`unicode61` 分词）
- `SQLiteMemoryProvider.search(query, session_id=None, limit=8)` 返回 `[(session_id, seq, snippet)]`
- 装配阶段在持久化开启 + FTS5 可用时，自动向 `phase1` / `dev` 工具组**追加** `memory_search` 工具：

```json
{
  "query": "AGENT_HOME",
  "session_id": "default",
  "hits": [
    {"session_id": "default", "seq": 3, "snippet": "[AGENT_HOME] holds sessions.db and tools."}
  ]
}
```

- 若 SQLite 编译时未启用 FTS5（`sqlite_compileoption_used('ENABLE_FTS5')=0`），`memory_search` 自动跳过注册，搜索结果恒为空——所有调用方无需感知。
- 索引只覆盖 `content`（user / assistant 文本），`tool_calls` 等 extra JSON 不入索引。
- 当前同步是**手工 DELETE+重写**（`save()` 全量覆盖），不是触发器；详见「后续开发计划」p3f。

---

## 环境要求

- **Python 3.10+**
- [uv](https://docs.astral.sh/uv/)
- OpenAI 兼容 API（OpenAI / MiniMax / DeepSeek 等）

### 安装 uv

```powershell
# Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

---

## 快速开始

### 1. 安装依赖

```bash
cd TestAgent
uv sync
```

### 2. 配置 `.env`

```bash
cp .env.example .env   # Windows: Copy-Item .env.example .env
```

```env
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.openai.com/v1
DEMO_MODEL=gpt-4o-mini

# 可选
TOOLSET=dev
AGENT_HOME=./workspace
SESSION_ID=default
# SYSTEM_MESSAGE=          # 留空则由 PromptBuilder 自动生成
STREAM=true                # 流式输出
PERSIST=true               # 关闭则纯内存
CONTEXT_WINDOW_MESSAGES=30
CONTEXT_SUMMARY_AFTER=12
TERMINAL_ALLOWED_COMMANDS=make,cargo
```

MiniMax 示例：

```env
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.minimaxi.com/v1
DEMO_MODEL=MiniMax-M3
```

### 3. 启动

```bash
uv run python cli.py
uv run python cli.py "17 乘 23 是多少？"
```

---

## 配置项


| 字段                        | 环境变量                          | 默认值            | 说明                                 |
| ------------------------- | ----------------------------- | -------------- | ---------------------------------- |
| `model`                   | `DEMO_MODEL` / `OPENAI_MODEL` | `gpt-4o-mini`  | 模型名                                |
| `toolset`                 | `TOOLSET`                     | `phase1`       | `phase1` 或 `dev`                   |
| `session_id`              | `SESSION_ID`                  | `default`      | SQLite 会话 ID                       |
| `agent_home`              | `AGENT_HOME`                  | `~/.testagent` | 工作区 + 数据库目录                        |
| `system_message`          | `SYSTEM_MESSAGE`              | （空）            | 非空时覆盖 PromptBuilder                |
| `stream`                  | `STREAM`                      | `false`        | `true` / `1` / `yes` 开启流式          |
| `persist`                 | `PERSIST`                     | `true`         | 关闭后启用 `NullMemoryProvider`         |
| `context_window_messages` | `CONTEXT_WINDOW_MESSAGES`     | `30`           | 发给模型的尾部消息数；`<=0` 关闭裁剪              |
| `context_summary_after`   | `CONTEXT_SUMMARY_AFTER`       | `12`           | recap 注入阈值；`0` 关闭 recap            |
| `provider`                | `PROVIDER`                    | `openai`       | `openai` / `minimax` / `anthropic` |
| `max_iterations`          | —                             | `12`           | 单轮最大工具循环次数                         |
| API Key (OpenAI/MiniMax)  | `OPENAI_API_KEY`              | （必填）           | OpenAI 兼容端点通用                      |
| API Key (Anthropic)       | `ANTHROPIC_API_KEY`           | （必填）           | 仅在 `PROVIDER=anthropic` 时使用        |
| API URL                   | `OPENAI_BASE_URL`             | vendor 默认      | 覆盖 vendor 默认 base_url              |
| 终端白名单                     | `TERMINAL_ALLOWED_COMMANDS`   | 默认             | 逗号分隔，追加可执行文件名                      |


### 工具组


| Toolset  | 工具                                                            |
| -------- | ------------------------------------------------------------- |
| `phase1` | `calculate`, `get_utc_time`                                   |
| `dev`    | phase1 + `run_command`, `read_file`, `write_file`, `list_dir` |
| 任意       | 持久化开启 + FTS5 可用 → 自动追加 `memory_search`                        |


---

## 目录结构

```text
test-Agent/
├── README.md
└── TestAgent/
    ├── cli.py                          # 入口：REPL，支持 STREAM
    ├── agent_factory.py                # 组装：registry + memory + transport + Agent
    ├── config.py                       # 配置 + .env 自动加载
    ├── model_tools.py                  # registry → API tools JSON
    ├── toolsets.py                     # phase1 / dev 工具组 + search_tool 注入
    ├── agent/
    │   ├── conversation_loop.py        # Agent.run_turn 主循环
    │   ├── session_store.py            # 内存消息列表 + set_system_message
    │   ├── tool_executor.py            # 执行 tool_calls（N → N 配对 tool_call_id）
    │   ├── prompt_builder.py           # 动态 system prompt
    │   ├── context_builder.py          # 上下文窗口裁剪 + recap
    │   ├── chat_completion_helpers.py  # assistant/tool 消息序列化
    │   ├── memory_manager.py           # load/save 协调
    │   ├── memory_provider.py          # ABC
    │   ├── memory/
    │   │   ├── sqlite_provider.py      # SQLite + FTS5 messages_fts + search()
    │   │   └── null_provider.py        # PERSIST=false 占位
    │   └── transports/
    │       ├── base.py                 # ChatTransport + stream_complete + ToolCall/FunctionCall
    │       ├── chat_completions.py     # OpenAIChatTransport（非流式 + 流式）
    │       ├── openai_streaming.py     # accumulate_openai_stream（多 chunk 归一化）
    │       ├── minimax.py              # 已实现，factory 未接入
    │       ├── factory.py              # 已实现，agent_factory 未接入
    │       └── anthropic.py            # 占位
    ├── tools/
    │   ├── registry.py                 # ToolRegistry.register / dispatch
    │   ├── path_sandbox.py             # AGENT_HOME 沙箱
    │   ├── command_policy.py           # 终端元字符 + 白名单
    │   ├── terminal_tool.py            # run_command
    │   ├── file_tools.py               # read_file / write_file / list_dir
    │   ├── search_tool.py              # memory_search（FTS5 包装）
    │   ├── memory_tool.py              # 占位
    │   └── backends/
    │       ├── terminal_local.py       # shell=False + argv 回传
    │       └── filesystem.py
    ├── gateway/                        # Phase 4（空）
    ├── plugins/                        # Phase 4（空）
    ├── acp_adapter/                    # Phase 4（空）
    └── tests/                          # 37 个用例（test_*）
```

---

## 运行测试

```bash
cd TestAgent
uv run pytest tests/ -v
```

---

## 后续开发计划

对齐 Hermes / AIAgent 分层：入口层 → 编排中枢 → Transport / Tools / Session。

### 进度总览

```mermaid
gantt
    title TestAgent 路线图
    dateFormat YYYY-MM-DD
    axisFormat %m/%d

    section Phase1
    主循环 + Registry + OpenAI + CLI       :done, p1, 2026-06-01, 2026-06-16

    section Phase2
    SQLite + dev toolset + 沙箱             :done, p2a, 2026-06-16, 5d
    PromptBuilder                          :done, p2b, 2026-06-16, 2d
    流式输出                                :done, p2c, 2026-06-16, 2d
    终端命令加固                              :done, p2e, 2026-06-18, 2d
    接入 transports/factory 多 Provider    :done, p2d, 2026-06-25, 2d

    section Phase3
    上下文窗口裁剪 / 摘要压缩                  :done, p3a, 2026-06-24, 3d
    FTS5 会话检索（可选）                      :done, p3d, 2026-06-24, 2d
    HITL（关键工具确认）                       :p3e, after p2e, 5d
    memory_tool 长期记忆                    :p3c, after p3e, 7d
    FTS5 触发器化（增量写入）                   :p3f, after p3d, 2d
    Anthropic Transport 完整实现            :p3b, after p2d, 7d

    section Phase4
    gateway HTTP/WebSocket                :p4a, after p3c, 14d
    acp_adapter 协议适配                    :p4b, after p4a, 7d
    plugins + MCP 动态工具                  :p4c, after p4b, 14d
    用户体系 / Gateway 鉴权                   :p4d, after p4c, 7d
    HITL 跨入口统一（CLI/Gateway/ACP）         :p4e, after p3e, 5d

    section Phase5 - 存储层
    Postgres 适配                          :p5a, 2026-08-01, 7d
    Redis 热会话缓存                        :p5b, after p5a, 5d
    FTS5 → Elasticsearch                  :p5c, after p5a, 10d
    连接池 + 健康检查                        :p5d, after p5a, 2d
    数据迁移工具 (sqlite2pg)                  :p5e, after p5a, 5d

    section Phase5 - 计算层
    asyncio 全链路改造                       :p5f, 2026-08-01, 10d
    任务队列 (ARQ)                          :p5g, after p5f, 7d
    流式 SSE/WebSocket                    :p5h, after p5f, 5d
    上下文窗口优化                            :p5i, after p5f, 5d
    熔断 + 重试                            :p5j, after p5f, 3d

    section Phase5 - Provider 层
    连接池 + 限流                          :p5k, after p5f, 5d
    智能路由                              :p5l, after p5k, 5d
    响应缓存                              :p5m, after p5b, 3d

    section Phase5 - HITL 异步化
    Approver 异步化                        :p5n, after p5f, after p5h, 5d
    超时 + 默认策略                          :p5o, after p5n, 3d

    section Phase5 - 部署与可观测
    Docker + K8s                          :p5p, after p5f, 5d
    APM + 日志                            :p5q, 2026-08-01, 5d
    API 网关                              :p5r, after p5p, 5d
    压测 + 调优                            :p5s, after p5r, 5d
```



### Phase 2 剩余（近期 1 周）


| 任务            | 文件                                                       | 目标                                                                                                                          |
| ------------- | -------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Provider 工厂接入 | `config.py`, `agent_factory.py`, `transports/factory.py` | ✅ 已完成：`ModelProvider` 枚举 + `_PROVIDER_DEFAULTS` 表 + `build_transport(config)` 派发；`agent_factory` 删掉写死 `OpenAIChatTransport` |


### Phase 3（中期 3-4 周）

按下面顺序推进，前置完成后才进入下一项：


| 编号  | 任务                  | 关键改动                                                                                                                                 | 完成判据                                                 |
| --- | ------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------- |
| p3e | Human-in-the-loop   | 新增 `agent/approver.py` 抽象 `Approver.approve(name, args) -> bool`；`ToolExecutor` 执行前调用；CLI 实现 `ConsoleApprover`（y/N 输入）               | 跑 `write_file` 前 CLI 拦截，y 放行 / n 跳过                  |
| p3c | `memory_tool` 长期记忆  | 新 `agent/memory/memory_table.py`（用户级 / 主题级 key-value）；`tools/memory_tool.py` 提供 `memory_get/set/search`；`register_toolset` 注入        | 跨 session 保存偏好，CLI 重启后模型能 recall                     |
| p3f | FTS5 触发器化           | `messages` 表挂 `AFTER INSERT/DELETE/UPDATE` 触发器自动维护 `messages_fts`；`save()` 改为 **逐条 append + UPDATE 友好**，配合 p3c 的 `memory_tool` 编辑入口  | 删一条 message 后 `search()` 不再返回旧 hit；开启 p3c 后无手工同步代码残留 |
| p3b | Anthropic Transport | `transports/anthropic.py` 实现 `complete` + `stream_complete`；与 OpenAI 的 `tool_calls` / `tool_call_id` **双向转换**（tool_use 块 ↔ ToolCall） | `PROVIDER=anthropic` 跑通同一组工具测试                       |


> **为什么先 HITL 再 memory_tool**：HITL 落地点是 `ToolExecutor` 单点改动；memory_tool 写库时同样会经过 `ToolExecutor`，复用同一个 Approver 接口零成本。  
> **为什么 p3f 排在 p3c 之后**：只有 p3c 引入"修改/删除单条消息"的需求，触发器才有意义；否则手工同步已经够用。

### Phase 4（远期 6 周+）


| 编号  | 任务               | 说明                                                                               |
| --- | ---------------- | -------------------------------------------------------------------------------- |
| p4a | `gateway/`       | HTTP / WebSocket 多客户端；复用 `agent_factory.build_agent()`；`user_id → session_id` 路由 |
| p4b | `acp_adapter/`   | ACP 协议入口                                                                         |
| p4c | `plugins/` + MCP | 动态工具注册到 registry（`registry.register_external(name, schema, handler)` 钩子）         |
| p4d | 用户体系 / 鉴权        | Gateway 层 token 校验；CLI 可选 `--user`                                               |
| p4e | HITL 跨入口统一       | Gateway 走 WebSocket 推 confirm；ACP 走协议原语；CLI 走 stdin；同一 `Approver` 接口             |


---

## Phase 5：高并发架构演进（目标 100 万 DAU）

### 目标


| 指标          | 当前   | 目标                 |
| ----------- | ---- | ------------------ |
| **DAU**     | ~100 | 1,000,000          |
| **峰值 QPS**  | ~20  | 12,000             |
| **P50 延迟**  | 2-5s | < 800ms            |
| **P99 延迟**  | -    | < 2,500ms          |
| **可用性 SLA** | 单点   | 99.95%（年宕机 < 4.4h） |
| **单日消息量**   | 数千   | 5,000 万+           |
| **LLM 成本**  | -    | < $0.05/会话         |


### 当前架构瓶颈

```text
Python Process (单进程)
├── Agent.run_turn (同步)            ← 网络 IO 阻塞 500-2000ms
├── ChatTransport (同步 HTTP)        ← 无连接池、无限流
├── ToolExecutor (串行)              ← 长任务饿死请求
├── SQLite (单文件写锁)              ← 写并发 ~100/s
└── SessionStore (进程内存)          ← 进程崩溃 = 全失
```

### 容量评估（量化分析）

DAU 承载 = **min**(各瓶颈上限) × 安全系数（0.5-0.7）。

| 瓶颈维度 | 单点上限 | 推算依据 | 当前 DAU 容量 |
|---------|---------|---------|--------------|
| **SQLite 写锁** | 1,000 | 100 ops/s ÷ 0.02 写/人/s | 1,000 |
| **Python 同步并发** | 3,000 | 50 worker × 60s ÷ 1 req/min/人 | 3,000 |
| **进程内存** | 10,000 | 1GB ÷ 100KB/人 | 10,000 |
| **OpenAI 限流** | 50,000 | API key 配额 | 50,000 |
| **取最小值** | 1,000 | SQLite 是最短板 | 1,000 |
| **× 50% 安全系数** | 500 | 应对 P99 尖刺 | **500** |
| **× 多进程 (×4)** | 2,000 | 仍受 SQLite 限制 | **2,000** |

> **当前架构真实承载：~500 DAU**（保守），**硬上限 ~2,000 DAU**。

#### 为什么 SQLite 是最短板？

| 事实 | 数据 | 来源 |
|------|------|------|
| SQLite 设计目标 | "嵌入式、单机、高并发不是目标" | 官方文档 |
| 当前实现 | 逐条 INSERT + DELETE（无事务） | `sqlite_provider.py` |
| 写并发 | ~100 ops/s | 实测 |
| 优化后（事务 + executemany） | ~10,000 ops/s | 50x 提升空间 |
| 100 万 DAU 需求 | 50,000 ops/s | 算式：1M × 0.05 写/s |

**关键洞察**：SQLite 不是"性能差"，是"设计目标不同"。百万 DAU 必须换 Postgres。

#### 为什么 Python 同步是次短板？

```python
# 当前 run_turn 串行执行
def run_turn(self, user_message):
    response = self._transport.complete(...)  # 阻塞 1-2s
    for tool_msg in self._executor.execute(...):  # 阻塞 N×tool 耗时
        self._session.append(tool_msg)
    self._persist_session()  # 阻塞 50ms
```

- 平均响应 2-5s/请求
- 单 worker 串行处理
- asyncio 改造后并发提升 10x（50 → 500）
- **asyncio 是杠杆点**：1 周代码改动换 10x 容量

#### 快速优化可达到的 DAU

| 优化 | 效果 | 工时 | 新 DAU 上限 |
|------|------|------|------------|
| 写合并（事务 + executemany） | 写并发 100 → 5,000 | 2d | 5,000 |
| 内存 LRU 缓存 | 减少 80% 读 | 2d | 10,000 |
| asyncio 异步化 | 并发 50 → 500 | 7d | 50,000 |
| **快速优化合计** | - | **2 周** | **50,000** |

#### 100 万 DAU 触发点

| DAU | 必须完成 |
|-----|---------|
| > 500 | 写合并 + 监控 |
| > 2,000 | Postgres 迁移 |
| > 10,000 | Redis 缓存 + 多 Worker |
| > 100,000 | K8s + ES + APM |
| > 500,000 | 智能路由 + 限流 |

### 5.1 进度总览（含 Phase 1-4）

```mermaid
gantt
    title TestAgent 路线图 (Phase 1-5)
    dateFormat YYYY-MM-DD
    axisFormat %m/%d

    section Phase1
    主循环 + Registry + OpenAI + CLI       :done, p1, 2026-06-01, 2026-06-16

    section Phase2
    SQLite + dev toolset + 沙箱             :done, p2a, 2026-06-16, 5d
    PromptBuilder                          :done, p2b, 2026-06-16, 2d
    流式输出                                :done, p2c, 2026-06-16, 2d
    终端命令加固                              :done, p2e, 2026-06-18, 2d
    接入 transports/factory 多 Provider    :done, p2d, 2026-06-25, 2d

    section Phase3
    上下文窗口裁剪 / 摘要压缩                  :done, p3a, 2026-06-24, 3d
    FTS5 会话检索（可选）                      :done, p3d, 2026-06-24, 2d
    HITL（关键工具确认）                       :p3e, after p2e, 5d
    memory_tool 长期记忆                    :p3c, after p3e, 7d
    FTS5 触发器化（增量写入）                   :p3f, after p3d, 2d
    Anthropic Transport 完整实现            :p3b, after p2d, 7d

    section Phase4
    gateway HTTP/WebSocket                :p4a, after p3c, 14d
    acp_adapter 协议适配                    :p4b, after p4a, 7d
    plugins + MCP 动态工具                  :p4c, after p4b, 14d
    用户体系 / Gateway 鉴权                   :p4d, after p4c, 7d
    HITL 跨入口统一（CLI/Gateway/ACP）         :p4e, after p3e, 5d

    section Phase5 - 存储层
    Postgres 适配                          :p5a, 2026-08-01, 7d
    Redis 热会话缓存                        :p5b, after p5a, 5d
    FTS5 → Elasticsearch                  :p5c, after p5a, 10d
    连接池 + 健康检查                        :p5d, after p5a, 2d
    数据迁移工具 (sqlite2pg)                  :p5e, after p5a, 5d

    section Phase5 - 计算层
    asyncio 全链路改造                       :p5f, 2026-08-01, 10d
    任务队列 (ARQ)                          :p5g, after p5f, 7d
    流式 SSE/WebSocket                    :p5h, after p5f, 5d
    上下文窗口优化                            :p5i, after p5f, 5d
    熔断 + 重试                            :p5j, after p5f, 3d

    section Phase5 - Provider 层
    连接池 + 限流                          :p5k, after p5f, 5d
    智能路由                              :p5l, after p5k, 5d
    响应缓存                              :p5m, after p5b, 3d

    section Phase5 - HITL 异步化
    Approver 异步化                        :p5n, after p5f, after p5h, 5d
    超时 + 默认策略                          :p5o, after p5n, 3d

    section Phase5 - 部署与可观测
    Docker + K8s                          :p5p, after p5f, 5d
    APM + 日志                            :p5q, 2026-08-01, 5d
    API 网关                              :p5r, after p5p, 5d
    压测 + 调优                            :p5s, after p5r, 5d
```



### 5.2 Phase 5 任务清单（19 项）

#### 存储层（Week 1-3）


| 编号  | 任务                   | 关键改动                                                                                         | 工时  | 前置  | 风险  |
| --- | -------------------- | -------------------------------------------------------------------------------------------- | --- | --- | --- |
| p5a | Postgres 适配          | `PostgresMemoryProvider`；`messages` 表按 `user_id` hash 分 16 区；索引 `(user_id, updated_at DESC)` | 7d  | -   | 中   |
| p5b | Redis 热会话缓存          | `SessionCache` 抽象；LRU + TTL 30min；写穿透                                                        | 5d  | p5a | 低   |
| p5c | FTS5 → Elasticsearch | ES 索引 `messages.content`；IK 分词；异步同步                                                          | 10d | p5a | 高   |
| p5d | 连接池                  | `asyncpg` 池 (`min=10, max=50`)；Redis `ConnectionPool`                                        | 2d  | p5a | 低   |
| p5e | 数据迁移工具               | `sqlite2pg`；双写 1 周；灰度；回滚                                                                     | 5d  | p5a | 高   |


#### 计算层（Week 4-6）


| 编号  | 任务          | 关键改动                                                                   | 工时  | 前置  | 风险  |
| --- | ----------- | ---------------------------------------------------------------------- | --- | --- | --- |
| p5f | asyncio 全链路 | `Agent.run_turn` → `async def`；`ChatTransport` await；`ToolExecutor` 并行 | 10d | -   | 高   |
| p5g | 任务队列 (ARQ)  | 长任务 (>3s) 入 ARQ；优先级；死信                                                 | 7d  | p5f | 中   |
| p5h | 流式 SSE/WS   | `stream_complete` → SSE；断线重连 + ACK；WS 双向（HITL）                         | 5d  | p5f | 中   |
| p5i | 上下文窗口优化     | LRU + 重要性评分；LLM 摘要；分页加载                                                | 5d  | p5f | 低   |
| p5j | 熔断 + 重试     | `pybreaker`；指数退避 (1/2/4/8s)；幂等                                         | 3d  | p5f | 低   |


#### Provider 层（Week 7）


| 编号  | 任务       | 关键改动                                    | 工时  | 前置  | 风险  |
| --- | -------- | --------------------------------------- | --- | --- | --- |
| p5k | 连接池 + 限流 | SDK 池化；令牌桶 (10 req/min/user)；全局 12K QPS | 5d  | p5f | 低   |
| p5l | 智能路由     | 成本/延迟/可用性评分；降级；A/B                      | 5d  | p5k | 中   |
| p5m | 响应缓存     | 相同 prompt 命中 (Redis)；TTL 1h；SimHash     | 3d  | p5b | 低   |


#### HITL 异步化（Week 8）


| 编号  | 任务           | 关键改动                                      | 工时  | 前置       | 风险  |
| --- | ------------ | ----------------------------------------- | --- | -------- | --- |
| p5n | Approver 异步化 | `async def approve()`；WS 推送；多端同步          | 5d  | p5f, p5h | 中   |
| p5o | 超时 + 默认策略    | HITL 超时 30s；`HITL_TIMEOUT=reject|approve` | 3d  | p5n      | 低   |


#### 部署与可观测性（Week 9-10）


| 编号  | 任务           | 关键改动                                      | 工时  | 前置  | 风险  |
| --- | ------------ | ----------------------------------------- | --- | --- | --- |
| p5p | Docker + K8s | 多阶段 Dockerfile；Helm；HPA (CPU>70%)；PDB     | 5d  | p5f | 中   |
| p5q | APM + 日志     | OTel trace；JSON → Loki；Prometheus；Grafana | 5d  | -   | 低   |
| p5r | API 网关       | Kong/Traefik；限流 (100 req/s/user)；TLS；灰度   | 5d  | p5p | 中   |
| p5s | 压测 + 调优      | Locust 100万虚拟用户；k6 12K QPS；瓶颈调优           | 5d  | 全部  | 低   |


### 5.3 目标架构

```mermaid
flowchart TB
    subgraph 接入层
        WEB[Web App]
        MOBILE[Mobile]
        CLI[CLI]
        API3[3rd API]
    end

    subgraph 网关层
        GW[API Gateway<br/>Kong/Traefik<br/>限流/鉴权/灰度]
    end

    subgraph 业务服务
        SYNC[Sync Service<br/>FastAPI<br/>P99 < 1.5s]
        STREAM[Stream Service<br/>SSE/WebSocket<br/>P99 < 2.5s]
    end

    subgraph 编排层
        ORCH[Agent Orchestrator<br/>asyncio<br/>K8s HPA 3-50 pods]
    end

    subgraph 能力层
        TRANSPORT[ChatTransport<br/>async SDK]
        TOOLS[ToolExecutor<br/>parallel]
        APPROVER[Approver<br/>WebSocket]
    end

    subgraph Provider 层
        LLM[LLM Provider<br/>OpenAI/Anthropic<br/>智能路由/限流/熔断]
    end

    subgraph 异步层
        QUEUE[Task Queue<br/>ARQ/Redis]
    end

    subgraph 数据层
        PG[(PostgreSQL<br/>16 分区<br/>主从复制<br/>PgBouncer)]
        REDIS[(Redis<br/>热会话/限流/缓存<br/>Sentinel)]
        ES[(Elasticsearch<br/>FTS 检索)]
    end

    subgraph 可观测性
        TRACE[OTel → Jaeger]
        METRIC[Prometheus → Grafana]
        LOG[JSON Logs → Loki]
    end

    WEB --> GW
    MOBILE --> GW
    CLI --> GW
    API3 --> GW
    GW --> SYNC
    GW --> STREAM
    SYNC --> ORCH
    STREAM --> ORCH
    ORCH --> TRANSPORT
    ORCH --> TOOLS
    ORCH --> APPROVER
    TRANSPORT --> LLM
    TOOLS --> QUEUE
    APPROVER -.WebSocket.-> STREAM
    ORCH --> REDIS
    ORCH --> PG
    PG --> ES
    ORCH -.trace.-> TRACE
    ORCH -.metric.-> METRIC
    ORCH -.log.-> LOG
```



### 5.4 单次对话数据流

```mermaid
sequenceDiagram
    participant U as 用户
    participant GW as API Gateway
    participant OR as Agent Orchestrator
    participant CB as ContextBuilder
    participant LLM as ChatTransport
    participant TE as ToolExecutor
    participant AP as Approver
    participant DB as Postgres
    participant RD as Redis

    U->>GW: 发送消息
    GW->>GW: 限流 + 鉴权
    GW->>OR: 路由
    OR->>RD: GET session:{id}
    alt 缓存命中
        RD-->>OR: 热会话
    else 缓存未命中
        OR->>DB: load_session
        DB-->>OR: 完整历史
    end
    OR->>CB: 裁剪窗口 + 摘要
    CB-->>OR: model_view
    OR->>LLM: async complete
    alt 文本响应
        LLM-->>OR: SSE 流
        OR-->>U: 增量推送
    else tool_calls
        OR->>TE: asyncio.gather
        TE->>AP: 高风险?
        AP-->>U: WebSocket 推送确认
        U-->>AP: 同意/拒绝
        AP-->>TE: 决策
        TE-->>OR: 工具结果
    end
    OR->>DB: save (异步)
    OR->>RD: setex (写穿透)
    OR-->>U: 完成
```



### 5.5 关键技术决策


| 决策点         | 方案                  | 理由                         |
| ----------- | ------------------- | -------------------------- |
| 消息队列        | ARQ (Redis-based)   | 轻量、原生 async、与 Redis 共用     |
| Postgres 驱动 | asyncpg             | 比 psycopg2 快 3-5x、原生 async |
| Web 框架      | FastAPI             | async-native、自动 OpenAPI    |
| 流式协议        | SSE + WebSocket     | SSE 简单单向、WS 双向 HITL        |
| 缓存策略        | Write-Through + TTL | 一致性优先                      |
| 熔断器         | pybreaker           | 轻量、async 支持                |
| APM         | OpenTelemetry       | 厂商中立、K8s 集成好               |
| 搜索引擎        | Elasticsearch       | FTS5 升级路径                  |
| 限流          | Redis 令牌桶 (Lua)     | 原子性、跨节点一致                  |


### 5.6 性能验证标准


| 阶段            | 验证方式            | 通过标准             |
| ------------- | --------------- | ---------------- |
| M1 (存储)       | pgbench 10K QPS | 写延迟 P99 < 50ms   |
| M2 (异步)       | Locust 1K 并发    | P99 < 1.5s、无 OOM |
| M3 (Provider) | k6 12K QPS      | 错误率 < 0.1%       |
| M4 (HITL)     | WebSocket 压测    | 推送延迟 < 200ms     |
| M5 (生产)       | 全链路压测           | 100万 DAU 模拟通过    |


### 5.7 风险矩阵


| 风险             | 概率  | 影响  | 缓解                             |
| -------------- | --- | --- | ------------------------------ |
| async 改造引入 bug | 高   | 高   | 渐进迁移、双轨运行、监控 100% 覆盖           |
| Postgres 性能不达标 | 中   | 高   | 预压测、分区调优、必要时 Citus             |
| ES 同步延迟        | 中   | 中   | 最终一致即可、用户可重试                   |
| LLM 成本失控       | 中   | 中   | 响应缓存 (p5m) + 智能路由 (p5l) + 用户配额 |
| HITL 超时影响体验    | 低   | 中   | 默认放行（可配）、离线模式                  |
| 数据迁移丢失         | 低   | 极高  | 灰度 + 双写 + 校验脚本                 |


### 5.8 里程碑


| 里程碑                 | 时间      | 验收标准                     |
| ------------------- | ------- | ------------------------ |
| **M1: 存储就绪**        | Week 3  | Postgres + Redis 上线、双写稳定 |
| **M2: 异步化**         | Week 6  | asyncio 全链路、P99 < 1.5s   |
| **M3: Provider 优化** | Week 7  | 12K QPS、错误率 < 0.1%       |
| **M4: HITL 异步**     | Week 8  | WebSocket 确认、< 200ms 推送  |
| **M5: 生产就绪**        | Week 10 | 100万 DAU 压测通过、SLA 99.95% |


### 5.9 关键路径与建议

**关键路径**：`p5q (APM) → p5a (Postgres) → p5f (asyncio) → p5p (K8s) → p5s (压测)`

> **强烈建议前置 p5q**：可观测性应在 M1 之前完成，否则出问题难定位。  
> **p5m 响应缓存**：可节省 30-50% LLM 费用，建议在 M3 之前完成。  
> **p5e 数据迁移**：必须配合 p5a 一起做，单独做风险高。

---

## 中间件架构分析

> **核心问题**：为什么当前不考虑微服务、消息队列等中间件？何时引入？

### 决策总览

| 中间件 | 当前 | 必要性 | 何时引入 | 优先级 |
|--------|------|--------|---------|--------|
| **微服务** | 单体 | 暂不需要 | DAU > 10万 或 团队 > 5人 | P3 |
| **消息队列（ARQ）** | 同步调用 | 长任务需要 | 长任务 > 3s | P0 |
| **服务网格** | 无 | 不需要 | 微服务 > 5个 | P3 |
| **配置中心** | .env | 不需要 | 配置 > 50项 | P3 |
| **API 网关** | 无 | 需要（百万 DAU） | DAU > 1万 | P1 |
| **分布式追踪** | 无 | **必须** | DAU > 1000 | **P0** |
| **熔断器** | 无 | 需要 | 外部依赖 > 3个 | P1 |
| **限流** | 无 | 需要 | DAU > 1万 | P1 |
| **缓存（Redis）** | 无 | 必须 | DB 压力大 | **P0** |

> **核心原则**：**"不要为不存在的复杂度买单"**。中间件是解决问题的工具，不是彰显技术的玩具。

### 为什么当前不考虑微服务？

**微服务的本质**：把一个应用拆成多个独立部署的小服务，用**运维复杂度换开发灵活性**。

| 代价 | 量化 |
|------|------|
| 网络延迟 | +1-10ms/调用 |
| 运维复杂度 | 3-5x |
| 数据一致性 | 难（分布式事务） |
| 调试难度 | 5-10x |
| 团队沟通 | 1.5x |

**当前项目判断**：

| 维度 | 当前 | 阈值 | 是否需要 |
|------|------|------|---------|
| DAU | 500 | > 10万 | ❌ |
| 团队规模 | 1 人 | > 5人 | ❌ |
| 服务数量 | 1 | > 5 | ❌ |
| 部署频率 | 周级 | 日级多次 | ❌ |

**结论**：**当前阶段单体架构是最优解**。微服务是规模问题，不是技术问题。

**何时引入**：

```text
DAU < 1万          → 单体（当前）
DAU 1万-10万       → 单体 + 读写分离
DAU 10万-100万     → 微服务（按业务拆分）
DAU > 100万        → 微服务 + 多 Region
```

### 为什么需要消息队列？

**当前同步调用的痛点**：

```python
# 当前 run_turn
def run_turn(self, user_message):
    response = self._transport.complete(...)  # 阻塞 1-2s
    for tool_msg in self._executor.execute(...):  # 阻塞 N×tool 耗时（run_command 可达 30s）
        self._session.append(tool_msg)
```

| 问题 | 影响 |
|------|------|
| **长任务阻塞** | run_command 30s 占用整个 worker |
| **无削峰** | 流量峰值时请求堆积、worker 耗尽 |
| **无重试** | LLM 调用失败直接报错给用户 |
| **无解耦** | 所有逻辑耦合在一次 HTTP 请求里 |

**消息队列的价值**：

| 场景 | 无队列 | 有队列 |
|------|--------|--------|
| **长任务** | 阻塞 worker 30s | 立即返回，异步处理 |
| **削峰** | 峰值时崩溃 | 队列缓冲，慢慢消费 |
| **重试** | 失败 = 用户报错 | 失败入死信队列，自动重试 |
| **解耦** | 紧耦合 | 生产者/消费者独立扩展 |

**当前项目触发点**：

| 判断 | 阈值 | 当前状态 |
|------|------|---------|
| 任务耗时 P99 | > 3s | **2-5s（接近）** |
| 长任务（run_command） | > 3s | **30s（必须队列）** |
| 外部依赖 | > 3个 | **3 个（OpenAI/MiniMax/Anthropic）** |

**推荐方案**：**ARQ（Redis-based）**，不是 Kafka/RabbitMQ。

| 维度 | ARQ | Kafka | RabbitMQ |
|------|-----|-------|----------|
| 复杂度 | 简单 | 复杂 | 中等 |
| 依赖 | Redis | ZK/KRaft | Erlang |
| 吞吐 | 1万/s | 100万/s | 10万/s |
| 延迟 | 1ms | 10ms | 5ms |
| 适用场景 | 任务队列 | 事件流 | 消息中间件 |

> **ARQ 适合 90% 场景**，Kafka/RabbitMQ 是过度设计。

### 为什么需要 API 网关？

**当前入口的问题**：

```text
CLI → Agent（直接调用）     ← 无统一鉴权
Web → Agent（直接调用）     ← 无统一限流
                        ← 无灰度发布
                        ← 无 TLS 终止
                        ← 无请求日志
```

**API 网关的功能**：鉴权、限流、灰度、TLS 终止、请求日志、协议转换。

| DAU | 必要性 | 推荐方案 |
|-----|--------|---------|
| < 1,000 | 不需要 | 直接调用 |
| 1,000-10,000 | 推荐 | Traefik / Nginx |
| **> 10,000** | **必须** | **Kong / Envoy** |
| > 100,000 | 必须 + 多 AZ | Kong + 多 Region |

**对于 TestAgent（100 万 DAU）**：Kong 是最优解（插件生态丰富、支持动态配置、企业级）。

### 为什么需要分布式追踪？

**当前可观测性的痛点**：

```python
print("Agent:", response)  # 只有日志，没有 trace
```

**分布式追踪的价值**：

```text
请求: user_id=123, message="hello"
[Trace ID: abc-123]
  ├─ Gateway (1ms)
  ├─ Agent (2000ms)        ← 慢！
  │   ├─ LLM (1500ms)      ← 找到了
  │   └─ Tool (450ms)
  └─ DB (50ms)
```

| DAU | 必要性 | 推荐方案 |
|-----|--------|---------|
| < 100 | 不需要 | print + 日志 |
| 100-1,000 | 推荐 | OpenTelemetry + Jaeger |
| **> 1,000** | **必须** | **OTel + Jaeger + Grafana** |

> **强烈建议**：当前就接入分布式追踪（OpenTelemetry）—— 1 天接入，永久受益。

### 为什么需要熔断器？

**当前架构的脆弱性**：

```python
try:
    response = self._transport.complete(...)
except Exception as e:
    return f"Error: {e}"  # 直接报错给用户
```

**熔断器状态机**：

```text
CLOSED（正常） → 失败率 > 50% → OPEN（熔断）
                                          ↓
                                    30s 后
                                          ↓
                                    HALF_OPEN（试探）
                                          ↓
                              成功 → CLOSED
                              失败 → OPEN
```

**推荐方案**：`pybreaker`（轻量、async 支持）。

| 依赖外部服务 | 必要性 |
|-------------|--------|
| < 3 个 | 不需要 |
| **≥ 3 个** | **必须** |

> **当前项目**：依赖 OpenAI/MiniMax/Anthropic（3 个），**强烈推荐在 Phase 5 引入**。

### 为什么不需要服务网格 / 配置中心？

| 中间件 | 当前 | 何时引入 |
|--------|------|---------|
| **服务网格** | 单服务无意义 | 微服务 > 5个时考虑 Istio/Linkerd |
| **配置中心** | 15 项配置，.env 够用 | 配置 > 50项时考虑 Apollo/Nacos |

### 中间件引入顺序

| 顺序 | 中间件 | 触发条件 | 优先级 |
|------|--------|---------|--------|
| 1 | 结构化日志 | DAU > 100 | P0 |
| 2 | **分布式追踪** | DAU > 500 | **P0** |
| 3 | **任务队列（ARQ）** | 长任务 > 3s | **P0** |
| 4 | API 网关 | DAU > 1万 | P0 |
| 5 | Redis 缓存 | DB 压力大 | P0 |
| 6 | Postgres | SQLite 写锁 | P0 |
| 7 | 熔断器 | 外部依赖 > 3个 | P1 |
| 8 | 限流 | DAU > 1万 | P1 |
| 9 | Elasticsearch | 全文检索需求 | P1 |
| 10 | K8s | DAU > 10万 | P1 |
| 11 | 微服务 | 团队 > 5人 | P2 |
| 12 | 服务网格 | 微服务 > 5个 | P2 |
| 13 | 配置中心 | 配置 > 50项 | P3 |

### 整体演进路径

```text
DAU 500（当前）
├─ 单体架构
├─ SQLite
├─ .env 配置
├─ print 日志
└─ 无中间件

DAU 5,000（快速优化）
├─ 单体 + 异步
├─ SQLite（写合并）
├─ 内存缓存
└─ 结构化日志

DAU 50,000（Phase 5 M1）
├─ 单体 + 异步
├─ Postgres
├─ Redis 缓存
├─ 任务队列（ARQ）
├─ API 网关（Traefik）
├─ 分布式追踪（OTel）
└─ 熔断器（pybreaker）

DAU 500,000（Phase 5 M3）
├─ 多 Worker
├─ K8s 部署
├─ Elasticsearch
├─ 智能路由
├─ 限流（Redis 令牌桶）
└─ APM（Grafana）

DAU 1,000,000+（Phase 5 M5）
├─ 微服务（Agent/Tool/Memory/Search）
├─ 服务网格（Istio）
├─ 多 Region
├─ 配置中心（Apollo）
└─ 多活容灾
```

### 设计原则

1. `**conversation_loop.py` 保持薄** — 只编排，不写工具 / API 细节
2. **新工具走 registry + backends** — 不改 executor 接口
3. **新入口走 `agent_factory`** — 不复制组装逻辑
4. **SQLite 存全量，模型可看子集** — 持久化与上下文裁剪解耦
5. **Transport 可替换** — `complete` / `stream_complete` 统一归一化响应
6. **沙箱显式声明** — `AGENT_HOME` 是工作区根，而非启动 cwd
7. **命令白名单** — dev 模式 `run_command` 强制无 shell、拒绝元字符、限定可执行文件
8. **持久化可插拔** — `MemoryProvider` ABC + `SQLite` / `Null` 实现，Phase 4 加 `Redis` / `Postgres` 不动编排层

---

## 常见问题

**Q: 启动报 `Error: set OPENAI_API_KEY`**
A: 检查 `TestAgent/.env` 或环境变量是否配置了 `OPENAI_API_KEY`。

**Q: 重启后对话能恢复吗？**
A: 可以。同 `SESSION_ID` 下历史存在 `AGENT_HOME/sessions.db`，启动时自动 load；system 行每次启动会用当前 PromptBuilder 结果刷新。

**Q: system prompt 从哪来？**
A: 默认由 `prompt_builder.py` 根据 toolset 和 `AGENT_HOME` 生成。设置 `SYSTEM_MESSAGE` 可完全自定义并跳过 Builder。

**Q: 如何开启流式输出？**
A: 在 `.env` 中设置 `STREAM=true`。CLI 会对最终文本回答逐 token 打印；工具调用中间轮次不流式输出到终端。

**Q: `tool_calls` 和 `tool_call_id` 怎么配对？**
A: 模型一次 assistant 回复里可并行下发 N 个 `tool_calls`，每个带唯一 `id`；执行器串行跑 handler 后产出 N 条 `role: tool` 消息，每条带 `tool_call_id` 与之一一对应，下一轮模型据此把结果归位。

**Q: dev 工具会访问整个磁盘吗？**
A: 文件工具和终端 `cwd` 限制在 `AGENT_HOME` 内。`run_command` 使用命令白名单、禁止 `shell=True`，并拦截 `|`、`&`、`;`、重定向等 shell 元字符；可通过 `TERMINAL_ALLOWED_COMMANDS` 追加允许的可执行文件名。

**Q: 对话太长会超限吗？**
A: 不会无限增长。`build_messages_for_model()` 把 SQLite 全量裁成 `[system] + [recap?] + tail(30)`，但 SQLite 仍存全量；超过上下文上限的内容需要模型自己 `memory_search` 召回。

**Q: 关闭 SQLite 持久化怎么用？**
A: `.env` 设置 `PERSIST=false`。`NullMemoryProvider` 接管，所有消息只活在内存，进程退出即丢；同时 `memory_search` 不会注册。

**Q: FTS5 不存在会怎么样？**
A: `SQLiteMemoryProvider.fts5_available` 在 `__init__` 时检测 `sqlite_compileoption_used('ENABLE_FTS5')`；不支持时 `search()` 返回空，`register_search_tool` 跳过注册，工具组里看不到 `memory_search`——上层无感。

---

## 安全提示

- 勿将 `.env` 或真实 API Key 提交到 git
- `TOOLSET=dev` 时 Agent 可执行 shell，仅在可信环境使用
- `AGENT_HOME` 目录内的文件可能被 Agent 读写或删除
- HITL 未启用时（Phase 3 之前），`run_command` / `write_file` 是**自动执行**的，沙箱 + 白名单是仅有的护栏

