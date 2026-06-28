"""In-process tool catalog: name -> schema + handler."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Dict, List

Handler = Callable[[Dict[str, Any]], str]


@dataclass
class ToolEntry:
    name: str
    schema: Dict[str, Any]
    handler: Handler


class ToolRegistry:
    """Register tools and dispatch calls by name."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolEntry] = {}

    def register(self, name: str, schema: Dict[str, Any], handler: Handler) -> None:
        self._tools[name] = ToolEntry(name=name, schema=schema, handler=handler)

    def get_definitions(self) -> List[Dict[str, Any]]:
        return [
            {"type": "function", "function": {**entry.schema, "name": entry.name}}
            for entry in self._tools.values()
        ]

    def dispatch(self, name: str, args: Dict[str, Any]) -> str:
        entry = self._tools.get(name)
        if entry is None:
            return json.dumps({"error": f"Unknown tool: {name}"})
        try:
            return entry.handler(args)
        except Exception as exc:
            return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

    @property
    def names(self) -> set[str]:
        return set(self._tools.keys())
