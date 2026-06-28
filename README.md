# TestAgent

一个使用 OpenAI 兼容协议（默认指向 `https://api.minimaxi.com/v1`）的轻量级 Agent 示例。
支持工具调用（tools / function calling），目前已注册 Phase 1 工具集：`calculate`、`get_utc_time`。

包管理与运行使用 [uv](https://docs.astral.sh/uv/)。

---

## 环境要求

- **Python 3.10+**（uv 会自动管理，无需手动安装）
- [uv](https://docs.astral.sh/uv/) —— 一个极快的 Python 包/项目管理器
- 可访问 `https://api.minimaxi.com/v1`（或你自己指定的 OpenAI 兼容端点）

### 安装 uv

**Windows (PowerShell)**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS / Linux**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**或通过 pip / pipx**

```bash
pip install uv
# 或
pipx install uv
```

安装完成后确认：

```bash
uv --version
```

---

## 快速开始

### 1. 安装依赖（uv 会自动创建虚拟环境）

```bash
cd TestAgent
uv sync
```

`uv sync` 会：

- 自动检测/下载合适的 Python 版本
- 在 `.venv/` 下创建虚拟环境
- 读取 `pyproject.toml` 安装所有依赖（含 `openai`）
- 生成 `uv.lock` 锁定版本

### 2. 配置 API 凭据

项目通过 `config.py` 读取配置，优先级如下：

1. 环境变量（`OPENAI_API_KEY` / `OPENAI_BASE_URL` / `DEMO_MODEL` 等）
2. 项目目录下的 `.env` 文件（启动时自动加载）
3. `config.py` 中的默认值 

**推荐方式：使用 `.env` 文件**

```bash
cd TestAgent
cp .env.example .env   # Windows PowerShell: Copy-Item .env.example .env
```

然后编辑 `.env`：

```env
DEMO_MODEL=MiniMax-M3
OPENAI_API_KEY=sk-cp-xxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_BASE_URL=https://api.minimaxi.com/v1
```

> ⚠️ `.env` 已被 `.gitignore` 忽略，请勿把真实 Key 提交到仓库。

**或使用环境变量（PowerShell）**

```powershell
$env:OPENAI_API_KEY   = "sk-cp-xxxxxxxxxxxxxxxxxxxxxxxxxxxx"
$env:OPENAI_BASE_URL  = "https://api.minimaxi.com/v1"
$env:DEMO_MODEL       = "MiniMax-M3"
```

**或使用环境变量（bash / zsh）**

```bash
export OPENAI_API_KEY="sk-cp-xxxxxxxxxxxxxxxxxxxxxxxxxxxx"
export OPENAI_BASE_URL="https://api.minimaxi.com/v1"
export DEMO_MODEL="MiniMax-M3"
```

### 3. 启动 CLI

`uv run` 会自动使用 `.venv` 里的 Python 和依赖，无需手动 `activate`。

**交互模式**（输入问题，逐轮对话，输入 `quit` / `exit` 退出）：

```bash
cd TestAgent
uv run python cli.py
```

**单次提问模式**（把 prompt 作为参数传入）：

```bash
uv run python cli.py "用一句话介绍你自己"
```

> 安装 `pyproject.toml` 中声明的入口脚本后，也可以直接：
> ```bash
> uv run test-agent
> uv run test-agent "用一句话介绍你自己"
> ```

---

## uv 常用命令

```bash
uv sync                # 根据 pyproject.toml 同步依赖到 .venv
uv add <pkg>           # 添加运行时依赖
uv add --dev <pkg>     # 添加开发期依赖（如 pytest）
uv remove <pkg>        # 移除依赖
uv lock                # 仅更新 uv.lock，不安装
uv run <cmd>           # 在 .venv 中执行命令
uv run pytest          # 例：运行测试
uv python install 3.12 # 安装指定 Python 版本
uv venv --python 3.12  # 用指定版本创建虚拟环境
```

---

## 配置项说明

所有配置项都定义在 `TestAgent/config.py` 的 `AgentConfig` 数据类中。

| 字段 | 环境变量 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `model` | `DEMO_MODEL` / `OPENAI_MODEL` | `MiniMax-M3` | 使用的模型名称 |
| `api_key` | `OPENAI_API_KEY` / `DEMO_API_KEY` | （空） | API 密钥，必须配置 |
| `base_url` | `OPENAI_BASE_URL` / `DEMO_BASE_URL` | `https://api.minimaxi.com/v1` | OpenAI 兼容端点 |
| `max_iterations` | — | `12` | 单轮对话中工具调用的最大迭代次数 |
| `system_message` | — | （内置） | 系统提示词 |

> 若要切换到其他 OpenAI 兼容服务（OpenAI 官方、Azure、DeepSeek、Moonshot 等），
> 只需把 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY` 指向对应服务即可。

---

## 切换到其他 OpenAI 兼容服务示例

**OpenAI 官方**

```env
DEMO_MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.openai.com/v1
```

**Azure OpenAI**

```env
DEMO_MODEL=your-deployment-name
OPENAI_API_KEY=your-azure-key
OPENAI_BASE_URL=https://YOUR_RESOURCE.openai.azure.com/openai/deployments/YOUR_DEPLOYMENT
```

**DeepSeek**

```env
DEMO_MODEL=deepseek-chat
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.deepseek.com/v1
```

---

## 目录结构

```
test-Agent/
├── README.md                 # 本文档
└── TestAgent/
    ├── pyproject.toml        # uv / 打包配置
    ├── uv.lock               # 依赖锁定（uv sync 后生成）
    ├── cli.py                # CLI 入口
    ├── config.py             # 配置加载（支持 .env）
    ├── model_tools.py
    ├── toolsets.py           # 工具集注册
    ├── .env.example          # 环境变量模板
    ├── .gitignore
    ├── agent/                # Agent 主循环、Session 存储
    ├── tools/                # 工具实现与注册表
    ├── acp_adapter/          # ACP 适配层
    ├── gateway/              # 网关相关
    ├── plugins/              # 插件
    └── tests/                # 单元测试
```

---

## 运行测试

```bash
cd TestAgent
uv run pytest tests
```

---

## 常见问题

**Q: 启动时报 `Error: api_key is empty ...`**
A: 没有读到 API Key。请检查 `TestAgent/.env` 是否存在且 `OPENAI_API_KEY` 已填写，或者环境变量是否已导出。

**Q: 想换模型怎么办？**
A: 在 `.env` 中修改 `DEMO_MODEL=...` 即可，支持任何 OpenAI Chat Completions 兼容接口的模型。

**Q: 工具调用不生效？**
A: 确认目标模型支持 `tools` / function calling，并且 `max_iterations` 足够大。

**Q: `uv sync` 很慢 / 失败？**
A: 可设置国内镜像加速：
   ```bash
   $env:UV_INDEX_URL = "https://pypi.tuna.tsinghua.edu.cn/simple"   # PowerShell
   export UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple     # bash
   ```
   然后重新 `uv sync`。

---

## 安全提示

- **永远不要**把真实 API Key 提交到 git 仓库。
- `.env` 文件已在 `.gitignore` 中，提交前请确认 `git status` 中没有 `.env`。
- 如果不小心泄露了 Key，请立即在服务商控制台吊销并重新生成。
