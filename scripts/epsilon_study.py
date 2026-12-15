"""How much do adaptive follow-ups help, and does a larger ε change that? (proxy study, several seeds)

    python scripts/epsilon_study.py --eps 0.03 0.06 0.10 --seeds 7 8 9 10 11 --out evals/reports/epsilon-study.md

Caveat written into the report: ε is used both as the follow-up trigger and as the tie window of the
tiebreak rule, so changing it changes two things at once.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from careercompass.evaluation.offline import followup_study  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402


def mean_sd(xs: list[float]) -> str:
    sd = statistics.stdev(xs) if len(xs) > 1 else 0.0
    return f"{statistics.mean(xs):+.1f} ± {sd:.1f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eps", type=float, nargs="+", default=[0.03, 0.06, 0.10])
    ap.add_argument("--seeds", type=int, nargs="+", default=[7, 8, 9, 10, 11])
    ap.add_argument("--per-role", type=int, default=30)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    lines = [
        "# 追问效果与 ε（代理研究，多种子）",
        "",
        f"每个 ε、每个种子各 {a.per_role} × 22 个模拟作答者；同一种子下三种策略使用同一批作答者。"
        f"种子：{' '.join(map(str, a.seeds))}。数值为 Top-1 百分点差，均值 ± 标准差。",
        "",
        "> ε 同时决定「何时追问」和平局规则的判定窗口，所以改变 ε 会同时改变这两件事，下表不能单独归因于追问。",
        "",
        "| ε | 自适应 − 随机 | 自适应 − 不追问 | 触发追问的会话占比 | 仅看触发追问的会话：自适应 − 不追问 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for eps in a.eps:
        kb = default_kb()
        saved = kb.config.scoring.epsilon
        kb.config.scoring.epsilon = eps
        try:
            st = followup_study(kb, a.seeds, a.per_role)
        finally:
            kb.config.scoring.epsilon = saved
        lines.append(
            f"| {eps:.2f} | {mean_sd(st.gains_vs_random)} | {mean_sd(st.gains_vs_none)} | "
            f"{100 * st.triggered_rate:.1f}% | {st.triggered_gain_vs_none:+.1f}（n={st.triggered_n}） |"
        )
        print(lines[-1], flush=True)
    text = "\n".join(lines) + "\n"
    if a.out:
        a.out.write_text(text, encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
