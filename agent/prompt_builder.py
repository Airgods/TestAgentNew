"""Build system prompts from toolset, registry, and workspace."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tools.registry import ToolRegistry


@dataclass(frozen=True)
class PromptContext:
    toolset: str
    agent_home: Path
    registry: ToolRegistry


_WORKSPACE_TOOLS = frozenset({"run_command", "read_file", "write_file", "list_dir"})


def build_system_message(ctx: PromptContext) -> str:
    """Return the system prompt for the current toolset and registry."""
    sections = [
        "You are a helpful assistant with access to tools.",
        _tools_section(ctx),
    ]
    if ctx.registry.names & _WORKSPACE_TOOLS:
        sections.append(_workspace_section(ctx.agent_home))
    sections.append(
        "After tool results, answer concisely in the user's language."
    )
    return "\n\n".join(sections)


def _tools_section(ctx: PromptContext) -> str:
    lines = [f"Available capabilities ({ctx.toolset}):"]
    for item in sorted(
        ctx.registry.get_definitions(),
        key=lambda definition: definition["function"]["name"],
    ):
        function = item["function"]
        description = function.get("description", function["name"])
        lines.append(f"- {function['name']}: {description}")
    lines.append("Use tools when they help answer the user.")
    return "\n".join(lines)


def _workspace_section(agent_home: Path) -> str:
    return (
        "Workspace: file and terminal operations are confined to:\n"
        f"  {agent_home}\n"
        "Do not use path traversal (e.g. ..) to escape the workspace. "
        "Use read_file to inspect files instead of guessing contents. "
        "run_command uses an allowlist and rejects shell operators (|, &, ;, redirects)."
    )
