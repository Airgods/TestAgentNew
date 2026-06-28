"""Command allowlist and parsing for run_command (no shell execution)."""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

# Base executables permitted in AGENT_HOME (lowercase, no .exe suffix).
DEFAULT_ALLOWED_COMMANDS = frozenset(
    {
        "cat",
        "cd",
        "dir",
        "echo",
        "find",
        "git",
        "head",
        "ls",
        "node",
        "npm",
        "pip",
        "pip3",
        "pwd",
        "pytest",
        "python",
        "python3",
        "rg",
        "tail",
        "type",
        "uv",
        "where",
        "which",
    }
)

# Reject command chaining / redirection / subshells before parsing.
_FORBIDDEN_PATTERN = re.compile(r"[|&;<>]|`|\$\(")


class CommandPolicyError(ValueError):
    """Raised when a command violates the terminal security policy."""


def load_allowed_commands() -> frozenset[str]:
    """Return default allowlist plus optional TERMINAL_ALLOWED_COMMANDS extensions."""
    allowed = set(DEFAULT_ALLOWED_COMMANDS)
    raw = os.environ.get("TERMINAL_ALLOWED_COMMANDS", "").strip()
    if raw:
        allowed.update(part.strip().lower() for part in raw.split(",") if part.strip())
    return frozenset(allowed)


def parse_command(command: str, *, allowed: frozenset[str] | None = None) -> list[str]:
    """Parse and validate a single argv-style command (shell=False safe)."""
    text = command.strip()
    if not text:
        raise CommandPolicyError("command must not be empty")
    if _FORBIDDEN_PATTERN.search(text):
        raise CommandPolicyError("shell metacharacters and command chaining are not allowed")

    argv = shlex.split(text, posix=(os.name != "nt"))
    if not argv:
        raise CommandPolicyError("command must not be empty")

    allowed_set = allowed if allowed is not None else load_allowed_commands()
    base = Path(argv[0]).name.lower()
    if base.endswith(".exe"):
        base = base[:-4]
    if base not in allowed_set:
        raise CommandPolicyError(f"command not allowed: {argv[0]}")

    return argv
