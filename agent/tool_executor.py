"""Execute model tool calls against a registry."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Set

from agent.chat_completion_helpers import parse_tool_arguments
from model_tools import handle_function_call
from tools.registry import ToolRegistry


class ToolExecutor:
    def __init__(self, registry: ToolRegistry, allowed_names: Set[str] | None = None) -> None:
        self._registry = registry
        self._allowed_names = allowed_names if allowed_names is not None else registry.names

    def execute(self, tool_calls: List[Any]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for tc in tool_calls:
            name = tc.function.name
            args = parse_tool_arguments(tc.function.arguments)

            if name not in self._allowed_names:
                content = json.dumps({"error": f"Tool not allowed: {name}"})
            else:
                content = handle_function_call(self._registry, name, args)

            results.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": name,
                    "content": content,
                }
            )
        return results
