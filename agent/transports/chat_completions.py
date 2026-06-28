"""OpenAI Chat Completions transport."""

from __future__ import annotations
from typing import Any, Dict, List

from openai import OpenAI
from agent.transports.base import AssistantMessage, ChatTransport, TokenCallback
from agent.transports.openai_streaming import stream_chat_completion

class OpenAIChatTransport(ChatTransport):

    """Internal messages/tools -> OpenAI API -> normalized response."""

    def __init__(self, client: OpenAI, model: str) -> None:
        self._client = client
        self._model = model

    def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> AssistantMessage:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            tools=tools or None,
        )
        choice = response.choices[0].message
        return AssistantMessage(
            content=choice.content,
            tool_calls=list(choice.tool_calls or []),
        )

    def stream_complete(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        on_token: TokenCallback,
    ) -> AssistantMessage:
        return stream_chat_completion(
            self._client,
            model=self._model,
            messages=messages,
            tools=tools,
            on_token=on_token,
        )