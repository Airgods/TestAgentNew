"""Tests for run_command security policy."""

from __future__ import annotations

import pytest

from tools.command_policy import CommandPolicyError, parse_command


def test_rejects_pipe():
    with pytest.raises(CommandPolicyError, match="metacharacters"):
        parse_command("echo ok | wc", allowed=frozenset({"echo", "wc"}))


def test_rejects_command_not_in_allowlist():
    with pytest.raises(CommandPolicyError, match="not allowed"):
        parse_command("curl http://example.com", allowed=frozenset({"echo"}))


def test_accepts_allowlisted_command():
    assert parse_command("git status", allowed=frozenset({"git"})) == ["git", "status"]
