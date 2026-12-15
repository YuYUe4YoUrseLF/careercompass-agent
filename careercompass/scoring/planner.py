"""The Router / Planner decision (AGENTS.md B8): what happens after each answer.

Pure and deterministic, so the CLI, API, MCP server, calibration and evals all share it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from careercompass.kb.loader import KnowledgeBase

from .consistency import find_contradictions
from .engine import score
from .tiebreak import resolve
from .types import Answer, Evidence, ScoreResult, clarify_id, parse_clarify_id

ActionKind = Literal["core", "clarify", "followup", "resolve"]


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    question_id: str | None  # for clarify: "clarify:<a>|<b>"
    reason: str
    result: ScoreResult
    winner: str | None = None


def core_sequence(kb: KnowledgeBase, mode: str) -> list[str]:
    return [q.id for q in kb.questions.values() if q.core and mode in q.modes]


def decide(
    answers: list[Answer],
    kb: KnowledgeBase,
    mode: str,
    evidence: list[Evidence] | None = None,
) -> Action:
    cfg = kb.config.scoring
    res = score(answers, kb, evidence)
    answered = {a.question_id for a in answers}
    clar_used = sum(1 for a in answers if parse_clarify_id(a.question_id))
    follow_used = sum(1 for a in answers if (q := kb.questions.get(a.question_id)) is not None and not q.core)

    # 1) contradictions
    if clar_used < cfg.max_clarifications:
        contr = find_contradictions(answers, kb)
        if contr:
            qa, qb = contr[0]
            return Action("clarify", clarify_id(qa, qb), f"clarify: contradiction between {qa} and {qb}", res)
    # 2) remaining core questions
    for qid in core_sequence(kb, mode):
        if qid not in answered:
            return Action("core", qid, f"core: next question {qid}", res)
    # 3) follow-up when the top two are too close
    top, second = res.ranking[0], res.ranking[1] if len(res.ranking) > 1 else None
    limit = cfg.max_followups.get(mode, 0)
    if second is not None and res.margin < cfg.epsilon and follow_used < limit:
        qid = _followup(res, kb, answered, mode)
        if qid:
            return Action(
                "followup",
                qid,
                f"followup: Δ={res.margin:.3f} between {top.role} and {second.role} -> {qid}",
                res,
            )
    # 4) resolve
    win = resolve(res, kb)
    why = "resolve: margin >= epsilon" if res.margin >= cfg.epsilon else "resolve: tiebreak rule"
    return Action("resolve", None, f"{why} -> {win.role}", res, winner=win.role)


def _followup(res: ScoreResult, kb: KnowledgeBase, answered: set[str], mode: str) -> str | None:
    from .adaptive import select_followup

    return select_followup(res, kb, answered, mode)
