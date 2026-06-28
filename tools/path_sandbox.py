"""Resolve user paths inside AGENT_HOME and reject escapes."""

from __future__ import annotations

from pathlib import Path

class PathSandboxError(ValueError):
    """Raised when a path would escape the sandbox root."""

# 将用户路径转换为绝对路径，并确保路径在AGENT_HOME的子目录下
def resolve_safe_path(agent_home: Path, user_path: str = ".") -> Path:
    """Map a user-relative path to an absolute path under agent_home."""
    root = agent_home.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    relative = (user_path or ".").strip()
    target = (root / relative).resolve()

    if not _is_relative_to(target, root):
        raise PathSandboxError(f"path escapes AGENT_HOME: {user_path}")

    return target


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False
