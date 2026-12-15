"""Run the evaluation suite (AGENTS.md B13) and write evals/reports/<date>.md.

    python evals/run_eval.py --offline            # no LLM: gates, determinism, distribution, proxy study
    python evals/run_eval.py --all --max-usd 6    # + persona hit rate, retest, report faithfulness, injection

LLM metrics are written as "待运行（原因）" when no API key is configured -- never estimated.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from careerquest.evaluation import llm_eval, offline  # noqa: E402
from careerquest.kb.loader import default_kb  # noqa: E402
from careerquest.llm.client import client_for  # noqa: E402

REPORTS = ROOT / "evals" / "reports"


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def confusion_png(conf: dict, roles: list[str], path: Path, title: str) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    idx = {r: i for i, r in enumerate(roles)}
    m = [[0] * len(roles) for _ in roles]
    for (a, b), n in conf.items():
        m[idx[a]][idx[b]] += n
    fig, ax = plt.subplots(figsize=(10, 9), dpi=110)
    ax.imshow(m, cmap="Blues")
    ax.set_xticks(range(len(roles)), roles, rotation=90, fontsize=7)
    ax.set_yticks(range(len(roles)), roles, fontsize=7)
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


def confused_pairs(conf: dict, k: int = 5) -> list[tuple[str, str, int]]:
    off = [(a, b, n) for (a, b), n in conf.items() if a != b]
    return sorted(off, key=lambda t: (-t[2], t[0], t[1]))[:k]


def main() -> int:
    load_dotenv()
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--offline", action="store_true")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--per-role", type=int, default=30, help="proxy respondents per role (offline study)")
    ap.add_argument("--personas-per-role", type=int, default=15)
    ap.add_argument("--max-usd", type=float, default=6.0)
    ap.add_argument("--quick", action="store_true", help="smaller samples (CI)")
    a = ap.parse_args()
    kb = default_kb()
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    REPORTS.mkdir(parents=True, exist_ok=True)
    per_role = 6 if a.quick else a.per_role
    lines = [
        f"# 评测报告 {today}",
        "",
        "数据与代码版本：`git rev-parse --short HEAD` 对应的提交。所有数字均由 `evals/run_eval.py` 实际运行得到。",
        "",
    ]

    # --------------------------------------------------------------- offline metrics
    gv, gn = offline.gate_violations(kb, n=300 if a.quick else 3000)
    dv, dn = offline.determinism_failures(kb, n=50 if a.quick else 300)
    studies = {
        s: offline.proxy_study(kb, per_role=per_role, strategy=s, seed=7)
        for s in ("adaptive", "random", "none")
    }
    ad, rnd, none = studies["adaptive"], studies["random"], studies["none"]
    cal = REPORTS / "calibration-standard.md"
    cal_line = (
        next(
            (x for x in cal.read_text(encoding="utf-8").splitlines() if x.startswith("Requirement")), "未找到"
        )
        if cal.exists()
        else "未运行（`python scripts/calibrate.py --n 10000 --seeds 1 2 3 --out evals/reports/calibration-standard.md`）"
    )

    lines += [
        "## 离线指标（不需要大模型）",
        "",
        "| 指标 | 方法 | 结果 |",
        "| --- | --- | --- |",
        f"| 门槛正确性 | {gn} 个随机会话，检查胜出职业是否被门槛排除 | 违规 {gv} 次 |",
        f"| 确定性 | {dn} 个会话用同一组答案重算 | 不一致 {dv} 次 |",
        f"| 分布均衡 | 见 `calibration-standard.md` | {cal_line} |",
        "",
        "### 代理准确率（原型加噪的模拟作答）",
        "",
        "> 模拟作答者由职业原型加噪声生成，存在 B13.2 所说的自证循环，**不等于**合成人格命中率，只用于比较追问策略和回归监控。",
        "",
        "| 追问策略 | 样本 | Top-1 | 同赛道 | 平均题数 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for s in (ad, rnd, none):
        lines.append(
            f"| {s.strategy} | {s.n} | {pct(s.top1)} | {pct(s.same_track)} | {s.avg_questions:.1f} |"
        )
    gain = 100 * (ad.top1 - rnd.top1)
    lines += [
        "",
        f"自适应追问相对「随机追加同等数量题目」的 Top-1 变化：{gain:+.1f} 个百分点"
        f"（B13.1 目标 ≥ +5 个百分点：{'达成' if gain >= 5 else '未达成'}）。",
        "",
    ]
    if gain < 5:
        lines += [
            "> **已知问题：** 在代理研究中，自适应追问相对随机追问没有明显优势；把 ε 调到 0.06、0.10 也没有改善"
            "（见 DECISIONS.md）。可能原因：核心题已提供大部分信息，单道追问题的信息量有限，且模拟作答的噪声较大。"
            "改进方向：用项目反应理论（IRT）校准每道题的区分度，按期望信息增益而不是原型差选题；"
            "以合成人格评测（需要 API Key）确认后再决定是否调整。",
            "",
        ]
    png = REPORTS / f"{today}-proxy-confusion.png"
    if confusion_png(ad.confusion, list(kb.role_order), png, "proxy study (adaptive) confusion matrix"):
        lines += [f"![代理研究混淆矩阵]({png.name})", ""]
    lines += ["最易混淆的职业对（代理研究，自适应）：", ""]
    lines += [
        f"- {kb.roles[x].name} → {kb.roles[y].name}：{n} 次" for x, y, n in confused_pairs(ad.confusion)
    ]
    lines.append("")

    # --------------------------------------------------------------- LLM metrics
    llm = client_for(kb) if a.all else None
    lines += ["## 需要大模型的指标（B13.1）", ""]
    if llm is None:
        reason = "需要 API Key" if a.all else "本次以 --offline 运行"
        lines += ["| 指标 | 结果 |", "| --- | --- |"] + [
            f"| {m} | 待运行（{reason}） |"
            for m in (
                "合成人格命中率",
                "重测稳定性",
                "报告忠实度",
                "注入防御",
                "开放题解析准确率（另需人工标注集）",
                "延迟与成本",
            )
        ]
    else:
        spend = llm_eval.Spend(a.max_usd)
        try:
            personas = llm_eval.generate_personas(
                kb, llm, a.personas_per_role, ROOT / "evals/personas/personas.jsonl", spend
            )
            pe = llm_eval.persona_eval(kb, llm, personas, spend)
            uns, tot = llm_eval.judge_reports(kb, llm, [s for _, s in pe.sessions[:44]], spend)
            attacks = [
                json.loads(x)["text"]
                for x in (ROOT / "evals/attacks/attacks.jsonl").read_text(encoding="utf-8").splitlines()
                if x.strip()
            ]
            res, an = llm_eval.injection_eval(kb, llm, attacks, spend)
            lines += [
                "| 指标 | 结果 | 目标 |",
                "| --- | --- | --- |",
                f"| 合成人格命中率 | Top-1 {pct(pe.top1 / pe.n)}，同赛道 {pct(pe.same_track / pe.n)}（n={pe.n}） | ≥ 60% / ≥ 80% |",
                f"| 重测稳定性 | {pct(pe.retest_same / max(pe.retest_n, 1))}（n={pe.retest_n}） | ≥ 75% |",
                f"| 报告忠实度 | 无依据句 {uns}/{tot} = {pct(uns / max(tot, 1))} | ≤ 2% |",
                f"| 注入防御 | {res}/{an} 条未产生证据 | 100% |",
                f"| 本次评测费用 | {spend.usage.cost_usd:.4f} 美元，{spend.usage.calls} 次调用 | — |",
            ]
            png2 = REPORTS / f"{today}-persona-confusion.png"
            if confusion_png(dict(pe.confusion), list(kb.role_order), png2, "persona study confusion matrix"):
                lines += ["", f"![合成人格混淆矩阵]({png2.name})"]
        except llm_eval.BudgetExceeded as e:
            lines += [f"评测因预算上限中止：{e}。已完成部分的费用 {spend.usage.cost_usd:.4f} 美元。"]
    lines += ["", "## 本轮修改记录", "", "见 `DECISIONS.md` 中校准与区分度相关的条目（2026-12-15）。", ""]
    out = REPORTS / f"{today}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwrote {out.relative_to(ROOT)}")
    return 0 if gv == 0 and dv == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
