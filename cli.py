#!/usr/bin/env python3
"""TestAgent CLI entry point."""

from __future__ import annotations

import sys
from typing import List

from agent_factory import build_agent
from config import load_config


def _run_turn(agent, prompt: str, *, stream: bool) -> str:
    if not stream:
        return agent.run_turn(prompt)

    print("Agent: ", end="", flush=True)

    def on_token(token: str) -> None:
        print(token, end="", flush=True)

    reply = agent.run_turn(prompt, stream=True, on_token=on_token)
    print()
    return reply


def main(argv: List[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv
    config = load_config()
    agent = build_agent(config)
    print(f"TestAgent — toolset: {config.toolset}")
    print(f"Workspace: {config.agent_home}")
    if config.persist:
        print(f"Session: {config.session_id} @ {config.agent_home / 'sessions.db'}")
    else:
        print("Session: (persistence disabled, in-memory only)")
    print(f"Stream: {'on' if config.stream else 'off'}")
    print("Type 'quit' to exit.\n")

    if len(argv) > 1:
        prompt = " ".join(argv[1:]).strip()
        if prompt:
            print(f"You: {prompt}")
            if config.stream:
                _run_turn(agent, prompt, stream=True)
            else:
                print(f"Agent: {agent.run_turn(prompt)}")
            return 0

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input:
            continue
        if user_input.lower() in {"quit", "exit", "/quit"}:
            break
        if config.stream:
            _run_turn(agent, user_input, stream=True)
            print()
        else:
            print(f"Agent: {agent.run_turn(user_input)}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
