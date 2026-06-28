"""Tool groups: register built-in tools for a given registry."""

from __future__ import annotations

import ast
import json
import operator
from datetime import datetime, timezone

from tools.registry import ToolRegistry

PHASE1_TOOLSET = ("calculate", "get_utc_time")


def _safe_calculate(expression: str) -> float:
    """Evaluate a numeric expression with ast (no names, no calls)."""
    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and type(node.op) in operators:
            return operators[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            return operators[type(node.op)](_eval(node.left), _eval(node.right))
        raise ValueError("unsupported expression")

    tree = ast.parse(expression, mode="eval")
    return _eval(tree)


def register_phase1_tools(registry: ToolRegistry) -> None:
    """Demo tools: arithmetic and UTC clock."""
    registry.register(
        name="calculate",
        schema={
            "description": (
                "Evaluate a basic arithmetic expression. "
                "Supports + - * / // % and parentheses."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "Arithmetic expression, e.g. '(12 + 8) * 3'",
                    }
                },
                "required": ["expression"],
            },
        },
        handler=lambda args: json.dumps(
            {"result": _safe_calculate(str(args.get("expression", "0")))}
        ),
    )

    registry.register(
        name="get_utc_time",
        schema={
            "description": "Return the current UTC time in ISO-8601 format.",
            "parameters": {"type": "object", "properties": {}},
        },
        handler=lambda _args: json.dumps(
            {"utc": datetime.now(timezone.utc).isoformat()}
        ),
    )


def register_toolset(registry: ToolRegistry, toolset: str = "phase1") -> None:
    if toolset == "phase1":
        register_phase1_tools(registry)
    else:
        raise ValueError(f"Unknown toolset: {toolset}")
