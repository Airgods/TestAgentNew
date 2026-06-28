"""Shared agent assembly for CLI and future entry points.

把初始化一个 AI 智能体（Agent）所需的复杂对象（LLM 客户端、工具库、内存数据库、系统提示词）
封装起来，提供一个一键生成的统一接口 build_agent()。
"""

from __future__ import annotations

from dataclasses import replace

from agent.conversation_loop import Agent
from agent.memory.sqlite_provider import SQLiteMemoryProvider
from agent.memory_manager import MemoryManager
from agent.prompt_builder import PromptContext, build_system_message
from agent.transports.factory import build_transport
from config import AgentConfig, load_config
from toolsets import register_toolset
from tools.registry import ToolRegistry


def build_registry(
    config: AgentConfig,
    *,
    memory_provider=None,
    session_id: str | None = None,
) -> ToolRegistry:
    registry = ToolRegistry()
    register_toolset(
        registry,
        config.toolset,
        agent_home=config.agent_home,
        memory_provider=memory_provider,
        session_id=session_id,
    )
    return registry


def resolve_system_message(config: AgentConfig, registry: ToolRegistry) -> str:
    if config.system_message:
        return config.system_message
    return build_system_message(
        PromptContext(
            toolset=config.toolset,
            agent_home=config.agent_home,
            registry=registry,
        )
    )


def build_memory_manager(config: AgentConfig) -> MemoryManager | None:
    if not config.persist:
        return None
    db_path = config.agent_home / "sessions.db"
    provider = SQLiteMemoryProvider(db_path)
    return MemoryManager(provider, config.session_id, config.system_message)


def build_agent(config: AgentConfig | None = None) -> Agent:
    config = config or load_config()
    memory_manager = build_memory_manager(config)
    memory_provider = (
        memory_manager._provider if memory_manager is not None else None  # type: ignore[attr-defined]
    )
    registry = build_registry(
        config,
        memory_provider=memory_provider,
        session_id=config.session_id,
    )
    system_message = resolve_system_message(config, registry)
    config = replace(config, system_message=system_message)
    if memory_manager is not None:
        session = memory_manager.load_session()
        session.set_system_message(system_message)
    else:
        session = None
    transport = build_transport(config)
    return Agent(
        transport,
        registry,
        config,
        session=session,
        memory_manager=memory_manager,
    )
