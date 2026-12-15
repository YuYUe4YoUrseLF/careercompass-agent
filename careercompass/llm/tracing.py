"""Minimal tracing: one JSON line per LLM call in data/runtime/traces.jsonl.

Langfuse integration is optional and not wired yet (see PROGRESS.md); the JSONL file already
contains model, latency, tokens and cost for every call.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path

_LOCK = threading.Lock()


def trace_path() -> Path:
    root = Path(__file__).resolve().parents[2]
    return Path(os.getenv("CAREERCOMPASS_TRACE_FILE", root / "data" / "runtime" / "traces.jsonl"))


def record(event: dict) -> None:
    if os.getenv("CAREERCOMPASS_TRACE", "1") == "0":
        return
    event = {"ts": datetime.now(UTC).isoformat(timespec="seconds"), **event}
    p = trace_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK, p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError:
        pass  # tracing must never break the product
