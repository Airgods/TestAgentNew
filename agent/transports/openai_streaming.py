"""Shared OpenAI-compatible Chat Completions streaming."""

from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List

from agent.transports.base import AssistantMessage, FunctionCall, ToolCall

TokenCallback = Callable[[str], None]


def stream_chat_completion(
    client: Any,
    *,
    model: str,
    messages: List[Dict[str, Any]],
    tools: List[Dict[str, Any]] | None,
    on_token: TokenCallback,
) -> AssistantMessage:
    """Stream a chat completion and return the assembled assistant turn."""
    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=tools or None,
        stream=True,
    )
    return accumulate_openai_stream(stream, on_token)


def accumulate_openai_stream(
    stream: Iterable[Any],
    on_token: TokenCallback,
) -> AssistantMessage:
    """Fold streaming chunks into a normalized AssistantMessage."""
    content_parts: list[str] = []
    tool_calls: dict[int, dict[str, str]] = {}
    tool_call_started = False

    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta.tool_calls:
            tool_call_started = True
            for tool_delta in delta.tool_calls:
                entry = tool_calls.setdefault(
                    tool_delta.index,
                    {"id": "", "name": "", "arguments": ""},
                )
                if tool_delta.id:
                    entry["id"] = tool_delta.id
                if tool_delta.function:
                    if tool_delta.function.name:
                        entry["name"] = tool_delta.function.name
                    if tool_delta.function.arguments:
                        entry["arguments"] += tool_delta.function.arguments
        if delta.content:
            content_parts.append(delta.content)
            if not tool_call_started:
                on_token(delta.content)

    content = "".join(content_parts) or None
    assembled_tool_calls = _build_tool_calls(tool_calls)
    return AssistantMessage(content=content, tool_calls=assembled_tool_calls)


def _build_tool_calls(tool_calls: dict[int, dict[str, str]]) -> List[ToolCall]:
    result: list[ToolCall] = []
    for index in sorted(tool_calls):
        entry = tool_calls[index]
        result.append(
            ToolCall(
                id=entry["id"],
                function=FunctionCall(
                    name=entry["name"],
                    arguments=entry["arguments"],
                ),
            )
        )
    return result
