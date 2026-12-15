"""SQLite session store shared by the HTTP API and the MCP server (stdlib sqlite3, see DECISIONS.md)."""

from __future__ import annotations

import os
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

from careerquest.graph.state import SessionState

_ROOT = Path(__file__).resolve().parents[1]
_LOCK = threading.Lock()


def db_path() -> Path:
    p = Path(os.getenv("CAREERQUEST_DB", _ROOT / "data" / "runtime" / "careerquest.sqlite3"))
    return p if p.is_absolute() else _ROOT / p


def _connect() -> sqlite3.Connection:
    p = db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=10)
    con.execute(
        "CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, state TEXT NOT NULL, "
        "created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
    )
    return con


def save(state: SessionState) -> None:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with _LOCK, _connect() as con:
        con.execute(
            "INSERT INTO sessions (id, state, created_at, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET state = excluded.state, updated_at = excluded.updated_at",
            (state.session_id, state.model_dump_json(), now, now),
        )


def load(session_id: str) -> SessionState | None:
    with _LOCK, _connect() as con:
        row = con.execute("SELECT state FROM sessions WHERE id = ?", (session_id,)).fetchone()
    return SessionState.model_validate_json(row[0]) if row else None


def delete(session_id: str) -> bool:
    with _LOCK, _connect() as con:
        cur = con.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0
