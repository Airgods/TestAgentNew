"""SQLite-backed session storage with optional FTS5 index."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Tuple

from agent.memory_provider import MemoryProvider

_MESSAGE_KNOWN_KEYS = frozenset({"role", "content"})


class SQLiteMemoryProvider(MemoryProvider):
    """Persist conversation messages in a local SQLite database."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @property
    def db_path(self) -> Path:
        return self._db_path

    @property
    def fts5_available(self) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT sqlite_compileoption_used('ENABLE_FTS5')"
            ).fetchone()
        return bool(row and row[0])

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    session_id TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT,
                    extra_json TEXT,
                    PRIMARY KEY (session_id, seq),
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                """
            )
            if self.fts5_available:
                conn.executescript(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
                        content,
                        session_id UNINDEXED,
                        seq UNINDEXED,
                        tokenize = 'unicode61'
                    );
                    """
                )

    def load(self, session_id: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content, extra_json
                FROM messages
                WHERE session_id = ?
                ORDER BY seq
                """,
                (session_id,),
            ).fetchall()

        return [_row_to_message(role, content, extra_json) for role, content, extra_json in rows]

    def save(self, session_id: str, messages: list[dict]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, created_at, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (session_id, now, now),
            )
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            if self.fts5_available:
                conn.execute(
                    "DELETE FROM messages_fts WHERE session_id = ?", (session_id,)
                )
            for seq, message in enumerate(messages):
                role, content, extra_json = _message_to_row(message)
                conn.execute(
                    """
                    INSERT INTO messages (session_id, seq, role, content, extra_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (session_id, seq, role, content, extra_json),
                )
                if self.fts5_available and content:
                    conn.execute(
                        """
                        INSERT INTO messages_fts (content, session_id, seq)
                        VALUES (?, ?, ?)
                        """,
                        (content, session_id, seq),
                    )

    def search(
        self,
        query: str,
        *,
        session_id: str | None = None,
        limit: int = 8,
    ) -> List[Tuple[str, int, str]]:
        """Full-text search over stored message contents.

        Returns a list of `(session_id, seq, snippet)` tuples ordered by
        rank. Falls back to an empty list if FTS5 is unavailable.
        """
        if not self.fts5_available or not query.strip():
            return []
        like_pattern = f"%{query.strip()}%"
        sql = """
            SELECT session_id, seq,
                   snippet(messages_fts, 0, '[', ']', '...', 16) AS snippet
            FROM messages_fts
            WHERE messages_fts MATCH ?
        """
        params: list[Any] = [self._build_fts_query(query)]
        if session_id is not None:
            sql += " AND session_id = ?"
            params.append(session_id)
        sql += " ORDER BY rank LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        # Unused but kept for callers that want LIKE-style fallback later.
        _ = like_pattern
        return [(row[0], int(row[1]), str(row[2])) for row in rows]

    @staticmethod
    def _build_fts_query(query: str) -> str:
        # Quote each whitespace-separated token so FTS5 treats them as
        # literal terms rather than operators. Falls back to the raw
        # query if quoting produces nothing.
        tokens = [token for token in query.split() if token]
        quoted = " ".join(f'"{token}"' for token in tokens)
        return quoted or query


def _message_to_row(message: dict[str, Any]) -> tuple[str, str | None, str | None]:
    role = str(message["role"])
    content = message.get("content")
    if content is not None:
        content = str(content)

    extra = {key: value for key, value in message.items() if key not in _MESSAGE_KNOWN_KEYS}
    extra_json = json.dumps(extra, ensure_ascii=False) if extra else None
    return role, content, extra_json


def _row_to_message(role: str, content: str | None, extra_json: str | None) -> dict[str, Any]:
    message: dict[str, Any] = {"role": role}
    if content is not None:
        message["content"] = content
    if extra_json:
        message.update(json.loads(extra_json))
    return message
