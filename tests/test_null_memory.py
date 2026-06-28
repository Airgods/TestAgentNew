"""Tests for PERSIST=false (NullMemoryProvider) behavior."""

from __future__ import annotations

from agent.conversation_loop import Agent
from agent.memory.null_provider import NullMemoryProvider
from agent.transports.base import AssistantMessage
from config import AgentConfig


class _StubTransport:
    # Stub transport for testing
    def __init__(self, response: AssistantMessage) -> None:
        self._response = response
        self.calls = 0

    def complete(self, messages, tools):
        self.calls += 1
        return self._response


def test_persist_false_skips_sqlite(agent_home, monkeypatch):
    # Disable SQLite session persistence
    config = AgentConfig(
        agent_home=agent_home,
        persist=False,
        session_id="ephemeral",
    )
    monkeypatch.setenv("PERSIST", "false")
    from agent_factory import build_memory_manager

    assert build_memory_manager(config) is None


def test_agent_runs_without_memory_manager(registry, agent_home):
    # Agent runs without memory manager
    transport = _StubTransport(AssistantMessage(content="hi", tool_calls=[]))
    agent = Agent(
        transport,
        registry,
        AgentConfig(max_iterations=3, persist=False, agent_home=agent_home),
        memory_manager=None,
    )
    reply = agent.run_turn("hello", verbose=False)
    assert reply == "hi"
    assert transport.calls == 1
    assert agent.messages[-1]["content"] == "hi"


def test_null_provider_does_not_create_db(agent_home):
    # NullMemoryProvider does not create a database
    provider = NullMemoryProvider()
    assert provider.load("any") == []
    provider.save("any", [{"role": "user", "content": "x"}])
    assert not (agent_home / "sessions.db").exists()
