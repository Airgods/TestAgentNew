"""In-memory no-op MemoryProvider (used when persistence is disabled)."""

from __future__ import annotations

from agent.memory_provider import MemoryProvider


class NullMemoryProvider(MemoryProvider):
    """Stores nothing: load returns empty list, save is a no-op."""

    def load(self, session_id: str) -> list[dict]:
        return []

    def save(self, session_id: str, messages: list[dict]) -> None:
        return None
