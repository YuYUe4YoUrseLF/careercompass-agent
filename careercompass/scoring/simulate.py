"""Run complete sessions with an answer policy -- used by calibration, evals and tests."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import INTERESTS, Question

from .feasibility import is_gated
from .planner import Action, decide
from .types import Answer, AnswerValue, parse_clarify_id

AnswerPolicy = Callable[[Question | None, str, list[Answer]], AnswerValue]


@dataclass
class SessionRun:
    answers: list[Answer]
    final: Action
    trace: list[str]


def run_session(kb: KnowledgeBase, mode: str, policy: AnswerPolicy, max_steps: int = 200) -> SessionRun:
    answers: list[Answer] = []
    trace: list[str] = []
    for _ in range(max_steps):
        act = decide(answers, kb, mode)
        trace.append(act.reason)
        if act.kind == "resolve":
            return SessionRun(answers, act, trace)
        assert act.question_id is not None
        q = kb.questions.get(act.question_id)
        answers.append(Answer(question_id=act.question_id, value=policy(q, act.question_id, answers)))
    raise RuntimeError("session did not terminate")  # pragma: no cover


def random_policy(rng: random.Random) -> AnswerPolicy:
    """Uniformly random answers, keeping C1/C6 consistent (PhD students answer C6 = in_phd)."""

    def policy(q: Question | None, qid: str, answers: list[Answer]) -> AnswerValue:
        pair = parse_clarify_id(qid)
        if pair:
            return rng.choice(pair)
        assert q is not None
        if q.type == "likert7":
            return rng.randint(-3, 3)
        if q.type == "rank":
            return rng.sample(list(INTERESTS), 3)
        if q.type == "open":
            return ""
        if q.type == "condition" and q.condition_id == "C6":
            c1 = next((str(a.value) for a in answers if a.question_id == "c1"), None)
            if c1 == "phd":
                return "in_phd"
            return rng.choice([o.value for o in q.options if o.value != "in_phd"])
        return rng.choice([o.value for o in q.options])

    return policy


def eligible_roles(kb: KnowledgeBase, cond: dict[str, str]) -> list[str]:
    return [r.id for r in kb.role_list() if not is_gated(r, cond)]
