"""Tests for file tools and filesystem backend."""

from __future__ import annotations

import json

from tools.file_tools import register_file_tools
from tools.registry import ToolRegistry


def test_read_write_and_list_dir(agent_home):
    registry = ToolRegistry()
    register_file_tools(registry, agent_home)

    write_result = json.loads(
        registry.dispatch("write_file", {"path": "docs/note.txt", "content": "hello"})
    )
    assert write_result["written"] is True

    read_result = json.loads(registry.dispatch("read_file", {"path": "docs/note.txt"}))
    assert read_result["content"] == "hello"

    listing = json.loads(registry.dispatch("list_dir", {"path": "docs"}))
    names = {entry["name"] for entry in listing["entries"]}
    assert names == {"note.txt"}


def test_read_file_rejects_escape(agent_home):
    registry = ToolRegistry()
    register_file_tools(registry, agent_home)

    result = json.loads(registry.dispatch("read_file", {"path": "../../secret.txt"}))
    assert "error" in result
