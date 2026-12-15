"""The deterministic scoring engine: ``score(answers, kb, evidence) -> ScoreResult``.

Pure function: no LLM calls, no clock, no randomness (AGENTS.md B7).
"""

from __future__ import annotations

from collections import defaultdict

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import CONDITIONS

from .consistency import single_response_style
from .feasibility import feasibility, is_gated
from .fit import interest_fit, trait_fit
from .interests import interest_scores
from .traits import gene_code, trait_scores
from .types import Answer, Evidence, RoleScore, ScoreResult


def conditions_from_answers(answers: list[Answer], kb: KnowledgeBase) -> dict[str, str]:
    cond: dict[str, str] = {}
    for a in answers:
        q = kb.questions.get(a.question_id)
        if q is not None and q.type == "condition" and q.condition_id in CONDITIONS:
            cond[q.condition_id] = str(a.value)
    return cond


def evidence_deltas(evidence: list[Evidence], cap: float) -> tuple[dict[str, float], dict[str, float]]:
    """Convert open-answer evidence into capped dimension / interest deltas (B9.2)."""
    dims: dict[str, float] = defaultdict(float)
    ints: dict[str, float] = defaultdict(float)
    for e in evidence:
        s = max(0.0, min(1.0, e.strength))
        if e.kind == "dimension":
            dims[e.target] += 0.05 * (1 if e.direction >= 0 else -1) * s
        elif e.kind == "interest":
            ints[e.target] += 0.05 * s
    clip = lambda v: max(-cap, min(cap, v))  # noqa: E731
    return {k: clip(v) for k, v in dims.items()}, {k: clip(v) for k, v in ints.items()}


def primary_interest(role_interest: dict[str, float]) -> str:
    """First interest with the highest weight, in YAML (= spec table) order."""
    return max(role_interest, key=lambda k: role_interest[k])


def score(answers: list[Answer], kb: KnowledgeBase, evidence: list[Evidence] | None = None) -> ScoreResult:
    """Score a set of answers. ``kb`` bundles the roles and the config (spec: ``score(answers, roles, config)``).

    Inputs are expected to be validated by the caller (the agent graph validates every answer);
    out-of-range likert values are clipped and unknown options ignored rather than raising.
    """
    cfg = kb.config.scoring
    d_delta, i_delta = evidence_deltas(evidence or [], cfg.open_delta_cap)
    cond = conditions_from_answers(answers, kb)
    u = trait_scores(answers, kb, d_delta)
    i = interest_scores(answers, kb, i_delta)
    gated: list[str] = []
    scored: list[RoleScore] = []
    for role in kb.role_list():
        if is_gated(role, cond):
            gated.append(role.id)
            continue
        t = trait_fit(u, role, cfg.beta)
        fi = interest_fit(i, role)
        f, b, advice = feasibility(role, cond, cfg)
        s = (cfg.alpha * t + (1 - cfg.alpha) * fi) * f + b
        scored.append(
            RoleScore(
                role=role.id, trait_fit=t, interest_fit=fi, feasibility=f, bonus=b, total=s, advice=advice
            )
        )
    # total order: S desc, then the tiebreak keys (T desc, primary interest desc, priority asc)
    prio = {r.id: r.tiebreak_priority for r in kb.role_list()}
    scored.sort(
        key=lambda rs: (
            -round(rs.total, 12),
            -round(rs.trait_fit, 12),
            -round(i[primary_interest(kb.roles[rs.role].interest_weight)], 12),
            prio[rs.role],
        )
    )
    margin = scored[0].total - scored[1].total if len(scored) > 1 else 1.0
    return ScoreResult(
        conditions=cond,
        trait_scores=u,
        interest_scores=i,
        gated=gated,
        ranking=scored,
        margin=margin,
        gene_code=gene_code(u),
        single_response_style=single_response_style(answers, kb),
    )


def fit_percent(total: float) -> int:
    return max(60, min(98, round(100 * total)))


def confidence_label(margin: float) -> str:
    if margin >= 0.08:
        return "高"
    if margin >= 0.03:
        return "中"
    return "中（经追问确定）"
