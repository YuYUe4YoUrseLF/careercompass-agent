"""Follow-up question selection (AGENTS.md B7.5)."""

from __future__ import annotations

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import DIMENSIONS, INTERESTS, Question

from .types import ScoreResult


def _pair_power(q: Question, r1: str, r2: str, kb: KnowledgeBase) -> float:
    a, b = kb.roles[r1], kb.roles[r2]
    wbar = {d: (a.trait_weight[d] + b.trait_weight[d]) / 2 for d in DIMENSIONS}
    dt = {d: a.trait_target[d] - b.trait_target[d] for d in DIMENSIONS}
    dg = {k: a.interest_weight.get(k, 0.0) - b.interest_weight.get(k, 0.0) for k in INTERESTS}

    def power(load: dict[str, float], iload: dict[str, float]) -> float:
        p_trait = abs(sum(load.get(d, 0.0) * wbar[d] * dt[d] for d in DIMENSIONS))
        p_int = abs(sum(iload.get(k, 0.0) * dg[k] for k in INTERESTS))
        return p_trait + p_int

    if q.type == "scenario":
        # a scenario discriminates through its most discriminating option
        p = max(power(o.loadings, o.interest_loadings) for o in q.options)
    else:
        p = power(q.loadings, q.interest_loadings)
    if r1 in q.discriminates and r2 in q.discriminates:
        p *= kb.config.scoring.discriminates_boost
    return p


def select_followup(result: ScoreResult, kb: KnowledgeBase, asked: set[str], mode: str) -> str | None:
    """Return the id of the most discriminating unasked pool question, or None."""
    eps = kb.config.scoring.epsilon
    rk = result.ranking
    if len(rk) < 2:
        return None
    pairs = [(rk[0].role, rk[1].role)]
    if len(rk) > 2 and rk[0].total - rk[2].total < eps:
        pairs.append((rk[0].role, rk[2].role))
    best: tuple[float, str] | None = None
    for q in kb.questions.values():
        if q.core or q.id in asked or mode not in q.modes or q.type in ("condition", "open", "rank"):
            continue
        p = max(_pair_power(q, a, b, kb) for a, b in pairs)
        if p <= 0:
            continue
        # higher power first; ties broken by lexicographic id for determinism
        if best is None or p > best[0] + 1e-12 or (abs(p - best[0]) <= 1e-12 and q.id < best[1]):
            best = (p, q.id)
    return best[1] if best else None
