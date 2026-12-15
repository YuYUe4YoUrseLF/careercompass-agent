"""Final resolution with the fixed tiebreak rule (AGENTS.md B7.7)."""

from __future__ import annotations

from careercompass.kb.loader import KnowledgeBase

from .engine import primary_interest
from .types import RoleScore, ScoreResult


def resolve(result: ScoreResult, kb: KnowledgeBase) -> RoleScore:
    """Pick exactly one role.

    If the leader is ahead by at least epsilon, it wins. Otherwise every role within epsilon of the
    leader is a candidate and the winner is chosen by: higher trait fit T -> higher score on the
    role's primary interest -> smaller tiebreak_priority. The rule is total, so the result is unique.
    """
    eps = kb.config.scoring.epsilon
    top = result.ranking[0]
    if result.margin >= eps:
        return top
    cands = [rs for rs in result.ranking if top.total - rs.total < eps]

    def key(rs: RoleScore) -> tuple[float, float, int]:
        role = kb.roles[rs.role]
        primary = primary_interest(role.interest_weight)
        return (-rs.trait_fit, -result.interest_scores.get(primary, 0.0), role.tiebreak_priority)

    return min(cands, key=key)
