"""Chat transport abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

TokenCallback = Callable[[str], None]


@dataclass
class FunctionCall:
    name: str
    arguments: str


@dataclass
class ToolCall:
    id: str
    function: FunctionCall


@dataclass
class AssistantMessage:
    content: Optional[str]
    tool_calls: List[Any] = field(default_factory=list)


class ChatTransport(ABC):
    @abstractmethod
    def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> AssistantMessage:
        """Send messages to the model and return a normalized assistant turn."""

    def stream_complete(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        on_token: TokenCallback,
    ) -> AssistantMessage:
        """Stream tokens to `on_token`, then return the assembled assistant turn."""
        assistant = self.complete(messages, tools)
        if assistant.content and not assistant.tool_calls:
            on_token(assistant.content)
        return assistant
