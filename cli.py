#!/usr/bin/env python3
"""TestAgent CLI entry point."""

from __future__ import annotations

import os
import sys
from typing import List

from openai import OpenAI

from agent.conversation_loop import Agent
from agent.transports.chat_completions import OpenAIChatTransport
from config import load_config
from toolsets import register_toolset
from tools.registry import ToolRegistry


def build_client() -> OpenAI:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        print("Error: set OPENAI_API_KEY before running TestAgent", file=sys.stderr)
        sys.exit(1)
    base_url = os.environ.get("OPENAI_BASE_URL", "").strip() or None
    return OpenAI(api_key=api_key, base_url=base_url)


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_toolset(registry, "phase1")
    return registry


def build_agent() -> Agent:
    # Load the configuration
    config = load_config()
    # Build the tool registry
    registry = build_registry()
    # Build the client
    client = build_client()
    # Build the transport
    transport = OpenAIChatTransport(client, model=config.model)
    # Build the agent
    return Agent(transport, registry, config)


def main(argv: List[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv
    agent = build_agent()
    print("TestAgent — Phase 1 (tools: calculate, get_utc_time)")
    print("Type 'quit' to exit.\n")

    if len(argv) > 1:
        prompt = " ".join(argv[1:]).strip()
        if prompt:
            print(f"You: {prompt}")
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
        reply = agent.run_turn(user_input)
        print(f"Agent: {reply}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
