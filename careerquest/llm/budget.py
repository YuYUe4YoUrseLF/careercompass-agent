"""Per-session and daily spending limits (AGENTS.md B14)."""

from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path

from careerquest.kb.schema import BudgetConfig

_LOCK = threading.Lock()


def _ledger_path() -> Path:
    root = Path(__file__).resolve().parents[2]
    return Path(os.getenv("CAREERQUEST_BUDGET_FILE", root / "data" / "runtime" / "budget.json"))


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def daily_spent() -> float:
    p = _ledger_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0.0
    return float(data.get(_today(), 0.0))


def add_daily(cost: float) -> None:
    if cost <= 0:
        return
    p = _ledger_path()
    with _LOCK:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = {k: v for k, v in data.items() if k >= _today()[:8]}  # keep current month only
        data[_today()] = float(data.get(_today(), 0.0)) + cost
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass


def allowed(session_cost: float, cfg: BudgetConfig) -> tuple[bool, str]:
    if session_cost >= cfg.per_session_usd:
        return False, f"session budget reached ({session_cost:.4f} >= {cfg.per_session_usd} USD)"
    if daily_spent() >= cfg.daily_usd:
        return False, f"daily budget reached ({cfg.daily_usd} USD)"
    return True, ""
