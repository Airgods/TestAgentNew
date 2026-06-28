"""Helpers for chat-completion message shapes."""

from __future__ import annotations

import json
from typing import Any, Dict

from agent.transports.base import AssistantMessage


def parse_tool_arguments(raw: str | None) -> Dict[str, Any]:
    try:
        args = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return args if isinstance(args, dict) else {}


def build_assistant_message(assistant: AssistantMessage) -> Dict[str, Any]:
    if not assistant.tool_calls:
        return {"role": "assistant", "content": assistant.content or ""}

    return {
        "role": "assistant",
        "content": assistant.content or "",
        "tool_calls": [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in assistant.tool_calls
        ],
    }
