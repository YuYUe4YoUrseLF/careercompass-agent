"""Session facade shared by the CLI, HTTP API, MCP server, evals and the Agent Skill."""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterator
from pathlib import Path

from careercompass.kb.schema import DIMENSION_LABELS, INTEREST_LABELS, TRACKS
from careercompass.llm.client import LLMError
from careercompass.llm.prompts import configured_prompt, load_prompt
from careercompass.llm.schemas import ReportSelection
from careercompass.llm.usage import Usage
from careercompass.render.report import (
    DEGREE_LABELS,
    DISCLAIMER,
    condition_labels,
    degree_quest,
    offline_report,
    top_evidence,
    weak_dimensions,
)
from careercompass.scoring.planner import core_sequence
from careercompass.scoring.types import Answer, AnswerValue, parse_clarify_id

from .build import CHAPTER_NAMES, AnswerError, Runtime, build_graph
from .nodes.llm_tasks import MIN_OPEN_CHARS, _account, llm_allowed, meta, sanitize_user_text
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
    "collect_report",
    "public_trace",
    "art_url",
    "REPORT_RESET",
]

ROOT = Path(__file__).resolve().parents[2]
REPORT_RESET = "\x00CAREERCOMPASS_REPORT_RESET\x00"  # stream control: discard everything received so far
REQUIRED_HEADINGS = (
    "## 你的方向",
    "## 为什么适合你",
    "## 需要的核心能力",
    "## 可能的挑战",
    "## 30 天行动计划",
    "## 门槛提示",
)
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
    llm_on = rt.llm is not None and (not rt.deep_only or mode == "deep")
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
def art_url(ip_id: str) -> str | None:
    """Public URL path of the IP portrait if one has been produced (assets/ip/full/<id>.png)."""
    return (
        f"/assets/ip/full/{ip_id}.png"
        if (ROOT / "assets" / "ip" / "full" / f"{ip_id}.png").exists()
        else None
    )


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
    """One event object ``{type, payload, progress}`` (B12.4); type is question / transition / clarify / result."""
    if state.done:
        return {
            "type": "result",
            "payload": result_payload(state, rt),
            "progress": _progress(state, rt),
            "notices": state.notices,
        }
    p = state.pending
    assert p is not None
    qp = question_payload(state, rt)
    if p.kind == "clarify":
        return {
            "type": "clarify",
            "payload": {**qp, "intro": p.transition or ""},
            "progress": _progress(state, rt),
            "notices": state.notices,
        }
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
    return {"type": "question", "payload": qp, "progress": _progress(state, rt), "notices": state.notices}


def public_trace(trace: list[str], winner: str, rt: Runtime) -> list[str]:
    """Trace for users: other roles become neutral aliases so only the winner is revealed (B7.9)."""
    alias: dict[str, str] = {winner: "你的职业"}
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    ids = sorted(rt.kb.roles, key=len, reverse=True)
    pattern = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(i) for i in ids) + r")(?![A-Za-z0-9_])")

    def sub(m: re.Match) -> str:
        rid = m.group(1)
        if rid not in alias:
            alias[rid] = f"候选{letters[len(alias) - 1]}"
        return alias[rid]

    return [pattern.sub(sub, line) for line in trace]


_MODE_NAMES = {"quick": "快速", "standard": "标准", "deep": "深度"}


NOT_FOUND = "找不到这次测评：它可能已被删除，或会话 ID 有误。"
FINISHED = "这次测评已经完成，请查看结果。"
NOT_FINISHED = "这次测评还没有完成，请先答完所有题目。"


def answer_error_message(e: Exception) -> str:
    """Chinese, user-facing text for a rejected answer (the English detail is for logs)."""
    msg = str(e)
    if msg.startswith("expected an answer to"):
        return "这道题已经不是当前题目（可能在别处答过了），请回答当前题目。"
    if "already finished" in msg:
        return FINISHED
    if "invalid JSON" in msg or "JSON object" in msg or "expected {" in msg:
        return '输入格式不对：每行应是一个 JSON 对象，例如 {"question_id": "c1", "value": "master"}。'
    return "这个回答的格式不对，请按题目类型重新作答。"


