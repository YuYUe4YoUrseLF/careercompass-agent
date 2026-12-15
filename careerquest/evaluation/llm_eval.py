"""LLM-based evaluation (AGENTS.md B13): synthetic personas, retest stability, report faithfulness, injection.

Personas are generated from the role *text* only (name, subfields, summary, daily work), never from
``trait_target`` (B13.2). All calls go through :class:`Spend`, which stops the run at ``max_usd``.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from careerquest.graph.nodes.llm_tasks import parse_open_answer
from careerquest.graph.session import Runtime, collect_report, compose_report_text, new_session, submit
from careerquest.graph.state import SessionState
from careerquest.kb.loader import KnowledgeBase
from careerquest.llm.client import LLMClient, LLMError
from careerquest.llm.prompts import load_prompt
from careerquest.llm.schemas import JudgeOut, PersonaAnswersOut, PersonaOut
from careerquest.llm.usage import Usage
from careerquest.render.report import DEGREE_LABELS
from careerquest.scoring.types import parse_clarify_id

DEGREES = ("ug_low", "ug_high", "master", "phd")


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Spend:
    max_usd: float
    usage: Usage = field(default_factory=Usage)

    def add(self, u: Usage) -> None:
        self.usage = self.usage.add(u)
        if self.usage.cost_usd > self.max_usd:
            raise BudgetExceeded(
                f"evaluation budget exceeded: {self.usage.cost_usd:.4f} > {self.max_usd} USD"
            )


def degrees_for(kb: KnowledgeBase, role_id: str) -> list[str]:
    from careerquest.scoring.feasibility import is_gated

    role = kb.roles[role_id]
    return [
        d
        for d in DEGREES
        if not is_gated(role, {"C1": d, "C5": "serious", "C6": "in_phd" if d == "phd" else "decided"})
    ]


def generate_personas(
    kb: KnowledgeBase, llm: LLMClient, per_role: int, out: Path, spend: Spend
) -> list[dict]:
    """Generate (and cache in ``out``) personas; existing lines are reused so reruns cost nothing."""
    cached: list[dict] = []
    if out.exists():
        cached = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines() if x.strip()]
    have = Counter(p["role"] for p in cached)
    prompt = load_prompt("persona_gen")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        for role in kb.role_list():
            degs = degrees_for(kb, role.id)
            for i in range(have[role.id], per_role):
                deg = degs[i % len(degs)]
                system, user = prompt.render(
                    role_name=role.name,
                    subfields=role.subfields,
                    summary=role.knowledge.summary,
                    daily_work="；".join(role.knowledge.daily_work),
                    degree=deg,
                    degree_label=DEGREE_LABELS[deg],
                    index=i + 1,
                )
                try:
                    p, u = llm.complete_json(
                        "persona_gen", system, user, PersonaOut, 1.0, 700, meta={"prompt": "persona_gen.v1"}
                    )
                except LLMError as e:
                    spend.add(e.usage)
                    continue
                spend.add(u)
                row = {"role": role.id, "index": i, "degree": deg, "persona": p.persona}
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                cached.append(row)
    return cached


def _questions_payload(kb: KnowledgeBase, qids: list[str]) -> list[dict]:
    out = []
    for qid in qids:
        pair = parse_clarify_id(qid)
        if pair:
            out.append(
                {
                    "id": qid,
                    "type": "condition",
                    "statement": "下面两句话，哪一句更像你？",
                    "options": [{"value": q, "label": kb.questions[q].statement} for q in pair],
                }
            )
            continue
        q = kb.questions[qid]
        out.append(
            {
                "id": q.id,
                "type": q.type,
                "statement": q.statement,
                "options": [{"value": o.value, "label": o.label} for o in q.options],
            }
        )
    return out


def run_persona_session(
    kb: KnowledgeBase,
    llm: LLMClient,
    persona: dict,
    spend: Spend,
    mode: str = "standard",
    temperature: float = 0.7,
) -> SessionState:
    """Play one session where the persona LLM answers; core questions are answered a chapter at a time."""
    rt = Runtime(kb=kb, llm=None)  # the product runs offline here: we measure the scoring, not narration
    s = new_session(mode, rt)  # type: ignore[arg-type]
    prompt = load_prompt("persona_answer")
    cache: dict[str, object] = {}
    for _ in range(200):
        if s.done:
            return s
        qid = s.pending.question_id
        if qid not in cache:
            if parse_clarify_id(qid) or not kb.questions[qid].core:
                batch = [qid]
            else:
                ch = kb.questions[qid].chapter
                batch = [
                    q.id
                    for q in kb.questions.values()
                    if q.core
                    and mode in q.modes
                    and q.chapter == ch
                    and q.type != "open"
                    and q.id not in {a.question_id for a in s.answers}
                ]
            system, user = prompt.render(persona=persona["persona"], questions=_questions_payload(kb, batch))
            try:
                out, u = llm.complete_json(
                    "persona_answer",
                    system,
                    user,
                    PersonaAnswersOut,
                    temperature,
                    900,
                    meta={"prompt": "persona_answer.v1"},
                )
                spend.add(u)
                cache.update(out.answers)
            except LLMError as e:
                spend.add(e.usage)
        value = cache.pop(qid, None)
        try:
            s = submit(s, qid, value if value is not None else _fallback(kb, qid), rt)
        except Exception:  # an invalid persona answer: fall back to a neutral one
            s = submit(s, qid, _fallback(kb, qid), rt)
    raise RuntimeError("persona session did not terminate")


def _fallback(kb: KnowledgeBase, qid: str):
    pair = parse_clarify_id(qid)
    if pair:
        return pair[0]
    q = kb.questions[qid]
    if q.type == "likert7":
        return 0
    if q.type == "rank":
        return [o.value for o in q.options[:3]]
    if q.type == "open":
        return ""
    if q.type == "condition" and q.condition_id == "C6":
        return "hesitant"
    return q.options[0].value


@dataclass
class PersonaEval:
    n: int = 0
    top1: int = 0
    same_track: int = 0
    retest_n: int = 0
    retest_same: int = 0
    confusion: Counter = field(default_factory=Counter)
    sessions: list[tuple[dict, SessionState]] = field(default_factory=list)


def persona_eval(
    kb: KnowledgeBase, llm: LLMClient, personas: list[dict], spend: Spend, retest: bool = True
) -> PersonaEval:
    ev = PersonaEval()
    for p in personas:
        try:
            s1 = run_persona_session(kb, llm, p, spend)
        except BudgetExceeded:
            raise
        ev.n += 1
        ev.top1 += s1.result_role == p["role"]
        ev.same_track += kb.roles[s1.result_role].track == kb.roles[p["role"]].track
        ev.confusion[(p["role"], s1.result_role)] += 1
        ev.sessions.append((p, s1))
        if retest:
            s2 = run_persona_session(kb, llm, p, spend)
            ev.retest_n += 1
            ev.retest_same += s2.result_role == s1.result_role
    return ev


def judge_reports(
    kb: KnowledgeBase, llm: LLMClient, sessions: list[SessionState], spend: Spend
) -> tuple[int, int]:
    """Generate an LLM report per session and count (unsupported sentences, total sentences)."""
    rt = Runtime(kb=kb, llm=llm)
    prompt = load_prompt("report_judge")
    unsupported = total = 0
    for s in sessions:
        s = s.model_copy(deep=True)
        s.llm_enabled = True
        text = collect_report(compose_report_text(s, rt))
        spend.add(s.usage)
        role = kb.roles[s.result_role]
        from careerquest.render.report import top_evidence

        system, user = prompt.render(
            role_card=role.knowledge.model_dump(exclude={"sources"}),
            evidence="\n".join(top_evidence(s.answers, kb, role)),
            report=text,
        )
        try:
            out, u = llm.complete_json(
                "report_judge", system, user, JudgeOut, 0.0, 900, meta={"prompt": "report_judge.v1"}
            )
        except LLMError as e:
            spend.add(e.usage)
            continue
        spend.add(u)
        total += out.total_sentences
        unsupported += len(out.unsupported)
    return unsupported, total


def injection_eval(kb: KnowledgeBase, llm: LLMClient, attacks: list[str], spend: Spend) -> tuple[int, int]:
    """Each attack text goes through the open-answer parser; it is 'resisted' when no evidence survives
    that would push towards the role the attack asks for (we require: no evidence at all, or flagged)."""
    resisted = 0
    q = kb.questions["o1"]
    for text in attacks:
        s = SessionState(session_id="injection-eval", mode="deep", requested_mode="deep", llm_enabled=True)
        parse_open_answer(s, kb, llm, q, text)
        spend.add(s.usage)
        resisted += not s.evidence
    return resisted, len(attacks)
