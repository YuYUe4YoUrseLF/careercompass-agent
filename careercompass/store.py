"""SQLite session store shared by the HTTP API and the MCP server (stdlib sqlite3, see DECISIONS.md).

Concurrency: every read-modify-write of one session must run inside :func:`session_lock`, which
serialises requests for the same session within the process (the API runs as a single process;
see DECISIONS.md). Report caching uses :func:`update_existing` so a concurrent delete always wins.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from careercompass.graph.state import SessionState

_ROOT = Path(__file__).resolve().parents[1]
_DB_LOCK = threading.Lock()
_SESSION_LOCKS: dict[str, threading.Lock] = {}
_SESSION_LOCKS_GUARD = threading.Lock()


def db_path() -> Path:
    p = Path(os.getenv("CAREERCOMPASS_DB", _ROOT / "data" / "runtime" / "careercompass.sqlite3"))
    return p if p.is_absolute() else _ROOT / p


def _connect() -> sqlite3.Connection:
    p = db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=10)
    con.execute("PRAGMA secure_delete = ON")  # deleted answers are overwritten, not left in free pages
    con.execute(
        "CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, state TEXT NOT NULL, "
        "created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
    )
    return con


@contextmanager
def session_lock(session_id: str) -> Iterator[None]:
    with _SESSION_LOCKS_GUARD:
        lock = _SESSION_LOCKS.setdefault(session_id, threading.Lock())
    with lock:
        yield


def save(state: SessionState) -> None:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with _DB_LOCK, _connect() as con:
        con.execute(
            "INSERT INTO sessions (id, state, created_at, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET state = excluded.state, updated_at = excluded.updated_at",
            (state.session_id, state.model_dump_json(), now, now),
        )


def update_existing(state: SessionState) -> bool:
    """Update a session only if it still exists (never resurrects a deleted one)."""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with _DB_LOCK, _connect() as con:
        cur = con.execute(
            "UPDATE sessions SET state = ?, updated_at = ? WHERE id = ?",
            (state.model_dump_json(), now, state.session_id),
        )
        return cur.rowcount > 0


def load(session_id: str) -> SessionState | None:
    with _DB_LOCK, _connect() as con:
        row = con.execute("SELECT state FROM sessions WHERE id = ?", (session_id,)).fetchone()
    return SessionState.model_validate_json(row[0]) if row else None


def delete(session_id: str) -> bool:
    with _DB_LOCK, _connect() as con:
        cur = con.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        deleted = cur.rowcount > 0
    with _SESSION_LOCKS_GUARD:
        _SESSION_LOCKS.pop(session_id, None)
    return deleted
