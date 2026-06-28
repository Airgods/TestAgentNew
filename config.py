"""Agent configuration: defaults and environment loading."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from dotenv import load_dotenv


def _load_dotenv_files() -> None:
    """Load .env from project root, then cwd (existing env vars win)."""
    project_root = Path(__file__).resolve().parent
    load_dotenv(project_root / ".env")
    load_dotenv()


_load_dotenv_files()


class ModelProvider(str, Enum):
    """Vendor identifier for the chat model API.

    The string value is what users write in the `PROVIDER` env var and is
    also what `ModelProvider(value)` parses back into an enum member.
    """

    OPENAI = "openai"
    MINIMAX = "minimax"
    ANTHROPIC = "anthropic"


@dataclass(frozen=True)
class ProviderDefaults:
    """Per-vendor defaults that get applied when env vars are missing."""

    base_url: str
    model: str
    api_key_env: str


_PROVIDER_DEFAULTS: dict[ModelProvider, ProviderDefaults] = {
    ModelProvider.OPENAI: ProviderDefaults(
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
        api_key_env="OPENAI_API_KEY",
    ),
    ModelProvider.MINIMAX: ProviderDefaults(
        base_url="https://api.minimaxi.com/v1",
        model="MiniMax-M3",
        api_key_env="OPENAI_API_KEY",
    ),
    ModelProvider.ANTHROPIC: ProviderDefaults(
        base_url="https://api.anthropic.com",
        model="claude-3-5-sonnet-latest",
        api_key_env="ANTHROPIC_API_KEY",
    ),
}


@dataclass
class AgentConfig:
    model: str = "gpt-4o-mini"
    max_iterations: int = 12
    session_id: str = "default"
    toolset: str = "phase1"
    system_message: str = ""
    agent_home: Path = Path.home() / ".testagent"
    stream: bool = False
    persist: bool = True
    context_window_messages: int = 30
    context_summary_after: int = 12
    provider: ModelProvider = ModelProvider.OPENAI
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"


FALLBACK_SYSTEM_MESSAGE = "You are a helpful assistant."


DEFAULT_CONFIG = AgentConfig()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def resolve_agent_home() -> Path:
    """Resolve AGENT_HOME and ensure the directory exists."""
    raw = os.environ.get("AGENT_HOME", "").strip()
    home = Path(raw).expanduser() if raw else Path.home() / ".testagent"
    home.mkdir(parents=True, exist_ok=True)
    return home.resolve()


def load_config() -> AgentConfig:
    """Build config from environment overrides."""
    provider = _parse_provider(os.environ.get("PROVIDER", DEFAULT_CONFIG.provider.value))
    defaults = _PROVIDER_DEFAULTS[provider]

    api_key = os.environ.get(defaults.api_key_env, "").strip()
    if not api_key:
        # Fall back to the generic key so a single OPENAI_API_KEY covers
        # every OpenAI-compatible vendor (openai, minimax, ...).
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    base_url = os.environ.get("OPENAI_BASE_URL", "").strip() or defaults.base_url
    model = (
        os.environ.get("DEMO_MODEL")
        or os.environ.get("OPENAI_MODEL")
        or defaults.model
    ).strip()

    session_id = os.environ.get("SESSION_ID", DEFAULT_CONFIG.session_id).strip()
    if not session_id:
        session_id = DEFAULT_CONFIG.session_id
    toolset = os.environ.get("TOOLSET", DEFAULT_CONFIG.toolset).strip() or DEFAULT_CONFIG.toolset
    system_message = os.environ.get("SYSTEM_MESSAGE", "").strip()
    stream = _env_bool("STREAM", DEFAULT_CONFIG.stream)
    persist = _env_bool("PERSIST", DEFAULT_CONFIG.persist)
    context_window_messages = _env_int(
        "CONTEXT_WINDOW_MESSAGES", DEFAULT_CONFIG.context_window_messages
    )
    context_summary_after = _env_int(
        "CONTEXT_SUMMARY_AFTER", DEFAULT_CONFIG.context_summary_after
    )
    return AgentConfig(
        model=model,
        max_iterations=DEFAULT_CONFIG.max_iterations,
        session_id=session_id,
        toolset=toolset,
        system_message=system_message,
        agent_home=resolve_agent_home(),
        stream=stream,
        persist=persist,
        context_window_messages=context_window_messages,
        context_summary_after=context_summary_after,
        provider=provider,
        api_key=api_key,
        base_url=base_url,
    )


def _parse_provider(raw: str) -> ModelProvider:
    raw = raw.strip().lower()
    if not raw:
        return DEFAULT_CONFIG.provider
    try:
        return ModelProvider(raw)
    except ValueError as exc:
        valid = ", ".join(p.value for p in ModelProvider)
        raise ValueError(
            f"Unknown PROVIDER '{raw}'. Valid values: {valid}"
        ) from exc


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default
