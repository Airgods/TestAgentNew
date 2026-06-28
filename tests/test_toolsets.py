"""Tests for toolset registration."""

from __future__ import annotations

from toolsets import DEV_TOOLSET, PHASE1_TOOLSET, register_toolset
from tools.registry import ToolRegistry


def test_phase1_toolset(registry):
    names = {item["function"]["name"] for item in registry.get_definitions()}
    assert names == set(PHASE1_TOOLSET)


def test_dev_toolset(agent_home):
    registry = ToolRegistry()
    register_toolset(registry, "dev", agent_home=agent_home)
    names = {item["function"]["name"] for item in registry.get_definitions()}
    assert names == set(DEV_TOOLSET)
