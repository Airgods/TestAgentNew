"""Terminal tool: thin handler over terminal_local backend."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from tools.backends import terminal_local
from tools.command_policy import CommandPolicyError, load_allowed_commands, parse_command
from tools.path_sandbox import PathSandboxError, resolve_safe_path
from tools.registry import ToolRegistry


def register_terminal_tool(registry: ToolRegistry, agent_home: Path) -> None:
    allowed = load_allowed_commands()
    registry.register(
        name="run_command",
        schema={
            "description": (
                "Run a single allowlisted command inside AGENT_HOME (no shell, "
                "no pipes or chaining). Examples: python script.py, dir, ls, git status."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": (
                            "Single command with arguments, e.g. 'python main.py'. "
                            "Shell operators (|, &, ;, redirects) are rejected."
                        ),
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Working directory relative to AGENT_HOME. Default: workspace root.",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (1-300). Default: 30.",
                    },
                },
                "required": ["command"],
            },
        },
        handler=lambda args: _handle_run_command(agent_home, args, allowed),
    )


def _handle_run_command(
    agent_home: Path,
    args: Dict[str, Any],
    allowed: frozenset[str],
) -> str:
    try:
        cwd = resolve_safe_path(agent_home, str(args.get("cwd") or "."))
        timeout = int(args.get("timeout", 30))
        argv = parse_command(str(args.get("command", "")), allowed=allowed)
        result = terminal_local.run(argv, cwd=cwd, timeout=timeout)
        return json.dumps(result, ensure_ascii=False)
    except (PathSandboxError, CommandPolicyError, ValueError, terminal_local.CommandTimeoutError) as exc:
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
    except Exception as exc:
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
