"""Generate (and cache) synthetic personas for evaluation (AGENTS.md B13.3).

    python scripts/gen_personas.py --per-role 15 --max-usd 2
Personas are written to evals/personas/personas.jsonl; reruns only generate what is missing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from careercompass.evaluation.llm_eval import Spend, generate_personas  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402
from careercompass.llm.client import client_for  # noqa: E402


def main() -> int:
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-role", type=int, default=15)
    ap.add_argument("--max-usd", type=float, default=2.0)
    a = ap.parse_args()
    kb = default_kb()
    llm = client_for(kb)
    if llm is None:
        print("LLM_API_KEY is not configured; cannot generate personas.")
        return 2
    spend = Spend(a.max_usd)
    rows = generate_personas(kb, llm, a.per_role, ROOT / "evals/personas/personas.jsonl", spend)
    print(
        f"{len(rows)} personas available; spent {spend.usage.cost_usd:.4f} USD in {spend.usage.calls} calls"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
