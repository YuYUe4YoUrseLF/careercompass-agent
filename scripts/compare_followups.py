"""Compare follow-up selectors while holding the proxy protocol fixed."""

import argparse
import statistics
import sys
from collections import Counter
from pathlib import Path
from random import Random
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from careercompass.evaluation import offline  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402
from careercompass.scoring import adaptive  # noqa: E402
from careercompass.scoring.engine import score  # noqa: E402
from careercompass.scoring.simulate import run_session  # noqa: E402
from careercompass.scoring.tiebreak import resolve  # noqa: E402
from careercompass.scoring.types import Answer  # noqa: E402


def equal_budget(kb, seed: int, per_role: int, strategies: tuple[str, ...], *, oracle: bool = False) -> None:
    """Replay the same core session and spend one question when the production gate fires."""
    respondent_rng = Random(seed)
    selectors = {}
    for strategy in strategies:
        with offline.followup_strategy(strategy, kb, seed):
            selectors[strategy] = adaptive.select_followup
    scores = Counter()
    repeated = Counter()
    distribution = {name: Counter() for name in strategies}
    elapsed = Counter()
    triggered = 0
    oracle_correct = missed_before = missed_outside = 0
    mode = "standard"

    def answer_winner(run, policy, qid):
        q = kb.questions[qid]
        answer = Answer(question_id=qid, value=policy(q, qid, run.answers))
        return resolve(score([*run.answers, answer], kb), kb).role

    def select(run, policy, selector):
        before = run.final.result
        if before.margin >= kb.config.scoring.epsilon or len(before.ranking) < 2:
            return run.final.winner
        asked = {answer.question_id for answer in run.answers}
        qid = selector(before, kb, asked, mode)
        if qid is None:
            raise RuntimeError("A selector could not spend its one-question budget")
        return answer_winner(run, policy, qid)

    for role in kb.role_list():
        for _ in range(per_role):
            respondent = offline.make_respondent(role, Random(respondent_rng.random()))
            states = []
            for attempt in range(2):
                if attempt:
                    respondent.rng = Random(f"retest:{seed}:{role.id}:{_}")
                policy = offline.proxy_policy(respondent, kb)
                with offline.followup_strategy("none", kb):
                    run = run_session(kb, mode, policy)
                states.append((run, policy, respondent.rng.getstate()))
            run, policy, rng_state = states[0]
            fires = run.final.result.margin < kb.config.scoring.epsilon
            triggered += fires
            if oracle:
                missed = run.final.winner != role.id
                missed_before += missed
                missed_outside += missed and not fires
                if fires:
                    asked = {answer.question_id for answer in run.answers}
                    for q in kb.questions.values():
                        if (
                            q.core
                            or q.id in asked
                            or mode not in q.modes
                            or q.type in ("condition", "open", "rank")
                        ):
                            continue
                        respondent.rng.setstate(rng_state)
                        if answer_winner(run, policy, q.id) == role.id:
                            oracle_correct += 1
                            break
                else:
                    oracle_correct += not missed
            for name, selector in selectors.items():
                start = perf_counter()
                winners = []
                for run, policy, state in states:
                    respondent.rng.setstate(state)
                    winners.append(select(run, policy, selector))
                elapsed[name] += perf_counter() - start
                distribution[name][winners[0]] += 1
                scores[name] += winners[0] == role.id
                repeated[name] += winners[0] == winners[1]
    n = len(kb.roles) * per_role
    print(f"触发 {triggered}/{n}，每种策略题量相同；repeat 为重测一致人数。")
    for name in strategies:
        shares = [distribution[name][rid] / n for rid in kb.roles]
        print(
            f"- {name} {scores[name]}/{n} repeat={repeated[name]} "
            f"range={min(shares):.2%}..{max(shares):.2%} seconds={elapsed[name]:.3f}"
        )
    print(f"- 信息增益相对随机 {(scores['information_gain'] - scores['random']) / n * 100:+.2f} 个百分点。")
    if oracle:
        print(f"- 核心题误判 {missed_before}/{n}，其中 {missed_outside} 份未触发追问。")
        print(
            f"- 已知模拟答案时可达到 {oracle_correct / n:.2%}，"
            f"相对随机最多 {(oracle_correct - scores['random']) / n * 100:+.2f} 个百分点。"
        )


