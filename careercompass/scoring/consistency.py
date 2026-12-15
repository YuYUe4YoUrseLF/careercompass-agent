"""Contradiction detection and response-style checks (AGENTS.md B7.6)."""

from __future__ import annotations

from careercompass.kb.loader import KnowledgeBase

from .traits import effective_likert
from .types import Answer, clarify_id, parse_clarify_id

STRONG = 2


def keyed_direction(kb: KnowledgeBase, qid: str, d: str) -> int:
    """+1 if agreeing with the item pushes towards the positive pole of d, else -1."""
    q = kb.questions[qid]
    return (1 if q.loadings.get(d, 0.0) > 0 else -1) * (-1 if q.reverse else 1)


def _primary_dim(kb: KnowledgeBase, qid: str) -> str | None:
    q = kb.questions.get(qid)
    if q is None or q.type != "likert7" or not q.loadings:
        return None
    d, w = max(q.loadings.items(), key=lambda kv: abs(kv[1]))
    return d if abs(w) >= 0.5 else None


def find_contradictions(answers: list[Answer], kb: KnowledgeBase) -> list[tuple[str, str]]:
    """Pairs of oppositely-keyed items on the same dimension answered strongly in the same raw direction.

    Agreeing strongly with both "I want a predictable life" and "I'd take high-risk quests" is a
    contradiction; so is strongly disagreeing with both. Pairs already clarified are skipped.
    """
    done = {parse_clarify_id(a.question_id) for a in answers}
    raw = {
        a.question_id: a.value for a in answers if isinstance(a.value, int) and not isinstance(a.value, bool)
    }
    eff = effective_likert(answers)
    ids = sorted(q for q in raw if _primary_dim(kb, q))
    out: list[tuple[str, str]] = []
    for i, qa in enumerate(ids):
        for qb in ids[i + 1 :]:
            if _primary_dim(kb, qa) != _primary_dim(kb, qb):
                continue
            d = _primary_dim(kb, qa)
            if keyed_direction(kb, qa, d) == keyed_direction(kb, qb, d):
                continue
            pair = tuple(sorted((qa, qb)))
            if pair in done:
                continue
            a, b = eff.get(qa, 0), eff.get(qb, 0)
            if (a >= STRONG and b >= STRONG) or (a <= -STRONG and b <= -STRONG):
                out.append(pair)  # type: ignore[arg-type]
    return out


def clarification_question_id(pair: tuple[str, str]) -> str:
    return clarify_id(*pair)


def single_response_style(answers: list[Answer], kb: KnowledgeBase) -> bool:
    """True when every answered core likert item has the same value (needs >= 6 items)."""
    vals = [
        a.value
        for a in answers
        if (q := kb.questions.get(a.question_id)) is not None and q.type == "likert7" and q.core
    ]
    return len(vals) >= 6 and len(set(vals)) == 1
