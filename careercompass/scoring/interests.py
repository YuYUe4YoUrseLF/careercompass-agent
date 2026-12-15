"""Interest scores i_k (AGENTS.md B7.2)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import INTERESTS

from .traits import _clip, effective_likert
from .types import Answer


def interest_scores(
    answers: list[Answer],
    kb: KnowledgeBase,
    open_deltas: Mapping[str, float] | None = None,
) -> dict[str, float]:
    weights = kb.config.scoring.rank_weights
    r = dict.fromkeys(INTERESTS, 0.0)
    q: dict[str, list[float]] = defaultdict(list)
    likert = effective_likert(answers)
    for ans in answers:
        quest = kb.questions.get(ans.question_id)
        if quest is None:
            continue
        if quest.type == "rank" and isinstance(ans.value, list):
            for pos, k in enumerate(ans.value[: len(weights)]):
                if k in r:
                    r[k] = max(r[k], weights[pos])
        elif quest.type == "scenario":
            opt = next((o for o in quest.options if o.value == ans.value), None)
            if opt:
                for k, m in opt.interest_loadings.items():
                    q[k].append(min(1.0, 3 * m))
    for qid, a in likert.items():
        quest = kb.questions.get(qid)
        if quest is None or quest.type != "likert7" or not quest.interest_loadings:
            continue
        for k, m in quest.interest_loadings.items():
            if m > 0:
                q[k].append((_clip(a, -3, 3) + 3) / 6)
    deltas = open_deltas or {}
    out: dict[str, float] = {}
    for k in INTERESTS:
        qbar = sum(q[k]) / len(q[k]) if q[k] else r[k]
        out[k] = _clip(0.6 * r[k] + 0.4 * qbar + deltas.get(k, 0.0), 0.0, 1.0)
    return out
