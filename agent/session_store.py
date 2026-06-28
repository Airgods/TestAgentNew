"""In-memory conversation message list."""

from __future__ import annotations

from typing import Any, Dict, List


class SessionStore:
    def __init__(self, system_message: str) -> None:
        self._messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_message}
        ]

    @classmethod
    def from_messages(cls, messages: List[Dict[str, Any]]) -> SessionStore:
        # Create a new instance without calling __init__
        store = cls.__new__(cls)
        store._messages = [dict(message) for message in messages]
        return store

    @property
    def messages(self) -> List[Dict[str, Any]]:
        return self._messages

    def append(self, message: Dict[str, Any]) -> None:
        self._messages.append(message)

    def append_user(self, content: str) -> None:
        self.append({"role": "user", "content": content})

    def append_assistant(self, content: str) -> None:
        self.append({"role": "assistant", "content": content})

    def set_system_message(self, content: str) -> None:
        if self._messages and self._messages[0].get("role") == "system":
            self._messages[0]["content"] = content
        else:
            self._messages.insert(0, {"role": "system", "content": content})
