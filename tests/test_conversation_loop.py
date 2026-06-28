"""Tests for Agent.run_turn with a mock transport."""

from __future__ import annotations

from agent.conversation_loop import Agent
from agent.transports.base import AssistantMessage
from config import AgentConfig


class _ToolCall:
    def __init__(self, id_: str, name: str, arguments: str) -> None:
        self.id = id_
        self.function = type("Fn", (), {"name": name, "arguments": arguments})()


class MockTransport:
    def __init__(self, responses: list[AssistantMessage]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def complete(self, messages, tools):
        self.calls += 1
        return self._responses.pop(0)


def test_run_turn_with_tool_call(registry):
    transport = MockTransport(
        [
            AssistantMessage(
                content=None,
                tool_calls=[_ToolCall("c1", "calculate", '{"expression": "3*3"}')],
            ),
            AssistantMessage(content="The answer is 9.", tool_calls=[]),
        ]
    )
    agent = Agent(
        transport,
        registry,
        AgentConfig(max_iterations=5),
    )
    reply = agent.run_turn("what is 3*3?", verbose=False)
    assert reply == "The answer is 9."
    assert transport.calls == 2
    assert agent.messages[-1]["role"] == "assistant"
    assert agent.messages[-1]["content"] == "The answer is 9."
