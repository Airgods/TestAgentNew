"""Tests for ToolRegistry."""

from __future__ import annotations

import json
import os


def test_register_and_dispatch(registry):
    result = json.loads(registry.dispatch("calculate", {"expression": "2 + 2"}))
    assert result["result"] == 4.0


def test_unknown_tool(registry):
    result = json.loads(registry.dispatch("missing", {}))
    assert "error" in result


def test_get_definitions(registry):
    defs = registry.get_definitions()
    names = {d["function"]["name"] for d in defs}
    assert names == {"calculate", "get_utc_time"}


def test_agent_home_isolated(agent_home):
    assert os.environ["AGENT_HOME"] == str(agent_home)
