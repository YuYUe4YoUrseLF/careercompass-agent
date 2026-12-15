"""Trait fit T_r and interest fit I_r (AGENTS.md B7.3)."""

from __future__ import annotations

import math
from collections.abc import Mapping

from careercompass.kb.schema import DIMENSIONS, Role


def weighted_cosine(u: Mapping[str, float], role: Role) -> float:
    w, t = role.trait_weight, role.trait_target
    num = sum(w[d] * u[d] * t[d] for d in DIMENSIONS)
    nu = math.sqrt(sum(w[d] * u[d] ** 2 for d in DIMENSIONS))
    nt = math.sqrt(sum(w[d] * t[d] ** 2 for d in DIMENSIONS))
    if nu == 0 or nt == 0:
        return 0.0
    return max(-1.0, min(1.0, num / (nu * nt)))


def distance_fit(u: Mapping[str, float], role: Role) -> float:
    w, t = role.trait_weight, role.trait_target
    sq = sum(w[d] * (u[d] - t[d]) ** 2 for d in DIMENSIONS)
    return 1 - math.sqrt(sq / (4 * sum(w.values())))


def trait_fit(u: Mapping[str, float], role: Role, beta: float) -> float:
    return beta * (1 + weighted_cosine(u, role)) / 2 + (1 - beta) * distance_fit(u, role)


def interest_fit(i: Mapping[str, float], role: Role) -> float:
    g = role.interest_weight
    ng = math.sqrt(sum(v * v for v in g.values()))
    ni = math.sqrt(sum(v * v for v in i.values()))
    if ng == 0 or ni == 0:
        return 0.0
    return max(0.0, min(1.0, sum(g[k] * i.get(k, 0.0) for k in g) / (ng * ni)))
