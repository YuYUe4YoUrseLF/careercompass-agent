"""Offline evaluation (no LLM): gates, determinism, and a *proxy* accuracy study.

The proxy respondents are simulated from each role's prototype plus noise. Because they are built
from ``trait_target`` they are subject to the self-confirmation loop B13.2 warns about; their numbers
are a regression monitor and a way to compare follow-up strategies, **not** the B13.1 persona metric.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import DIMENSIONS, INTERESTS, Question, Role
from careercompass.scoring import adaptive
from careercompass.scoring.feasibility import is_gated
from careercompass.scoring.simulate import random_policy, run_session
from careercompass.scoring.types import Answer, AnswerValue, parse_clarify_id

CONDITION_VALUES = {
    "C2": ["none", "project", "paper", "top_paper"],
    "C3": ["none", "personal", "intern1", "intern2"],
    "C4": ["weak", "ok", "solid", "contest"],
    "C7": ["tier1", "newtier1", "hometown", "any"],
}


@dataclass
class Respondent:
    role: str
    u: dict[str, float]
    interest: dict[str, float]
    cond: dict[str, str]
    rng: random.Random = field(repr=False)


def make_respondent(role: Role, rng: random.Random, noise: float = 0.35) -> Respondent:
    u = {d: max(-1.0, min(1.0, role.trait_target[d] + rng.gauss(0, noise))) for d in DIMENSIONS}
    top = max(role.interest_weight.values())
    interest = {k: role.interest_weight.get(k, 0.0) / top + rng.uniform(0, 0.45) for k in INTERESTS}
    eligible_c1 = [
        c
        for c in ("ug_low", "ug_high", "master", "phd")
        if not is_gated(role, {"C1": c, "C5": "serious", "C6": "in_phd" if c == "phd" else "decided"})
    ]
    c1 = rng.choice(eligible_c1)
    cond = {"C1": c1, **{k: rng.choice(v) for k, v in CONDITION_VALUES.items()}}
    cond["C5"] = (
        rng.choice(["preparing", "serious"])
        if role.id == "civil_service"
        else rng.choice(["preparing", "serious", "maybe", "never"])
    )
    if c1 == "phd":
        cond["C6"] = "in_phd"
    elif role.id in ("phd", "research_assistant"):
        cond["C6"] = rng.choice(["decided", "hesitant"])
    else:
        cond["C6"] = rng.choice(["decided", "hesitant", "lean_no", "never"])
    cond["C8"] = "intense" if u["D1"] > 0.4 else "regular" if u["D1"] < -0.4 else "some"
    return Respondent(role.id, u, interest, cond, rng)


def proxy_policy(
    r: Respondent, kb: KnowledgeBase
) -> Callable[[Question | None, str, list[Answer]], AnswerValue]:
    def policy(q: Question | None, qid: str, answers: list[Answer]) -> AnswerValue:
        pair = parse_clarify_id(qid)
        if pair:  # pick the statement whose keyed direction matches the latent trait

            def fit(x: str) -> float:
                qq = kb.questions[x]
                s = -1 if qq.reverse else 1
                return sum(s * w * r.u[d] for d, w in qq.loadings.items())

            return max(pair, key=fit)
        assert q is not None
        if q.type == "condition":
            return r.cond[q.condition_id or ""]
        if q.type == "likert7":
            s = -1 if q.reverse else 1
            mean = 3 * s * sum(w * r.u[d] for d, w in q.loadings.items())
            mean += sum(m * (6 * r.interest[k] - 3) for k, m in q.interest_loadings.items())
            return int(max(-3, min(3, round(mean + r.rng.gauss(0, 1.0)))))
        if q.type == "scenario":

            def util(o) -> float:
                base = sum(w * r.u[d] for d, w in o.loadings.items())
                base += sum(m * r.interest[k] for k, m in o.interest_loadings.items())
                return base + r.rng.gauss(0, 0.25)

            return max(q.options, key=util).value
        if q.type == "rank":
            return sorted(INTERESTS, key=lambda k: -(r.interest[k] + r.rng.gauss(0, 0.15)))[:3]
        return ""

    return policy


@contextmanager
def followup_strategy(kind: str, kb: KnowledgeBase, seed: int = 0):
    """'adaptive' (default B7.5), 'random' (random unasked pool item) or 'none' (no follow-ups)."""
    original = adaptive.select_followup
    saved = dict(kb.config.scoring.max_followups)
    rng = random.Random(seed)
    if kind == "random":

        def pick(result, kb_, asked, mode):  # noqa: ANN001
            pool = sorted(
                q.id
                for q in kb_.questions.values()
                if not q.core and q.id not in asked and mode in q.modes and q.type in ("likert7", "scenario")
            )
            return rng.choice(pool) if pool else None

        adaptive.select_followup = pick
    elif kind == "decision":
        from careercompass.evaluation.followup_candidate import decision_selector

        adaptive.select_followup = decision_selector(kb)
    elif kind == "information_gain":
        from careercompass.evaluation.followup_candidate import information_gain

        adaptive.select_followup = information_gain
    elif kind == "none":
        kb.config.scoring.max_followups.update({"quick": 0, "standard": 0, "deep": 0})
    try:
        yield
    finally:
        adaptive.select_followup = original
        kb.config.scoring.max_followups.clear()
        kb.config.scoring.max_followups.update(saved)


@dataclass
class ProxyResult:
    strategy: str
    n: int
    top1: float
    same_track: float
    avg_questions: float
    confusion: dict[tuple[str, str], int]
    followup_rate: float = 0.0  # share of sessions with at least one follow-up question
    avg_followups: float = 0.0
    # per session, in a fixed order (same respondents for every strategy with the same seed):
    # (true role, winner, number of follow-ups)
    records: list[tuple[str, str, int]] = field(default_factory=list)


def proxy_study(
    kb: KnowledgeBase, per_role: int = 30, strategy: str = "adaptive", seed: int = 0, mode: str = "standard"
) -> ProxyResult:
    rng = random.Random(seed)
    conf: Counter[tuple[str, str]] = Counter()
    hits = same = questions = with_followup = followups = 0
    n = 0
    records: list[tuple[str, str, int]] = []
    with followup_strategy(strategy, kb, seed):
        for role in kb.role_list():
            for _ in range(per_role):
                resp = make_respondent(role, random.Random(rng.random()))
                run = run_session(kb, mode, proxy_policy(resp, kb))
                win = run.final.winner or ""
                conf[(role.id, win)] += 1
                hits += win == role.id
                same += kb.roles[win].track == role.track
                questions += sum(1 for a in run.answers if not parse_clarify_id(a.question_id))
                fu = sum(
                    1
                    for a in run.answers
                    if not parse_clarify_id(a.question_id) and not kb.questions[a.question_id].core
                )
                followups += fu
                with_followup += fu > 0
                records.append((role.id, win, fu))
                n += 1
    return ProxyResult(
        strategy, n, hits / n, same / n, questions / n, dict(conf), with_followup / n, followups / n, records
    )


def gate_violations(kb: KnowledgeBase, n: int = 3000, seed: int = 0) -> tuple[int, int]:
    """Random sessions; count winners that are excluded by a hard gate for that session."""
    rng = random.Random(seed)
    bad = 0
    for _ in range(n):
        run = run_session(kb, "standard", random_policy(rng))
        cond = run.final.result.conditions
        if is_gated(kb.roles[run.final.winner or ""], cond):
            bad += 1
    return bad, n


def determinism_failures(kb: KnowledgeBase, n: int = 300, seed: int = 0) -> tuple[int, int]:
    from careercompass.scoring.planner import decide

    rng = random.Random(seed)
    bad = 0
    for _ in range(n):
        run = run_session(kb, "standard", random_policy(rng))
        again = decide(list(run.answers), kb, "standard")
        bad += again.winner != run.final.winner
    return bad, n


@dataclass
class FollowupStudy:
    seeds: list[int]
    gains_vs_random: list[float]  # Top-1 percentage points, one per seed
    gains_vs_none: list[float]
    triggered_rate: float  # share of sessions where adaptive asked at least one follow-up
    triggered_gain_vs_none: float  # Top-1 points on those sessions only (paired respondents)
    triggered_n: int


def followup_study(kb: KnowledgeBase, seeds: list[int], per_role: int = 30) -> FollowupStudy:
    """Adaptive vs random vs no follow-ups over several seeds, with the same respondents per seed."""
    g_rand, g_none = [], []
    trig = trig_ad = trig_none = 0
    n_all = 0
    for seed in seeds:
        ad = proxy_study(kb, per_role, "adaptive", seed)
        rnd = proxy_study(kb, per_role, "random", seed)
        none = proxy_study(kb, per_role, "none", seed)
        g_rand.append(100 * (ad.top1 - rnd.top1))
        g_none.append(100 * (ad.top1 - none.top1))
        for (role, win_a, fu), (role_n, win_n, _) in zip(ad.records, none.records, strict=True):
            assert role == role_n
            n_all += 1
            if fu:
                trig += 1
                trig_ad += win_a == role
                trig_none += win_n == role
    return FollowupStudy(
        seeds,
        g_rand,
        g_none,
        trig / max(n_all, 1),
        100 * (trig_ad - trig_none) / max(trig, 1),
        trig,
    )
