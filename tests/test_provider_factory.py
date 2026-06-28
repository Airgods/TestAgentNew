"""Tests for the provider/transport factory wiring."""

from __future__ import annotations

import pytest

from agent.transports.chat_completions import OpenAIChatTransport
from agent.transports.factory import build_transport
from agent.transports.minimax import MiniMaxTransport
from config import (
    AgentConfig,
    ModelProvider,
    _PROVIDER_DEFAULTS,
    load_config,
)


def test_defaults_table_covers_every_provider():
    """Adding a new ModelProvider without defaults should fail loudly."""
    for provider in ModelProvider:
        assert provider in _PROVIDER_DEFAULTS
        assert _PROVIDER_DEFAULTS[provider].base_url
        assert _PROVIDER_DEFAULTS[provider].model
        assert _PROVIDER_DEFAULTS[provider].api_key_env


def test_openai_provider_uses_openai_chat_transport():
    defaults = _PROVIDER_DEFAULTS[ModelProvider.OPENAI]
    config = AgentConfig(
        provider=ModelProvider.OPENAI,
        api_key="sk-test",
        base_url=defaults.base_url,
        model=defaults.model,
    )
    transport = build_transport(config)
    assert isinstance(transport, OpenAIChatTransport)


def test_minimax_provider_uses_minimax_transport():
    defaults = _PROVIDER_DEFAULTS[ModelProvider.MINIMAX]
    config = AgentConfig(
        provider=ModelProvider.MINIMAX,
        api_key="sk-test",
        base_url=defaults.base_url,
        model=defaults.model,
    )
    transport = build_transport(config)
    assert isinstance(transport, MiniMaxTransport)


def test_factory_raises_when_api_key_missing():
    config = AgentConfig(
        provider=ModelProvider.OPENAI,
        api_key="",
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
    )
    with pytest.raises(ValueError, match="Missing API key"):
        build_transport(config)


def test_load_config_parses_provider_string(monkeypatch):
    monkeypatch.setenv("PROVIDER", "minimax")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("DEMO_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    config = load_config()
    assert config.provider is ModelProvider.MINIMAX
    assert config.api_key == "sk-test"
    assert config.base_url == "https://api.minimaxi.com/v1"
    assert config.model == "MiniMax-M3"


def test_load_config_rejects_unknown_provider(monkeypatch):
    monkeypatch.setenv("PROVIDER", "made-up-vendor")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    with pytest.raises(ValueError, match="Unknown PROVIDER"):
        load_config()


def test_load_config_explicit_base_url_wins(monkeypatch):
    monkeypatch.setenv("PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://my-proxy.example.com/v1")
    config = load_config()
    assert config.base_url == "https://my-proxy.example.com/v1"


def test_load_config_demo_model_overrides_default(monkeypatch):
    monkeypatch.setenv("PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.setenv("DEMO_MODEL", "gpt-4o")
    config = load_config()
    assert config.model == "gpt-4o"
