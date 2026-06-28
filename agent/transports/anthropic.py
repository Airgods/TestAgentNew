"""Anthropic transport (placeholder for later)."""

from __future__ import annotations

from typing import Any, Dict, List

from agent.transports.base import AssistantMessage, ChatTransport


class AnthropicTransport(ChatTransport):
    def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> AssistantMessage:
        raise NotImplementedError("Anthropic transport not implemented yet")
