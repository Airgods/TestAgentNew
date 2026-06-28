"""Tests for AGENT_HOME path sandbox."""

from __future__ import annotations

import pytest

from tools.path_sandbox import PathSandboxError, resolve_safe_path


def test_resolve_relative_path(agent_home):
    target = resolve_safe_path(agent_home, "notes/hello.txt")
    assert target == (agent_home / "notes" / "hello.txt").resolve()


def test_resolve_workspace_root(agent_home):
    assert resolve_safe_path(agent_home, ".") == agent_home.resolve()


def test_reject_path_escape(agent_home):
    with pytest.raises(PathSandboxError):
        resolve_safe_path(agent_home, "../outside.txt")
