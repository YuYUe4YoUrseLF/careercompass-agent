"""Dimension scores u_d (AGENTS.md B7.1) and the gene code."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import DIMENSIONS, POLE_LETTERS

from .types import Answer, parse_clarify_id


def _clip(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def effective_likert(answers: Iterable[Answer]) -> dict[str, int]:
    """Likert answers after applying clarification overrides (the non-chosen item becomes 0)."""
    vals: dict[str, int] = {}
    overrides: dict[str, int] = {}
    for a in answers:
        pair = parse_clarify_id(a.question_id)
        if pair:
            chosen = str(a.value)
            for q in pair:
                if q != chosen:
                    overrides[q] = 0
        elif isinstance(a.value, int) and not isinstance(a.value, bool):
            vals[a.question_id] = a.value
    vals.update({k: v for k, v in overrides.items() if k in vals})
    return vals


def trait_scores(
    answers: list[Answer],
    kb: KnowledgeBase,
    open_deltas: Mapping[str, float] | None = None,
) -> dict[str, float]:
    num = dict.fromkeys(DIMENSIONS, 0.0)
    den = dict.fromkeys(DIMENSIONS, 0.0)
    likert = effective_likert(answers)
    for qid, a in likert.items():
        q = kb.questions.get(qid)
        if q is None or q.type != "likert7":
            continue
        a = int(_clip(a, -3, 3))
        s = -1 if q.reverse else 1
        for d, w in q.loadings.items():
            num[d] += s * a * w
            den[d] += abs(w)
    for ans in answers:
        q = kb.questions.get(ans.question_id)
        if q is None:
            continue
        if q.type == "scenario":
            opt = next((o for o in q.options if o.value == ans.value), None)
            if opt:
                for d, w in opt.loadings.items():
                    num[d] += 3 * w
                    den[d] += abs(w)
        elif q.type == "condition" and q.loadings:
            opt = next((o for o in q.options if o.value == ans.value), None)
            if opt and opt.score is not None:
                for d, w in q.loadings.items():
                    num[d] += opt.score * w
                    den[d] += abs(w)
    deltas = open_deltas or {}
    out: dict[str, float] = {}
    for d in DIMENSIONS:
        base = num[d] / (3 * den[d]) if den[d] > 0 else 0.0
        base = _clip(base, -1.0, 1.0)
        out[d] = _clip(base + deltas.get(d, 0.0), -1.0, 1.0)
    return out


def gene_code(u: Mapping[str, float]) -> str:
    return "".join(POLE_LETTERS[d][1] if u.get(d, 0.0) >= 0 else POLE_LETTERS[d][0] for d in DIMENSIONS)
