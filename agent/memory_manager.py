"""Coordinate session load/save through a memory provider."""

from __future__ import annotations

from agent.memory_provider import MemoryProvider
from agent.session_store import SessionStore


class MemoryManager:
    def __init__(
        self,
        provider: MemoryProvider,
        session_id: str,
        system_message: str,
    ) -> None:
        self._provider = provider
        self._session_id = session_id
        self._system_message = system_message

    @property
    def session_id(self) -> str:
        return self._session_id

    def load_session(self) -> SessionStore:
        messages = self._provider.load(self._session_id)
        if not messages:
            return SessionStore(self._system_message)
        return SessionStore.from_messages(messages)

    def save_session(self, messages: list[dict]) -> None:
        self._provider.save(self._session_id, messages)
