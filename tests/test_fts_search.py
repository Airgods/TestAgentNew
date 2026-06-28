"""Tests for FTS5 search on the SQLite memory provider."""

from __future__ import annotations

import json
import sys

import pytest

from agent.memory.sqlite_provider import SQLiteMemoryProvider
from tools.registry import ToolRegistry
from tools.search_tool import register_search_tool
from toolsets import register_toolset

pytestmark = pytest.mark.skipif(
    sys.platform.startswith("win") and sys.version_info < (3, 12),
    reason="FTS5 search only verified on supported platforms",
)


def _session(agent_home, session_id: str, messages: list[dict]) -> SQLiteMemoryProvider:
    provider = SQLiteMemoryProvider(agent_home / "sessions.db")
    provider.save(session_id, messages)
    return provider


def test_search_finds_existing_message(agent_home):
    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "Tell me about the AGENT_HOME schema."},
        {"role": "assistant", "content": "AGENT_HOME holds sessions.db and tools."},
        {"role": "user", "content": "Anything about transport?"},
        {"role": "assistant", "content": "Transport wraps OpenAI chat completions."},
    ]
    provider = _session(agent_home, "alpha", messages)
    if not provider.fts5_available:
        pytest.skip("SQLite FTS5 not available in this build")

    hits = provider.search("AGENT_HOME")
    assert hits, "expected at least one FTS hit for AGENT_HOME"
    joined = " ".join(hit[2] for hit in hits)
    assert "AGENT_HOME" in joined


def test_search_tool_dispatches(agent_home):
    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "Where is the database?"},
        {"role": "assistant", "content": "It lives under AGENT_HOME."},
    ]
    provider = _session(agent_home, "alpha", messages)
    if not provider.fts5_available:
        pytest.skip("SQLite FTS5 not available in this build")

    registry = ToolRegistry()
    register_search_tool(registry, provider, session_id="alpha")
    assert "memory_search" in registry.names

    payload = json.loads(
        registry.dispatch("memory_search", {"query": "database", "session_id": "alpha"})
    )
    assert payload["query"] == "database"
    assert payload["session_id"] == "alpha"
    assert isinstance(payload["hits"], list)


def test_register_toolset_includes_search_when_provider_given(agent_home):
    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "Hello world."},
    ]
    provider = _session(agent_home, "default", messages)
    if not provider.fts5_available:
        pytest.skip("SQLite FTS5 not available in this build")

    registry = ToolRegistry()
    register_toolset(
        registry,
        "phase1",
        memory_provider=provider,
        session_id="default",
    )
    assert "memory_search" in registry.names
