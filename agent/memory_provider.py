"""Memory provider ABC (placeholder)."""

from __future__ import annotations

from abc import ABC, abstractmethod


class MemoryProvider(ABC):
    @abstractmethod
    def load(self, session_id: str) -> list[dict]:
        ...

    @abstractmethod
    def save(self, session_id: str, messages: list[dict]) -> None:
        ...
