"""Hard gates, feasibility factors and bonuses (AGENTS.md B5.2 / B7.4)."""

from __future__ import annotations

from collections.abc import Mapping

from careercompass.kb.expr import evaluate
from careercompass.kb.schema import Role, ScoringConfig


def is_gated(role: Role, cond: Mapping[str, str]) -> bool:
    return any(evaluate(g.if_, cond) for g in role.gates)


def feasibility(role: Role, cond: Mapping[str, str], cfg: ScoringConfig) -> tuple[float, float, list[str]]:
    """Return (factor F in [floor, 1], bonus B in [0, cap], advices)."""
    f = 1.0
    advice: list[str] = []
    for rule in role.feasibility:
        if evaluate(rule.if_, cond):
            f *= rule.factor
            if rule.advice:
                advice.append(rule.advice)
    b = sum(bn.value for bn in role.bonus if evaluate(bn.if_, cond))
    return max(f, cfg.feasibility_floor), min(b, cfg.bonus_cap), advice
