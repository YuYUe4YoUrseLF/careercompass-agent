"""Session facade shared by the CLI, HTTP API, MCP server, evals and the Agent Skill."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

from careerquest.kb.schema import DIMENSION_LABELS, INTEREST_LABELS, TRACKS
from careerquest.llm.client import LLMError
from careerquest.llm.prompts import load_prompt
from careerquest.llm.usage import Usage
from careerquest.render.report import (
    DEGREE_LABELS,
    DISCLAIMER,
    condition_labels,
    offline_report,
    top_evidence,
    weak_dimensions,
)
from careerquest.scoring.planner import core_sequence
from careerquest.scoring.types import Answer, AnswerValue, parse_clarify_id

from .build import CHAPTER_NAMES, AnswerError, Runtime, build_graph
from .nodes.llm_tasks import _account, llm_allowed
from .state import Mode, SessionState

__all__ = [
    "AnswerError",
    "Runtime",
    "new_session",
    "submit",
    "go_back",
    "event",
    "result_payload",
    "compose_report_text",
]

LIKERT_SCALE = [
    {"value": -3, "label": "完全不像我"},
    {"value": -2, "label": "不像我"},
    {"value": -1, "label": "有点不像我"},
    {"value": 0, "label": "说不清"},
    {"value": 1, "label": "有点像我"},
    {"value": 2, "label": "像我"},
    {"value": 3, "label": "完全就是我"},
]


def _run(
    state: SessionState, rt: Runtime, incoming: Answer | None = None, back: bool = False
) -> SessionState:
    out = build_graph().invoke(
        {"session": state, "incoming": incoming, "back": back, "action": None},
        config={"configurable": {"rt": rt}},
    )
    return out["session"]


def new_session(mode: Mode, rt: Runtime, session_id: str | None = None) -> SessionState:
    llm_on = rt.llm is not None
    actual: Mode = mode
    notices = []
    if mode == "deep" and not llm_on:
        actual = "standard"
        notices.append("深度模式需要配置大模型 API Key，已自动切换为标准模式。")
    s = SessionState(
        session_id=session_id or uuid.uuid4().hex,
        mode=actual,
        requested_mode=mode,
        llm_enabled=llm_on,
        notices=notices,
    )
    s.trace.append(f"intake: mode={actual} (requested {mode}), llm={'on' if llm_on else 'off'}")
    return _run(s, rt)


def submit(state: SessionState, question_id: str, value: AnswerValue, rt: Runtime) -> SessionState:
    if state.done:
        raise AnswerError("this session is already finished")
    try:
        ans = Answer(question_id=question_id, value=value)
    except ValueError as e:
        raise AnswerError(f"invalid answer value: {value!r}") from e
    return _run(state, rt, incoming=ans)


def go_back(state: SessionState, rt: Runtime) -> SessionState:
    if state.done:
        raise AnswerError("this session is already finished")
    if not state.answers:
        return state
    return _run(state, rt, back=True)


# ----------------------------------------------------------------------------- payloads
def _progress(state: SessionState, rt: Runtime) -> dict:
    answered = sum(1 for a in state.answers if not parse_clarify_id(a.question_id))
    total = len(core_sequence(rt.kb, state.mode)) + max(state.followups_used, 1 if not state.done else 0)
    chapter = state.pending.chapter if state.pending else None
    return {
        "answered": answered,
        "total_estimate": max(total, answered),
        "chapter": chapter,
        "chapter_name": CHAPTER_NAMES.get(chapter or "", ""),
    }


def question_payload(state: SessionState, rt: Runtime) -> dict:
    p = state.pending
    assert p is not None
    pair = parse_clarify_id(p.question_id)
    if pair:
        return {
            "id": p.question_id,
            "kind": "clarify",
            "type": "clarify",
            "chapter": "clarify",
            "chapter_name": CHAPTER_NAMES["clarify"],
            "flavor": "",
            "statement": "下面两句话，哪一句更像你？",
            "options": [{"value": q, "label": rt.kb.questions[q].statement} for q in pair],
        }
    q = rt.kb.questions[p.question_id]
    out = {
        "id": q.id,
        "kind": p.kind,
        "type": q.type,
        "chapter": p.chapter,
        "chapter_name": CHAPTER_NAMES[p.chapter],
        "flavor": p.flavor,
        "statement": q.statement,
        "options": [{"value": o.value, "label": o.label} for o in q.options],
    }
    if q.type == "likert7":
        out["scale"] = LIKERT_SCALE
    if q.type == "rank":
        out["select"] = 3
    if q.type == "open":
        out["max_length"] = 2000
    return out


def event(state: SessionState, rt: Runtime) -> dict:
    if state.done:
        return {"type": "result", "payload": result_payload(state, rt), "progress": _progress(state, rt)}
    p = state.pending
    assert p is not None
    qp = question_payload(state, rt)
    if p.transition:
        return {
            "type": "transition",
            "payload": {
                "chapter": p.chapter,
                "chapter_name": CHAPTER_NAMES[p.chapter],
                "text": p.transition,
                "question": qp,
            },
            "progress": _progress(state, rt),
            "notices": state.notices,
        }
    t = "clarify" if p.kind == "clarify" else "question"
    return {"type": t, "payload": qp, "progress": _progress(state, rt), "notices": state.notices}


def result_payload(state: SessionState, rt: Runtime) -> dict:
    assert state.result_role
    kb = rt.kb
    role = kb.roles[state.result_role]
    ip = kb.ips[role.ip]
    top_int = sorted(state.interest_scores, key=lambda k: (-state.interest_scores[k], k))[:3]
    win = next((r for r in _ranking_detail(state, rt) if r["role"] == role.id), {})
    return {
        "session_id": state.session_id,
        "role": {
            "id": role.id,
            "name": role.name,
            "track": role.track,
            "track_name": role.track_name,
            "track_color": TRACKS[role.track]["color"],
            "subfields": role.subfields,
            "portrait": role.portrait,
        },
        "ip": {
            "id": ip.id,
            "name": ip.name,
            "catchphrase": ip.catchphrase,
            "skills": ip.skills,
            "main_color": ip.main_color,
            "accent_color": ip.accent_color,
            "persona": ip.persona,
        },
        "gene_code": state.gene_code,
        "fit_percent": state.fit_percent,
        "confidence": state.confidence,
        "dimensions": [
            {"id": d, "name": n, "neg": neg, "pos": pos, "value": round(state.trait_scores[d], 3)}
            for d, (n, neg, pos) in DIMENSION_LABELS.items()
        ],
        "top_interests": [
            {"id": k, "name": INTEREST_LABELS[k][0], "value": round(state.interest_scores[k], 3)}
            for k in top_int
        ],
        "knowledge": role.knowledge.model_dump(),
        "advice": win.get("advice", []),
        "warnings": (["你的回答较为单一，结果可能不够准确。"] if state.single_response_style else []),
        "notices": state.notices,
        "trace": state.trace,
        "mode": state.mode,
        "usage": state.usage.model_dump(),
        "disclaimer": DISCLAIMER,
    }


def _ranking_detail(state: SessionState, rt: Runtime) -> list[dict]:
    from careerquest.scoring.engine import score

    res = score(state.answers, rt.kb, state.evidence)
    return [r.model_dump() for r in res.ranking]


# ----------------------------------------------------------------------------- report
def compose_report_text(state: SessionState, rt: Runtime) -> Iterator[str]:
    """Yield the report in chunks: streamed from the LLM when allowed, otherwise the offline template."""
    assert state.result_role
    kb = rt.kb
    role = kb.roles[state.result_role]
    detail = next(r for r in _ranking_detail(state, rt) if r["role"] == role.id)
    offline = offline_report(
        kb=kb,
        role=role,
        answers=state.answers,
        u=state.trait_scores,
        gene_code=state.gene_code or "",
        advice=detail["advice"],
    )
    if not llm_allowed(state, kb, rt.llm):
        yield offline
        return
    ip = kb.ips[role.ip]
    cond = condition_labels(state.answers, kb)
    c1 = next((str(a.value) for a in state.answers if a.question_id == "c1"), "")
    evidence = top_evidence(state.answers, kb, role) + [
        f"开放回答原文：「{e.quote}」" for e in state.evidence[:3]
    ]
    card = role.knowledge.model_dump(exclude={"sources"})
    system, user = load_prompt("report").render(
        ip_name=ip.name,
        ip_persona=ip.persona,
        role_name=role.name,
        updated_at=role.knowledge.updated_at,
        role_card=card,
        skills="、".join(ip.skills),
        conditions_summary=f"{DEGREE_LABELS.get(c1, '未知')}；"
        + "；".join(f"{k}={v}" for k, v in cond.items()),
        trait_scores={d: round(v, 2) for d, v in state.trait_scores.items()},
        gene_code=state.gene_code,
        weak_dims="；".join(weak_dimensions(state.trait_scores, role)),
        top_evidence=evidence,
    )
    cfg = kb.config.llm
    chunks: list[str] = []
    try:
        for piece in rt.llm.stream_text(
            "report", system, user, cfg.temperature["report"], cfg.max_tokens["report"]
        ):
            if isinstance(piece, Usage):
                _account(state, piece)
            else:
                chunks.append(piece)
                yield piece
    except LLMError as e:
        state.trace.append(f"report: LLM failed, offline template used ({str(e)[:80]})")
        if not chunks:
            yield offline
        return
    text = "".join(chunks)
    if DISCLAIMER not in text:
        yield f"\n\n{DISCLAIMER}\n"
    state.trace.append("report: generated by LLM")