def humanize_trace(lines: list[str], rt: Runtime, winner: str | None = None) -> list[str]:
    """Turn the (aliased) internal trace into short Chinese sentences for the result page.

    Runs of "next core question" collapse into one line; unknown lines are kept as they are.
    """
    names = {r.id: r.name for r in rt.kb.roles.values()}
    names["你的职业"] = rt.kb.roles[winner].name if winner else "你的职业"

    def role(x: str) -> str:
        return names.get(x, x)

    out: list[str] = []
    core_run = 0

    def flush() -> None:
        nonlocal core_run
        if core_run:
            out.append(f"出题：依次出了 {core_run} 道核心题")
            core_run = 0

    for line in lines:
        if line.startswith("core: next question"):
            core_run += 1
            continue
        flush()
        if m := re.match(r"intake: mode=(\w+) \(requested (\w+)\), llm=(\w+)", line):
            text = f"开场：{_MODE_NAMES.get(m[1], m[1])}模式，大模型{'已开启' if m[3] == 'on' else '未开启（离线运行）'}"
            if m[1] != m[2]:
                text += f"；你选择的{_MODE_NAMES.get(m[2], m[2])}模式需要大模型，已自动调整"
            out.append(text)
        elif m := re.match(r"followup: Δ=([0-9.]+) between (\S+) and (\S+) ->", line):
            out.append(
                f"追问：{role(m[2])}与{role(m[3])}的匹配分只差 {float(m[1]):.3f}，"
                f"低于判定阈值 {rt.kb.config.scoring.epsilon:.2f}，追加一道最能区分它们的题"
            )
        elif line.startswith("clarify:"):
            out.append("澄清：两道意思相反的题你给出了同样强烈的回答，请你在两句话中选出更像你的一句")
        elif m := re.match(r"resolve: (.+) -> (\S+)", line):
            how = "领先优势足够" if "margin" in m[1] else "追问用尽后仍很接近，按固定的平局规则"
            out.append(f"结算：{how}，锁定{role(m[2])}")
        elif line.startswith("back:"):
            out.append("返回：撤销了上一次作答")
        elif line.startswith("parser: offline"):
            out.append("开放题：离线模式下不计分")
        elif "shorter than" in line:
            out.append(f"开放题：回答少于 {MIN_OPEN_CHARS} 字，不计分")
        elif line.startswith("parser: failed"):
            out.append("开放题：大模型解析失败，这题不计分")
        elif "evidence discarded" in line:
            out.append("开放题：回答被判定为无关或可疑内容，未采用")
        elif m := re.search(r"-> (\d+) evidence kept, (\d+) dropped", line):
            out.append(f"开放题：采用 {m[1]} 条证据，舍弃 {m[2]} 条无法在原文中找到依据的证据")
        elif m := re.match(r"narrator: (\d+)/(\d+) flavors accepted for (.+)", line):
            out.append(f"旁白：为「{m[3]}」生成 {m[2]} 句，采用 {m[1]} 句")
        elif line.startswith("narrator: failed"):
            out.append("旁白：生成失败，改用题库自带文本")
        elif line.startswith("llm: disabled"):
            out.append("预算：大模型费用已达上限，切换为离线模式")
        elif line.startswith("report: generated"):
            out.append("报告：由大模型撰写")
        elif line.startswith("report:"):
            out.append("报告：大模型输出未通过校验或调用失败，改用离线模板")
        else:
            out.append(line)
    flush()
    return out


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
            "glyph": ip.glyph,
            "catchphrase": ip.catchphrase,
            "abilities": ip.abilities,
            "main_color": ip.main_color,
            "accent_color": ip.accent_color,
            "art": art_url(ip.id),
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
        "trace": humanize_trace(public_trace(state.trace, role.id, rt), rt, role.id),
        "mode": state.mode,
        "usage": state.usage.model_dump(),
        "disclaimer": DISCLAIMER,
    }


