"""Tests for streaming chat completion assembly and Agent integration."""

from __future__ import annotations

from agent.conversation_loop import Agent
from agent.transports.base import AssistantMessage, ToolCall, FunctionCall
from agent.transports.openai_streaming import accumulate_openai_stream
from config import AgentConfig


class _DeltaFunction:
    def __init__(self, name: str | None = None, arguments: str | None = None) -> None:
        self.name = name
        self.arguments = arguments


class _DeltaToolCall:
    def __init__(
        self,
        index: int,
        *,
        id_: str | None = None,
        name: str | None = None,
        arguments: str | None = None,
    ) -> None:
        self.index = index
        self.id = id_
        self.function = _DeltaFunction(name, arguments) if name or arguments else None


class _Delta:
    def __init__(
        self,
        content: str | None = None,
        tool_calls: list[_DeltaToolCall] | None = None,
    ) -> None:
        self.content = content
        self.tool_calls = tool_calls


class _Choice:
    def __init__(self, delta: _Delta) -> None:
        self.delta = delta


class _Chunk:
    def __init__(self, delta: _Delta) -> None:
        self.choices = [_Choice(delta)]


def test_accumulate_openai_stream_text():
    chunks = [
        _Chunk(_Delta(content="Hel")),
        _Chunk(_Delta(content="lo")),
    ]
    tokens: list[str] = []
    assistant = accumulate_openai_stream(chunks, tokens.append)
    assert assistant.content == "Hello"
    assert assistant.tool_calls == []
    assert tokens == ["Hel", "lo"]


def test_accumulate_openai_stream_tool_calls():
    chunks = [
        _Chunk(
            _Delta(
                tool_calls=[
                    _DeltaToolCall(0, id_="call_1", name="calculate"),
                ]
            )
        ),
        _Chunk(
            _Delta(
                tool_calls=[
                    _DeltaToolCall(0, arguments='{"expression": "1+1"}'),
                ]
            )
        ),
    ]
    tokens: list[str] = []
    assistant = accumulate_openai_stream(chunks, tokens.append)
    assert assistant.content is None
    assert len(assistant.tool_calls) == 1
    assert assistant.tool_calls[0].id == "call_1"
    assert assistant.tool_calls[0].function.name == "calculate"
    assert assistant.tool_calls[0].function.arguments == '{"expression": "1+1"}'
    assert tokens == []


def test_accumulate_openai_stream_skips_tokens_after_tool_calls_start():
    chunks = [
        _Chunk(_Delta(content="thinking")),
        _Chunk(_Delta(tool_calls=[_DeltaToolCall(0, id_="call_1", name="calculate")])),
        _Chunk(_Delta(content="ignored")),
    ]
    tokens: list[str] = []
    assistant = accumulate_openai_stream(chunks, tokens.append)
    assert assistant.content == "thinkingignored"
    assert tokens == ["thinking"]


class MockStreamingTransport:
    def __init__(self, responses: list[AssistantMessage]) -> None:
        self._responses = list(responses)
        self.calls = 0
        self.stream_calls = 0

    def complete(self, messages, tools):
        self.calls += 1
        return self._responses.pop(0)

    def stream_complete(self, messages, tools, on_token):
        self.stream_calls += 1
        assistant = self._responses.pop(0)
        if assistant.content and not assistant.tool_calls:
            on_token(assistant.content)
        return assistant


def test_run_turn_streaming_final_answer(registry):
    transport = MockStreamingTransport(
        [
            AssistantMessage(
                content=None,
                tool_calls=[
                    ToolCall(
                        id="c1",
                        function=FunctionCall(
                            name="calculate",
                            arguments='{"expression": "2+2"}',
                        ),
                    )
                ],
            ),
            AssistantMessage(content="The answer is 4.", tool_calls=[]),
        ]
    )
    tokens: list[str] = []
    agent = Agent(
        transport,
        registry,
        AgentConfig(max_iterations=5),
    )
    reply = agent.run_turn(
        "what is 2+2?",
        verbose=False,
        stream=True,
        on_token=tokens.append,
    )
    assert reply == "The answer is 4."
    assert transport.stream_calls == 2
    assert tokens == ["The answer is 4."]
