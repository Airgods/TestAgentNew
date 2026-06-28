"""Agent configuration: defaults and environment loading."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _load_dotenv_files() -> None:
    """Load .env from project root, then cwd (existing env vars win)."""
    project_root = Path(__file__).resolve().parent
    load_dotenv(project_root / ".env")
    load_dotenv()


_load_dotenv_files()


@dataclass
class AgentConfig:
    model: str = "gpt-4o-mini"
    max_iterations: int = 12
    system_message: str = (
        "You are a helpful assistant with access to tools. "
        "Use tools when calculation or the current time is needed. "
        "After tool results, answer concisely in the user's language."
    )


DEFAULT_CONFIG = AgentConfig()


def load_config() -> AgentConfig:
    """Build config from environment overrides."""
    model = os.environ.get("DEMO_MODEL") or os.environ.get("OPENAI_MODEL") or DEFAULT_CONFIG.model
    return AgentConfig(
        model=model.strip(),
        max_iterations=DEFAULT_CONFIG.max_iterations,
        system_message=DEFAULT_CONFIG.system_message,
    )
