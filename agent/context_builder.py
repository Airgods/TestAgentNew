"""Select a context window for the model from the full session history.

SQLite stores the entire `messages` list for a session. The model only
needs a relevant subset per turn. This module keeps the recent N
messages verbatim and folds the older ones into a single system
"recap" message that pre-pends the kept window.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class ContextWindow:
    """Selection of messages to send to the model."""

    messages: List[Dict[str, Any]]
    dropped: int


def _truncate_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)] + "..."


def _summarize_message(message: Dict[str, Any]) -> str:
    role = message.get("role", "?")
    content = message.get("content")
    if not content:
        if message.get("tool_calls"):
            calls = ",".join(
                tc.get("function", {}).get("name", "?")
                for tc in message["tool_calls"]
            )
            return f"{role} called tools [{calls}]"
        return f"{role} (no content)"
    return f"{role}: {_truncate_text(str(content), 240)}"


def build_messages_for_model(
    messages: List[Dict[str, Any]],
    *,
    window_size: int = 30,
    summary_after: int = 12,
) -> ContextWindow:
    """Return a windowed view: system + (recap) + tail of `messages`.

    - Keeps the original system message (index 0) intact
    - If the kept non-system tail length exceeds `summary_after`,
      older tail messages are collapsed into a single `role: system`
      recap message inserted right after the system row
    - Total kept messages: 1 system + (optional recap) + last
      `window_size` non-system messages
    """
    if not messages:
        return ContextWindow(messages=[], dropped=0)

    if window_size <= 0:
        return ContextWindow(messages=list(messages), dropped=0)

    system = messages[0] if messages[0].get("role") == "system" else None
    body = messages[1:] if system else list(messages)
    total = len(body)
    tail = body[-window_size:]
    dropped = total - len(tail)
    use_summary = dropped > 0 and len(tail) >= summary_after

    result: List[Dict[str, Any]] = []
    if system is not None:
        result.append(system)

    if use_summary and dropped > 0:
        recap_lines = [
            f"Recap of {dropped} earlier message(s) (omitted to fit the context window):"
        ]
        for message in body[:dropped]:
            recap_lines.append("- " + _summarize_message(message))
        result.append({"role": "system", "content": "\n".join(recap_lines)})

    result.extend(tail)
    return ContextWindow(messages=result, dropped=dropped)
