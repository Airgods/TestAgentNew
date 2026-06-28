"""Tests for SQLite session persistence."""

from __future__ import annotations

from agent.memory.sqlite_provider import SQLiteMemoryProvider
from agent.memory_manager import MemoryManager
from agent.session_store import SessionStore


def test_save_and_load_roundtrip(agent_home):
    db_path = agent_home / "sessions.db"
    provider = SQLiteMemoryProvider(db_path)
    messages = [
        {"role": "system", "content": "You are helpful."},
        {"role": "user", "content": "hello"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "calculate", "arguments": "{}"},
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "name": "calculate",
            "content": '{"result": 4}',
        },
        {"role": "assistant", "content": "The answer is 4."},
    ]

    provider.save("demo", messages)
    loaded = provider.load("demo")

    assert loaded == messages


def test_memory_manager_restores_existing_session(agent_home):
    db_path = agent_home / "sessions.db"
    manager = MemoryManager(
        SQLiteMemoryProvider(db_path),
        session_id="demo",
        system_message="Fresh system prompt",
    )

    store = SessionStore("Fresh system prompt")
    store.append_user("remember this")
    store.append_assistant("got it")
    manager.save_session(store.messages)

    restored = manager.load_session()
    assert restored.messages == store.messages
    assert restored.messages[1]["content"] == "remember this"


def test_memory_manager_creates_new_session_when_empty(agent_home):
    db_path = agent_home / "sessions.db"
    manager = MemoryManager(
        SQLiteMemoryProvider(db_path),
        session_id="new",
        system_message="System A",
    )

    store = manager.load_session()
    assert store.messages == [{"role": "system", "content": "System A"}]