def compare_gates(kb, seed: int, per_role: int) -> None:
    """Allocate the existing one-question budget by score margin and channel disagreement."""
    from careercompass.evaluation.followup_candidate import information_gain

    rng = Random(seed)
    records = []
    with offline.followup_strategy("none", kb):
        for role in kb.role_list():
            for _ in range(per_role):
                respondent = offline.make_respondent(role, Random(rng.random()))
                policy = offline.proxy_policy(respondent, kb)
                run = run_session(kb, "standard", policy)
                result = run.final.result
                if len(result.ranking) < 2:
                    priority = float("inf")
                else:
                    first, second = result.ranking[:2]
                    disagree = (first.trait_fit - second.trait_fit) * (
                        first.interest_fit - second.interest_fit
                    ) < 0
                    priority = result.margin / (2 if disagree else 1)
                records.append((role.id, run, respondent, policy, respondent.rng.getstate(), priority))

    current = {i for i, r in enumerate(records) if r[1].final.result.margin < kb.config.scoring.epsilon}
    reordered = set(sorted(range(len(records)), key=lambda i: (records[i][-1], i))[: len(current)])
    methods = {
        "original_gate_random": (current, "random"),
        "original_gate_adaptive": (current, "adaptive"),
        "original_gate_information_gain": (current, "information_gain"),
        "disagreement_gate_information_gain": (reordered, "information_gain"),
    }

    winner_counts = {}
    for method, (chosen, strategy) in methods.items():
        scores = Counter()
        with offline.followup_strategy(strategy, kb, seed):
            for i, (target, run, respondent, policy, rng_state, _) in enumerate(records):
                winner = run.final.winner
                if i in chosen:
                    asked = {answer.question_id for answer in run.answers}
                    selector = (
                        information_gain if strategy == "information_gain" else adaptive.select_followup
                    )
                    qid = selector(run.final.result, kb, asked, "standard")
                    if qid is None:
                        raise RuntimeError("A selector could not spend its one-question budget")
                    respondent.rng.setstate(rng_state)
                    answer = Answer(question_id=qid, value=policy(kb.questions[qid], qid, run.answers))
                    winner = resolve(score([*run.answers, answer], kb), kb).role
                scores["top1"] += winner == target
                scores["same_track"] += kb.roles[winner].track == kb.roles[target].track
                scores[winner] += 1
        winner_counts[method] = scores
    n = len(records)
    baseline = winner_counts["original_gate_random"]["top1"]
    print(
        f"种子 {seed}，每种策略发出 {len(current)}/{n} 道追问，调整触发对象 {len(reordered - current)} 人。"
    )
    for method, result in winner_counts.items():
        shares = [result[role] / n for role in kb.roles]
        print(
            f"{method}: Top-1 {result['top1'] / n:.2%}, 同赛道 {result['same_track'] / n:.2%}, "
            f"推荐占比 {min(shares):.2%}–{max(shares):.2%}, "
            f"相对随机 {(result['top1'] - baseline) / n * 100:+.2f} pp"
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--per-role", type=int, default=30)
    parser.add_argument("--equal-budget", action="store_true")
    parser.add_argument(
        "--oracle", action="store_true", help="offline upper bound for the one-question simulation"
    )
    parser.add_argument("--compare-gates", action="store_true")
    args = parser.parse_args()
    if args.oracle and not args.equal_budget:
        parser.error("--oracle requires --equal-budget")
    kb = default_kb()
    strategies = ("random", "adaptive", "information_gain", "decision")
    if args.compare_gates:
        for seed in args.seeds:
            compare_gates(kb, seed, args.per_role)
        return
    if args.equal_budget:
        for seed in args.seeds:
            print(f"\n### 种子 {seed}，每方向 {args.per_role} 人\n")
            equal_budget(kb, seed, args.per_role, strategies, oracle=args.oracle)
        return
    gains = {name: [] for name in strategies[1:]}
    print(f"种子 {args.seeds}，每种子每方向 {args.per_role} 人，ε={kb.config.scoring.epsilon}")
    print()
    print("| 种子 | 策略 | Top-1 | 同赛道 | 人均题数 | 人均追问 | 推荐占比范围 | 耗时（秒） |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |", flush=True)
    for seed in args.seeds:
        scores = {}
        for strategy in strategies:
            started = perf_counter()
            result = offline.proxy_study(kb, args.per_role, strategy=strategy, seed=seed)
            elapsed = perf_counter() - started
            counts = Counter(winner for _, winner, _ in result.records)
            shares = [counts[role] / result.n for role in kb.roles]
            scores[strategy] = result.top1
            print(
                f"| {seed} | {strategy} | {result.top1:.2%} | {result.same_track:.2%} |"
                f" {result.avg_questions:.2f} | {result.avg_followups:.2f} |"
                f" {min(shares):.2%}–{max(shares):.2%} | {elapsed:.2f} |",
                flush=True,
            )
        for name in gains:
            gains[name].append(100 * (scores[name] - scores["random"]))
    print()
    gains["information_gain − adaptive"] = [
        a - b for a, b in zip(gains["information_gain"], gains["adaptive"], strict=True)
    ]
    for name, series in gains.items():
        sd = statistics.stdev(series) if len(series) > 1 else 0
        reference = "" if " − " in name else " − random"
        print(f"- {name}{reference}：{statistics.mean(series):+.2f} ± {sd:.2f} 个百分点。")


if __name__ == "__main__":
    main()
