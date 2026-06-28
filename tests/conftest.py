"""Pytest fixtures — isolate AGENT_HOME."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture
def agent_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "agent_home"
    home.mkdir()
    monkeypatch.setenv("AGENT_HOME", str(home))
    return home


@pytest.fixture
def registry():
    from tools.registry import ToolRegistry
    from toolsets import register_phase1_tools

    reg = ToolRegistry()
    register_phase1_tools(reg)
    return reg
