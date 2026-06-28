"""File tools: thin handlers over filesystem backend."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from tools.backends import filesystem
from tools.path_sandbox import PathSandboxError, resolve_safe_path
from tools.registry import ToolRegistry


def register_file_tools(registry: ToolRegistry, agent_home: Path) -> None:
    registry.register(
        name="read_file",
        schema={
            "description": "Read a UTF-8 text file inside AGENT_HOME.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to AGENT_HOME.",
                    }
                },
                "required": ["path"],
            },
        },
        handler=lambda args: _handle_read_file(agent_home, args),
    )

    registry.register(
        name="write_file",
        schema={
            "description": "Write UTF-8 text to a file inside AGENT_HOME.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to AGENT_HOME.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Text content to write.",
                    },
                },
                "required": ["path", "content"],
            },
        },
        handler=lambda args: _handle_write_file(agent_home, args),
    )

    registry.register(
        name="list_dir",
        schema={
            "description": "List files and directories inside AGENT_HOME.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path relative to AGENT_HOME. Default: workspace root.",
                    }
                },
            },
        },
        handler=lambda args: _handle_list_dir(agent_home, args),
    )


def _handle_read_file(agent_home: Path, args: Dict[str, Any]) -> str:
    return _run_filesystem(agent_home, args, lambda path: filesystem.read_file(path))


def _handle_write_file(agent_home: Path, args: Dict[str, Any]) -> str:
    content = str(args.get("content", ""))

    def action(path: Path) -> dict[str, Any]:
        return filesystem.write_file(path, content)

    return _run_filesystem(agent_home, args, action, path_key="path")


def _handle_list_dir(agent_home: Path, args: Dict[str, Any]) -> str:
    relative = str(args.get("path") or ".")
    return _run_filesystem(agent_home, {"path": relative}, lambda path: filesystem.list_dir(path))


def _run_filesystem(
    agent_home: Path,
    args: Dict[str, Any],
    action,
    *,
    path_key: str = "path",
) -> str:
    try:
        target = resolve_safe_path(agent_home, str(args.get(path_key, "")))
        result = action(target)
        return json.dumps(result, ensure_ascii=False)
    except (PathSandboxError, ValueError, FileNotFoundError, NotADirectoryError, OSError) as exc:
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
    except Exception as exc:
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
