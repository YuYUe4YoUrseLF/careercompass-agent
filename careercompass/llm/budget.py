"""Per-session and daily spending limits (AGENTS.md B14)."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from careercompass.kb.schema import BudgetConfig

from . import tracing

_LOCK = threading.Lock()


def _ledger_path() -> Path:
    root = Path(__file__).resolve().parents[2]
    return Path(os.getenv("CAREERCOMPASS_BUDGET_FILE", root / "data" / "runtime" / "budget.json"))


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


@contextmanager
def _file_lock(p: Path):
    """Cross-process lock on POSIX (fcntl); a no-op elsewhere."""
    p.parent.mkdir(parents=True, exist_ok=True)
    lock_path = p.with_suffix(p.suffix + ".lock")
    with _LOCK, open(lock_path, "a+") as fh:
        try:
            import fcntl

            fcntl.flock(fh, fcntl.LOCK_EX)
        except (ImportError, OSError):  # pragma: no cover - non-POSIX
            pass
        try:
            yield
        finally:
            try:
                import fcntl

                fcntl.flock(fh, fcntl.LOCK_UN)
            except (ImportError, OSError):  # pragma: no cover
                pass


def _read(p: Path) -> dict:
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def daily_spent() -> float:
    return float(_read(_ledger_path()).get(_today(), 0.0))


def add_daily(cost: float) -> None:
    if cost <= 0:
        return
    p = _ledger_path()
    try:
        with _file_lock(p):
            data = _read(p)
            month = _today()[:8]
            data = {k: v for k, v in data.items() if k.startswith(month)}  # keep the current month only
            data[_today()] = float(data.get(_today(), 0.0)) + cost
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            tmp.replace(p)
    except OSError:
        pass


def allowed(session_cost: float, cfg: BudgetConfig) -> tuple[bool, str]:
    """Return (allowed, reason-in-Chinese). Refusals are also written to the trace log."""
    if session_cost >= cfg.per_session_usd:
        why = f"本次测评的大模型费用已达到上限（{cfg.per_session_usd} 美元）"
    elif daily_spent() >= cfg.daily_usd:
        why = f"今日大模型费用已达到上限（{cfg.daily_usd} 美元）"
    else:
        return True, ""
    tracing.record(
        {"task": "budget", "event": "limit_reached", "reason": why, "session_cost": round(session_cost, 6)}
    )
    return False, why


DEMO_DAILY_CALLS = 30


def demo_quota(session_id: str = "", task: str = "") -> bool:
    """Check availability or atomically reserve one provider attempt, including failures."""
    if task and (not session_id or task not in {"open_parser", "report", "report_selection"}):
        return False
    try:
        path = _ledger_path().with_suffix(".quota.sqlite3")
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=3)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS attempts(day TEXT, sid TEXT, kind TEXT)")
            day = _today()
            if (
                db.execute("SELECT COUNT(*) FROM attempts WHERE day=?", (day,)).fetchone()[0]
                >= DEMO_DAILY_CALLS
            ):
                return False
            if task:
                kind = "open" if task == "open_parser" else "report"
                count = db.execute(
                    "SELECT COUNT(*) FROM attempts WHERE sid=? AND kind=?", (session_id, kind)
                ).fetchone()[0]
                if count >= (2 if kind == "open" else 1):
                    return False
                db.execute("INSERT INTO attempts VALUES (?,?,?)", (day, session_id, kind))
            return True
    except (OSError, sqlite3.Error):
        return False
