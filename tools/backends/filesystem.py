"""Local filesystem backend constrained to AGENT_HOME."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def read_file(path: Path, *, max_bytes: int = 1_000_000) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"not a file: {path}")
    data = path.read_bytes()
    if len(data) > max_bytes:
        raise ValueError(f"file too large (> {max_bytes} bytes): {path}")
    return {
        "path": str(path),
        "content": data.decode("utf-8"),
        "size": len(data),
    }


def write_file(path: Path, content: str) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = content.encode("utf-8")
    path.write_bytes(encoded)
    return {
        "path": str(path),
        "size": len(encoded),
        "written": True,
    }


def list_dir(path: Path) -> dict[str, Any]:
    if not path.is_dir():
        raise NotADirectoryError(f"not a directory: {path}")

    entries = []
    for child in sorted(path.iterdir(), key=lambda p: p.name.lower()):
        entry: dict[str, Any] = {
            "name": child.name,
            "type": "dir" if child.is_dir() else "file",
        }
        if child.is_file():
            entry["size"] = child.stat().st_size
        entries.append(entry)

    return {"path": str(path), "entries": entries}
