"""Tests for terminal tool and terminal_local backend."""

from __future__ import annotations

import json
from unittest.mock import patch

from tools.command_policy import parse_command
from tools.registry import ToolRegistry
from tools.terminal_tool import register_terminal_tool


def test_run_command_success(agent_home):
    registry = ToolRegistry()
    register_terminal_tool(registry, agent_home)

    with patch("tools.backends.terminal_local.subprocess.run") as run_mock:
        run_mock.return_value.stdout = "ok\n"
        run_mock.return_value.stderr = ""
        run_mock.return_value.returncode = 0

        result = json.loads(
            registry.dispatch("run_command", {"command": "echo ok", "cwd": "."})
        )

    assert result["stdout"] == "ok\n"
    assert result["exit_code"] == 0
    assert result["argv"] == ["echo", "ok"]
    run_mock.assert_called_once()
    call_args, call_kwargs = run_mock.call_args
    assert call_args[0] == ["echo", "ok"]
    assert call_kwargs["shell"] is False


def test_run_command_rejects_escape(agent_home):
    registry = ToolRegistry()
    register_terminal_tool(registry, agent_home)

    result = json.loads(
        registry.dispatch("run_command", {"command": "echo hi", "cwd": ".."})
    )
    assert "error" in result


def test_run_command_rejects_shell_chaining(agent_home):
    registry = ToolRegistry()
    register_terminal_tool(registry, agent_home)

    result = json.loads(
        registry.dispatch("run_command", {"command": "echo ok && rm -rf ."})
    )
    assert "error" in result
    assert "CommandPolicyError" in result["error"]


def test_run_command_rejects_disallowed_binary(agent_home):
    registry = ToolRegistry()
    register_terminal_tool(registry, agent_home)

    result = json.loads(
        registry.dispatch("run_command", {"command": "curl https://example.com"})
    )
    assert "error" in result
    assert "not allowed" in result["error"]


def test_parse_command_allowlist():
    argv = parse_command("python -c \"print(1)\"", allowed=frozenset({"python"}))
    assert argv[0] == "python"
