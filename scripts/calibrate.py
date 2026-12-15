"""Monte-Carlo calibration with random answer sheets (AGENTS.md B7.8).

For every role we report its share of wins among sessions where the role was eligible
(not excluded by a hard gate). Requirement: every role within [1.5%, 10%] for each seed.

    python scripts/calibrate.py --n 10000 --seeds 1 2 3 [--mode standard] [--out report.md]
"""

from __future__ import annotations

import argparse
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from careerquest.kb.loader import default_kb  # noqa: E402
from careerquest.scoring.simulate import eligible_roles, random_policy, run_session  # noqa: E402

LO, HI = 1.5, 10.0  # B7.8 (standard mode); quick mode is checked with --hi 12, see DECISIONS.md


def calibrate(n: int, seed: int, mode: str) -> tuple[dict[str, float], dict[str, float], float]:
    kb = default_kb()
    rng = random.Random(seed)
    wins: Counter[str] = Counter()
    elig: Counter[str] = Counter()
    followups = 0
    for _ in range(n):
        run = run_session(kb, mode, random_policy(rng))
        wins[run.final.winner or ""] += 1
        for r in eligible_roles(kb, run.final.result.conditions):
            elig[r] += 1
        followups += sum(1 for t in run.trace if t.startswith("followup"))
    overall = {r: 100 * wins[r] / n for r in kb.role_order}
    conditional = {r: (100 * wins[r] / elig[r] if elig[r] else 0.0) for r in kb.role_order}
    return overall, conditional, followups / n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10000)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--mode", default="standard", choices=["quick", "standard", "deep"])
    ap.add_argument("--out", type=Path)
    ap.add_argument(
        "--hi", type=float, default=HI, help="upper bound in percent (default 10; quick mode uses 12)"
    )
    a = ap.parse_args()
    hi = a.hi
    lines = [
        f"# Calibration ({a.mode}, n={a.n} per seed)",
        "",
        "| role | " + " | ".join(f"seed {s} (cond.)" for s in a.seeds) + " |",
        "| --- | " + " | ".join("---" for _ in a.seeds) + " |",
    ]
    ok = True
    results = []
    for s in a.seeds:
        overall, cond, fu = calibrate(a.n, s, a.mode)
        results.append((s, overall, cond, fu))
        bad = {r: round(v, 2) for r, v in cond.items() if not LO <= v <= hi}
        status = "PASS" if not bad else f"FAIL {bad}"
        ok &= not bad
        print(
            f"seed {s}: min {min(cond.values()):.2f}% max {max(cond.values()):.2f}% avg followups {fu:.2f} -> {status}"
        )
    for r in results[0][1]:
        lines.append(f"| {r} | " + " | ".join(f"{c[r]:.2f}%" for _, _, c, _ in results) + " |")
    lines.append("")
    lines.append(
        "Average follow-ups per session: " + ", ".join(f"seed {s}: {fu:.2f}" for s, _, _, fu in results)
    )
    lines.append(
        f"Requirement: every role within [{LO}%, {HI}%] among eligible sessions -> {'PASS' if ok else 'FAIL'}"
    )
    if a.out:
        a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("OVERALL", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