def _ranking_detail(state: SessionState, rt: Runtime) -> list[dict]:
    from careercompass.scoring.engine import score

    res = score(state.answers, rt.kb, state.evidence)
    return [r.model_dump() for r in res.ranking]


# ----------------------------------------------------------------------------- report
def report_is_valid(text: str, rt: Runtime, role_id: str) -> tuple[bool, str]:
    body = text.strip()
    if sum(1 for ch in body if not ch.isspace()) < 200:
        return False, "too short"
    missing = [h for h in REQUIRED_HEADINGS if h not in body]
    if len(missing) > 1:
        return False, f"missing sections {missing}"
    if any(r.name in body for r in rt.kb.roles.values() if r.id != role_id):
        return False, "mentions other roles"
    return True, ""


def report_facts(state: SessionState, rt: Runtime) -> dict:
    """Information available to both report generation and faithfulness review."""
    assert state.result_role
    kb = rt.kb
    role = kb.roles[state.result_role]
    ip = kb.ips[role.ip]
    cond = condition_labels(state.answers, kb)
    c1 = next((str(a.value) for a in state.answers if a.question_id == "c1"), "")
    quotes = list(dict.fromkeys(sanitize_user_text(e.quote)[:120] for e in state.evidence))[:3]
    evidence = top_evidence(state.answers, kb, role) + [
        f"开放回答原文：<user_answer>{q}</user_answer>" for q in quotes
    ]
    return dict(
        ip_name=ip.name,
        ip_persona=ip.persona,
        role_name=role.name,
        updated_at=role.knowledge.updated_at,
        role_card=role.knowledge.model_dump(exclude={"sources"}),
        skills="；".join(dict.fromkeys([*ip.abilities, *role.knowledge.core_skills])),
        conditions_summary=f"{DEGREE_LABELS.get(c1, '未知')}；"
        + "；".join(f"{k}={v}" for k, v in cond.items()),
        trait_scores={d: round(v, 2) for d, v in state.trait_scores.items()},
        gene_code=state.gene_code,
        weak_dims="；".join(weak_dimensions(state.trait_scores, role)),
        top_evidence=evidence,
        structured_evidence=top_evidence(state.answers, kb, role),
        thresholds=role.knowledge.thresholds,
    )


def render_candidate_report(body: str, facts: dict) -> str | None:
    """Fill sections that describe the user directly from the assessment."""
    match = re.fullmatch(
        r"\s*## 需要的核心能力\s*\n(.+?)\n## 30 天行动计划\s*\n(.+?)\s*",
        body,
        flags=re.S,
    )
    if not match or any("##" in section or not section.strip() for section in match.groups()):
        return None
    skills, plan = (section.strip() for section in match.groups())
    evidence = "\n".join(f"- {line}。" for line in facts["structured_evidence"])
    threshold = "\n".join(f"- {line}" for line in facts["thresholds"]) or "暂无特别门槛提示。"
    return (
        "\n\n".join(
            (
                f"## 你的方向\n{facts['role_name']}。风格代码：{facts['gene_code'] or '暂无'}。",
                f"## 为什么适合你\n{evidence or '目前的答题记录没有足够明确的单题证据。'}",
                f"## 需要的核心能力\n{skills}",
                f"## 可能的挑战\n{facts['weak_dims']}。",
                f"## 30 天行动计划\n{plan}",
                f"## 门槛提示\n{threshold}\n信息更新于 {facts['updated_at']}，以官方公告和招聘要求为准。",
                DISCLAIMER,
            )
        )
        + "\n"
    )


