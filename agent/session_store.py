"""In-memory conversation message list."""

from __future__ import annotations

from typing import Any, Dict, List


class SessionStore:
    def __init__(self, system_message: str) -> None:
        self._messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_message}
        ]

    @property
    def messages(self) -> List[Dict[str, Any]]:
        return self._messages

    def append(self, message: Dict[str, Any]) -> None:
        self._messages.append(message)

    def append_user(self, content: str) -> None:
        self.append({"role": "user", "content": content})

    def append_assistant(self, content: str) -> None:
        self.append({"role": "assistant", "content": content})
