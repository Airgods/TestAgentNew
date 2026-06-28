"""Tests for context window selection."""

from __future__ import annotations

from agent.context_builder import build_messages_for_model


def _messages(n: int) -> list[dict]:
    body: list[dict] = [{"role": "system", "content": "sys"}]
    for index in range(n):
        role = "user" if index % 2 == 0 else "assistant"
        body.append({"role": role, "content": f"m{index}"})
    return body


def test_short_history_passes_through():
    history = _messages(4)
    view = build_messages_for_model(history, window_size=10, summary_after=4)
    assert view.messages == history
    assert view.dropped == 0


def test_long_history_keeps_tail_only():
    history = _messages(50)
    view = build_messages_for_model(history, window_size=10, summary_after=20)
    # No recap because tail length (10) is below summary_after (20):
    # 1 system + 10 tail = 11
    assert len(view.messages) == 11
    assert view.messages[0]["role"] == "system"
    assert view.dropped == 40


def test_long_history_injects_recap_when_tail_is_long_enough():
    history = _messages(50)
    view = build_messages_for_model(history, window_size=20, summary_after=4)
    # 1 system + 1 recap + 20 tail = 22
    assert len(view.messages) == 22
    recap = view.messages[1]
    assert recap["role"] == "system"
    assert recap["content"].startswith("Recap of")


def test_window_size_zero_disables_selection():
    history = _messages(5)
    view = build_messages_for_model(history, window_size=0, summary_after=999)
    assert view.messages == history
