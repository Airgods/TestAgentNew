"""Memory search tool: thin handler over SQLite FTS5 index."""

from __future__ import annotations

import json
from typing import Any, Dict

from agent.memory.sqlite_provider import SQLiteMemoryProvider
from tools.registry import ToolRegistry


def register_search_tool(
    registry: ToolRegistry,
    provider: SQLiteMemoryProvider,
    *,
    session_id: str,
) -> None:
    """Register `memory_search` if the underlying SQLite supports FTS5."""
    if not provider.fts5_available:
        return

    def handler(args: Dict[str, Any]) -> str:
        query = str(args.get("query", "")).strip()
        if not query:
            return json.dumps({"error": "query must not be empty"})
        limit = int(args.get("limit", 8))
        scope = str(args.get("session_id") or session_id).strip() or session_id
        hits = provider.search(query, session_id=scope, limit=limit)
        return json.dumps(
            {
                "query": query,
                "session_id": scope,
                "hits": [
                    {"session_id": hit[0], "seq": hit[1], "snippet": hit[2]}
                    for hit in hits
                ],
            },
            ensure_ascii=False,
        )

    registry.register(
        name="memory_search",
        schema={
            "description": (
                "Full-text search the local conversation history (FTS5). "
                "Use to recall earlier answers, decisions, or file paths."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search keywords, e.g. 'AGENT_HOME schema'.",
                    },
                    "session_id": {
                        "type": "string",
                        "description": (
                            "Restrict search to one session. Default: current session."
                        ),
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum hits to return (1-50). Default: 8.",
                    },
                },
                "required": ["query"],
            },
        },
        handler=handler,
    )
