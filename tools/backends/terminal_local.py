"""Local subprocess terminal backend."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Sequence


class CommandTimeoutError(TimeoutError):
    """Raised when a command exceeds the allowed runtime."""


def run(argv: Sequence[str], cwd: Path, timeout: int = 30) -> dict[str, Any]:
    """Execute argv without a shell in cwd and capture output."""
    if not argv:
        raise ValueError("argv must not be empty")

    timeout = max(1, min(int(timeout), 300))
    try:
        result = subprocess.run(
            list(argv),
            shell=False,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise CommandTimeoutError(f"command timed out after {timeout}s") from exc

    return {
        "stdout": result.stdout,
        "stderr": result.stderr,
        "exit_code": result.returncode,
        "cwd": str(cwd),
        "argv": list(argv),
    }
