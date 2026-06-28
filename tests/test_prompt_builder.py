"""Tests for dynamic system prompt generation."""

from __future__ import annotations

from agent.prompt_builder import PromptContext, build_system_message
from toolsets import DEV_TOOLSET, PHASE1_TOOLSET, register_toolset
from tools.registry import ToolRegistry


def _context(toolset: str, agent_home, names: set[str] | None = None) -> PromptContext:
    registry = ToolRegistry()
    register_toolset(registry, toolset, agent_home=agent_home)
    if names is not None:
        assert registry.names == names
    return PromptContext(toolset=toolset, agent_home=agent_home, registry=registry)


def test_phase1_mentions_registered_tools(agent_home):
    message = build_system_message(_context("phase1", agent_home, set(PHASE1_TOOLSET)))
    assert "phase1" in message
    assert "calculate" in message
    assert "get_utc_time" in message
    assert "Workspace:" not in message


def test_dev_mentions_workspace_and_shell_tools(agent_home):
    message = build_system_message(_context("dev", agent_home, set(DEV_TOOLSET)))
    assert "dev" in message
    assert "run_command" in message
    assert "read_file" in message
    assert str(agent_home) in message
    assert "path traversal" in message


def test_custom_system_message_override(agent_home):
    from agent_factory import resolve_system_message
    from config import AgentConfig

    registry = ToolRegistry()
    register_toolset(registry, "dev", agent_home=agent_home)
    config = AgentConfig(
        toolset="dev",
        system_message="Custom prompt only.",
        agent_home=agent_home,
    )
    assert resolve_system_message(config, registry) == "Custom prompt only."