def render_selected_report(selection: ReportSelection, facts: dict) -> str | None:
    skills = facts["skill_options"]
    actions = facts["action_options"]

    def select(ids: list[int], options: list[str]) -> list[str]:
        if any(i < 1 or i > len(options) for i in ids) or len(set(ids)) != len(ids):
            return []
        return [options[i - 1] for i in ids]

    chosen_skills = select(selection.skill_ids, skills)
    chosen_actions = select(selection.action_ids, actions)
    if not chosen_skills or not chosen_actions:
        return None
    chosen_actions = list(dict.fromkeys([facts["stage_action"], *chosen_actions]))
    blocks = []
    for i, action in enumerate(chosen_actions):
        blocks.append(
            f"- 第 {i * 30 // len(chosen_actions) + 1}–{(i + 1) * 30 // len(chosen_actions)} 天：{action}"
        )
    body = (
        "## 需要的核心能力\n"
        + "\n".join(f"- {skill}" for skill in chosen_skills)
        + "\n## 30 天行动计划\n"
        + "\n".join(blocks)
    )
    return render_candidate_report(body, facts)


def compose_report_text(state: SessionState, rt: Runtime, *, version: str | None = None) -> Iterator[str]:
    """Yield the report in chunks.

    With the LLM allowed, text is streamed as it arrives; if the stream breaks or the finished text fails
    validation, :data:`REPORT_RESET` is yielded and the offline report follows. Consumers must discard
    everything received before a reset (see :func:`collect_report`).
    """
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
    facts = report_facts(state, rt)
    prompt = load_prompt("report", version) if version else configured_prompt("report")
    cfg = kb.config.llm
    if prompt.version == "v4":
        facts["skill_options"] = list(
            dict.fromkeys([*kb.ips[role.ip].abilities, *role.knowledge.core_skills])
        )
        facts["action_options"] = list(dict.fromkeys([*detail["advice"], *role.knowledge.starter_quests]))
        facts["stage_action"] = degree_quest(
            next((str(a.value) for a in state.answers if a.question_id == "c1"), "")
        )
        # The scoring gaps guide exploration, they do not establish ability or job requirements.
        facts["weak_dims"] = "可以先用行动计划里的实践任务了解这个方向的工作方式，再判断是否值得深入"
        system, user = prompt.render(**facts)
        try:
            selection, usage = rt.llm.complete_json(
                "report_selection",
                system,
                user,
                ReportSelection,
                0.0,
                200,
                meta=meta(state, "report", prompt.version),
            )
        except LLMError as error:
            _account(state, error.usage)
            state.trace.append("report: LLM failed, offline template used")
            yield offline
            return
        _account(state, usage)
        report = render_selected_report(selection, facts)
        if not report or not report_is_valid(report, rt, role.id)[0]:
            state.trace.append("report: invalid selection, offline template used")
            yield offline
            return
        yield report
        state.trace.append("report: generated by LLM")
        return
    system, user = prompt.render(**facts)
    chunks: list[str] = []
    try:
        for piece in rt.llm.stream_text(
            "report",
            system,
            user,
            cfg.temperature["report"],
            cfg.max_tokens["report"],
            meta=meta(state, "report", prompt.version),
        ):
            if isinstance(piece, Usage):
                _account(state, piece)
            else:
                chunks.append(piece)
                if prompt.version != "v3":
                    yield piece
    except LLMError as e:
        _account(state, e.usage)
        state.trace.append("report: LLM failed, offline template used")
        if chunks and prompt.version != "v3":
            yield REPORT_RESET
        yield offline
        return
    report = "".join(chunks)
    if prompt.version == "v3":
        report = render_candidate_report(report, facts) or ""
    ok, why = report_is_valid(report, rt, role.id)
    if not ok:
        state.trace.append(f"report: LLM output rejected ({why}), offline template used")
        if prompt.version != "v3":
            yield REPORT_RESET
        yield offline
        return
    if prompt.version == "v3":
        yield report
    elif DISCLAIMER not in report:
        yield f"\n\n{DISCLAIMER}\n"
    state.trace.append("report: generated by LLM")


def collect_report(pieces: Iterator[str]) -> str:
    parts: list[str] = []
    for p in pieces:
        if p == REPORT_RESET:
            parts.clear()
        else:
            parts.append(p)
    return "".join(parts)
