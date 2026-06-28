"""Bridge between the agent loop and the tool registry."""

from __future__ import annotations

from typing import Any, Dict, List

from tools.registry import ToolRegistry


def get_definitions(registry: ToolRegistry) -> List[Dict[str, Any]]:
    return registry.get_definitions()


def handle_function_call(registry: ToolRegistry, name: str, args: Dict[str, Any]) -> str:
    return registry.dispatch(name, args)
