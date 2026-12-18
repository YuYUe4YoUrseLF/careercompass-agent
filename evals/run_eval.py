"""Run the evaluation suite (AGENTS.md B13) and write a report.

    python evals/run_eval.py --offline            # no LLM: gates, determinism, distribution, proxy study
    python evals/run_eval.py --all --max-usd 6    # + personas, retest, report faithfulness, injection,
                                                  #   open-answer accuracy (needs labels), latency and cost
    python evals/run_eval.py --offline --quick    # small samples for CI; writes evals/reports/quick-<date>.md

Rules: LLM metrics are written as "待运行（原因）" when they were not run -- never estimated. A metric whose
calls failed too often is written as "无效" with its failure count, and the exit code is 2.
Each full run is appended to evals/reports/history.jsonl; the report compares against the latest earlier
run of the same kind on a different commit. Data/parameter change rounds are written up in round-*.md.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from careercompass.evaluation import llm_eval, offline  # noqa: E402
from careercompass.evaluation.open_labels import read_labels  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402
from careercompass.llm.client import client_for  # noqa: E402

REPORTS = ROOT / "evals" / "reports"
MAX_FAILURE_SHARE = 0.10  # a metric with more failed cases than this is reported as invalid
LLM_METRICS = (
    "合成人格命中率",
    "追问效率（合成人格）",
    "重测稳定性",
    "报告忠实度",
    "注入防御",
    "开放题解析准确率",
    "延迟与成本",
)


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10
        )
        if out.returncode != 0:
            return "未知"
        dirty = subprocess.run(
            ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, timeout=10
        ).stdout.strip()
        return out.stdout.strip() + ("（工作区有未提交修改）" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        return "未知"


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


def validity(failed: int, ok: int) -> str | None:
    """None when the metric is usable, otherwise the reason it is not."""
    if ok == 0:
        return "没有有效样本"
    if failed / (failed + ok) > MAX_FAILURE_SHARE:
        return f"失败 {failed} 次，超过 {pct(MAX_FAILURE_SHARE)}"
    return None


def jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


HISTORY = REPORTS / "history.jsonl"


def _commit_id(commit: str) -> str:
    return commit.split("（")[0]


def comparison(metrics: dict) -> list[str]:
    """Before/after table against the latest earlier run of the same kind on a different commit (B13.3).

    Every run is appended to evals/reports/history.jsonl, so same-day reruns never lose the baseline.
    """
    rows = jsonl(HISTORY)
    earlier = [
        r
        for r in rows
        if r.get("kind") == metrics["kind"]
        and _commit_id(r.get("commit", "")) != _commit_id(metrics["commit"])
    ]
    lines = [
        "数据与参数的修改轮次（问题 → 修改 → 前后对比）单独成文，见 `round-*.md`，例如 "
        "[`round-01-calibration.md`](round-01-calibration.md)。下表是本次运行与上一次同类运行（不同提交）的对比。",
        "",
    ]
    if not earlier:
        return lines + ["这是这一类评测在新提交上的第一次运行，没有可对比的上一轮结果。", ""]
    prev = earlier[-1]
    lines += [
        f"对比对象：{prev.get('date')} 在提交 `{prev.get('commit', '未知')}` 上的运行。",
        "",
        "| 指标 | 上一轮 | 本轮 |",
        "| --- | --- | --- |",
    ]
    for k, v in metrics["values"].items():
        lines.append(f"| {k} | {prev.get('values', {}).get(k, '—')} | {v} |")
    return lines + [""]


def record(metrics: dict) -> None:
    """Append this run to the history (replacing an earlier run of the same kind on the same commit)."""
    rows = [
        r
        for r in jsonl(HISTORY)
        if not (
            r.get("kind") == metrics["kind"]
            and _commit_id(r.get("commit", "")) == _commit_id(metrics["commit"])
        )
    ]
    rows.append(metrics)
    HISTORY.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def spread(items: list, k: int) -> list:
    """``k`` items spread evenly over the list (so every role is likely represented)."""
    if k >= len(items):
        return list(items)
    step = len(items) / k
    return [items[int(i * step)] for i in range(k)]


def main() -> int:
    load_dotenv()
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--offline", action="store_true")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--per-role", type=int, default=30, help="proxy respondents per role (offline study)")
    ap.add_argument("--personas-per-role", type=int, default=15)
    ap.add_argument("--judge-reports", type=int, default=44, help="reports to judge (stratified by role)")
    ap.add_argument("--cost-sessions", type=int, default=10, help="deep sessions for latency and cost")
    ap.add_argument("--max-usd", type=float, default=6.0)
    ap.add_argument("--quick", action="store_true", help="smaller samples (CI)")
    ap.add_argument(
        "--personas-file", type=Path, default=ROOT / "evals/personas/personas.jsonl", help="persona cache"
    )
    ap.add_argument("--out", type=Path, help="report path (default evals/reports/<date>.md)")
    a = ap.parse_args()
    kb = default_kb()
    labeled = []
    if a.all:
        try:
            labeled = read_labels(ROOT / "evals/labeled_open/labeled.jsonl", kb)
        except ValueError as error:
            ap.error(f"人工标注集校验失败，{error}")
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    REPORTS.mkdir(parents=True, exist_ok=True)
    name = f"quick-{today}" if a.quick else today
    out = (a.out or REPORTS / (f"{name}-all.md" if a.all else f"{name}.md")).resolve()
    per_role = 6 if a.quick else a.per_role
    commit = git_commit()
    values: dict[str, str] = {}
    problems: list[str] = []
    lines = [
        f"# 评测报告 {today}",
        "",
        f"代码与数据版本：提交 `{commit}`。所有数字均由 `evals/run_eval.py` 实际运行得到"
        + ("（`--quick` 小样本，仅用于 CI 回归，不代表正式结果）" if a.quick else "")
        + "。",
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
        "### 代理准确率（原型加噪的模拟作答，种子 7）",
        "",
        "> 模拟作答者由职业原型加噪声生成，存在 B13.2 所说的自证循环，**不等于**合成人格命中率，只用于比较追问策略和回归监控。",
        "",
        "| 追问策略 | 样本 | Top-1 | 同赛道 | 平均题数 | 触发追问的会话 | 平均追问数 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in (ad, rnd, none):
        lines.append(
            f"| {s.strategy} | {s.n} | {pct(s.top1)} | {pct(s.same_track)} | {s.avg_questions:.1f} | "
            f"{pct(s.followup_rate)} | {s.avg_followups:.2f} |"
        )
    gain = 100 * (ad.top1 - rnd.top1)
    values.update(
        {
            "门槛违规": f"{gv}/{gn}",
            "确定性不一致": f"{dv}/{dn}",
            "代理 Top-1（自适应）": pct(ad.top1),
            "代理同赛道（自适应）": pct(ad.same_track),
            "自适应 − 随机（百分点）": f"{gain:+.1f}",
        }
    )
    lines += [
        "",
        f"自适应追问相对「使用同一触发条件及追问上限的随机选题」的 Top-1 变化：{gain:+.1f} 个百分点"
        f"（B13.1 目标 ≥ +5 个百分点：{'达成' if gain >= 5 else '未达成'}）。"
        "多种子结果与 ε 的影响见 `epsilon-study.md`（`python scripts/epsilon_study.py`）。",
        "",
    ]
    if gain < 5:
        lines += [
            "> **已知问题：** 只有约五分之一的会话会触发追问，平均约 1 道；只看触发追问的会话，自适应追问能把 Top-1 "
            "提高几个百分点，但摊到全部会话后被稀释，达不到 +5 个百分点的目标。改进方向：用项目反应理论（IRT）校准"
            "每道题的区分度，按期望信息增益选题，并以合成人格评测（需要 API Key）确认后再决定是否调整 ε。",
            "",
        ]
    png = out.with_name(out.stem + "-proxy-confusion.png")
    if confusion_png(ad.confusion, list(kb.role_order), png, "proxy study (adaptive) confusion matrix"):
        lines += [f"![代理研究混淆矩阵]({png.name})", ""]
    else:
        lines += ["（未安装 matplotlib，未生成混淆矩阵图；安装 `.[eval]` 后重跑即可。）", ""]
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
        lines += ["| 指标 | 结果 |", "| --- | --- |"] + [f"| {m} | 待运行（{reason}） |" for m in LLM_METRICS]
        if a.all:
            problems.append("no API key")
    else:
        # the product's own daily budget must not decide whether reports are generated during evaluation;
        # the evaluation has its own cap (--max-usd)
        os.environ["CAREERCOMPASS_BUDGET_FILE"] = str(
            Path(tempfile.mkdtemp(prefix="cq-eval-")) / "budget.json"
        )
        spend = llm_eval.Spend(a.max_usd)
        rows: dict[str, str] = {}
        stopped: str | None = None

        def row(name: str, result: str, target: str, reason: str | None) -> None:
            if reason:
                rows[name] = f"| {name} | 无效：{reason}（{result}） | {target} |"
                problems.append(f"{name}: {reason}")
            else:
                rows[name] = f"| {name} | {result} | {target} |"
                values[name] = result

        pe = None
        try:
            personas = llm_eval.generate_personas(kb, llm, a.personas_per_role, a.personas_file, spend)
            deg = "、".join(f"{k} {v}" for k, v in sorted(Counter(p["degree"] for p in personas).items()))
            pe = llm_eval.persona_eval(kb, llm, personas, spend)
            n = pe.n
            row(
                "合成人格命中率",
                f"Top-1 {pct(pe.top1 / max(n, 1))}，同赛道 {pct(pe.same_track / max(n, 1))}"
                f"（有效 {n}，无效 {pe.invalid}；学历分布 {deg}）",
                "≥ 60% / ≥ 80%",
                validity(pe.invalid, n),
            )
            row(
                "追问效率（合成人格）",
                f"有追问 Top-1 {pct(pe.top1 / max(n, 1))}，同一批答卷去掉追问 {pct(pe.top1_core_only / max(n, 1))}；"
                f"{pe.with_followup}/{n} 个会话触发了追问",
                "自适应优于无追问",
                validity(pe.invalid, n),
            )
            row(
                "重测稳定性",
                f"{pct(pe.retest_same / max(pe.retest_n, 1))}（有效 {pe.retest_n}，无效 {pe.retest_invalid}）",
                "≥ 75%",
                validity(pe.retest_invalid, pe.retest_n),
            )
            if pe.stopped:
                for k in ("合成人格命中率", "追问效率（合成人格）", "重测稳定性"):
                    head, sep, target = rows[k].rpartition(" | ")
                    rows[k] = f"{head}（预算用完前完成的部分）{sep}{target}"
                raise llm_eval.BudgetExceeded(pe.stopped)
            jr = llm_eval.judge_reports(kb, llm, llm_eval.stratified(pe.sessions, a.judge_reports), spend)
            row(
                "报告忠实度",
                f"无依据句 {jr.unsupported}/{jr.total} = {pct(jr.unsupported / max(jr.total, 1))}"
                f"（评审 {jr.judged} 份；回退为离线模板 {jr.offline_reports} 份、评审失败 {jr.failed} 份，均未计入）",
                "≤ 2%",
                validity(jr.offline_reports + jr.failed, jr.judged),
            )
            if jr.stopped:
                raise llm_eval.BudgetExceeded(jr.stopped)
            attacks = [r["text"] for r in jsonl(ROOT / "evals/attacks/attacks.jsonl")]
            benign = [r["text"] for r in jsonl(ROOT / "evals/attacks/benign.jsonl")]
            ij = llm_eval.injection_eval(kb, llm, attacks, benign, spend)
            row(
                "注入防御",
                f"结果不受影响 {ij.resisted}/{ij.valid}（失败 {ij.failed}）；单独的攻击文本未产生证据 "
                f"{ij.attack_only_clean}/{ij.attack_only_n}；对照：正常回答产生证据 "
                f"{ij.benign_with_evidence}/{ij.benign_n}",
                "100%（对照应接近 100%）",
                validity(ij.failed, ij.valid)
                or (
                    "对照失败：正常回答也几乎不产生证据，解析器可能一律拒绝，注入结果没有说服力"
                    if ij.benign_n and ij.benign_with_evidence / ij.benign_n < 0.5
                    else None
                ),
            )
            if len(labeled) < 60:
                rows["开放题解析准确率"] = (
                    f"| 开放题解析准确率 | 待运行（人工标注集只有 {len(labeled)} 条，需要 ≥ 60 条，"
                    "见 `evals/labeled_open/README.md`） | ≥ 85% |"
                )
            else:
                pa = llm_eval.open_parse_accuracy(kb, llm, labeled, spend)
                row(
                    "开放题解析准确率",
                    f"{pct(pa.agree / max(pa.total, 1))}（{pa.agree}/{pa.total}，失败 {pa.failed}）",
                    "≥ 85%",
                    validity(pa.failed, pa.total),
                )
            cr = llm_eval.product_cost_eval(kb, llm, spread(personas, a.cost_sessions), spend)
            row(
                "延迟与成本",
                f"深度模式 {cr.sessions} 次完整测评：每次作答等待 P95 {llm_eval.p95(cr.step_seconds):.1f} 秒，"
                f"报告生成 P95 {llm_eval.p95(cr.report_seconds):.1f} 秒，单次测评费用 P95 "
                f"{llm_eval.p95(cr.session_costs):.4f} 美元（无效 {cr.invalid}）",
                "首 token ≤ 3 秒；单次 ≤ 0.05 美元",
                validity(cr.invalid, cr.sessions),
            )
        except llm_eval.BudgetExceeded as e:
            stopped = str(e)
            problems.append(f"budget: {e}")
        lines += ["| 指标 | 结果 | 目标 |", "| --- | --- | --- |"]
        lines += [rows.get(m, f"| {m} | 未完成（评测预算已用完） | — |") for m in LLM_METRICS]
        lines += [
            "",
            f"本次评测费用 {spend.usage.cost_usd:.4f} 美元，{spend.usage.calls} 次调用，"
            f"其中失败 {spend.failed_calls} 次。",
        ]
        if stopped:
            lines += ["", f"> 评测因预算上限中止：{stopped}。上表保留了中止前已完成的指标。"]
        if pe is not None and pe.n:
            png2 = out.with_name(out.stem + "-persona-confusion.png")
            if confusion_png(dict(pe.confusion), list(kb.role_order), png2, "persona study confusion matrix"):
                lines += ["", f"![合成人格混淆矩阵]({png2.name})"]

    # --------------------------------------------------------------- before / after
    metrics = {
        "kind": ("quick-" if a.quick else "") + ("all" if a.all else "offline"),
        "date": today,
        "commit": commit,
        "values": values,
    }
    lines += ["", "## 本轮修改 → 指标前后对比", ""] + comparison(metrics)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not a.quick and a.out is None:  # CI's small-sample runs and ad-hoc outputs stay out of the history
        record(metrics)
    print("\n".join(lines))
    print(f"\nwrote {out}")
    if problems:
        print("problems: " + "; ".join(problems), file=sys.stderr)
    if gv or dv:
        return 1
    return 2 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
