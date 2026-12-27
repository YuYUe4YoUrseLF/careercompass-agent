"""LLM-backed node helpers: chapter narration and open-answer parsing, with budget checks and fallbacks."""

from __future__ import annotations

import os
import re

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import DIMENSION_LABELS, INTEREST_LABELS, Question
from careercompass.llm import budget, tracing
from careercompass.llm.client import LLMClient, LLMError
from careercompass.llm.prompts import configured_prompt, load_prompt
from careercompass.llm.schemas import DimEvidence, NarrationOut, OpenParseOut
from careercompass.llm.usage import Usage
from careercompass.render.report import DEGREE_LABELS
from careercompass.scoring.types import Evidence

from ..state import SessionState

MAX_FLAVOR = 40
MAX_TRANSITION = 60
MIN_OPEN_CHARS = 15  # B9.2 rule 4
MIN_QUOTE_CHARS = 4
MAX_OPEN_CHARS = 2000

# words that would hint at results, scoring or real-world specifics; narration containing them is rejected
_BLOCKLIST = (
    "工程师",
    "算法",
    "产品经理",
    "经理",
    "公务员",
    "选调",
    "央企",
    "国企",
    "银行",
    "读博",
    "博士",
    "博后",
    "科研助理",
    "研究员",
    "研究院",
    "教职",
    "教授",
    "讲师",
    "SRE",
    "运维",
    "前端",
    "后端",
    "开发",
    "Agent",
    "职业",
    "岗位",
    "薪资",
    "工资",
    "年薪",
    "考试",
    "考公",
    "公司",
    "大厂",
    "维度",
    "计分",
    "分数",
    "得分",
    "D1",
    "D2",
    "D3",
    "D4",
    "D5",
    "D6",
)


def _visible_len(s: str) -> int:
    return sum(1 for ch in s if not ch.isspace())


def _norm(s: str) -> str:
    """Lowercase and drop whitespace / punctuation, for leak and restatement checks."""
    return re.sub(r"[\s\W_]+", "", s.lower())


def _leak_terms(kb: KnowledgeBase) -> list[str]:
    terms: set[str] = set(_BLOCKLIST)
    for r in kb.roles.values():
        terms.add(r.name)
        terms.update(p for p in re.split(r"[与（）()、\s]+", r.name) if len(p) >= 2)
    for ip in kb.ips.values():
        terms.update(p.strip() for p in ip.name.split("·") if len(p.strip()) >= 2)
    for name, _neg, _pos in DIMENSION_LABELS.values():
        terms.update({name, name.replace("·", "")})
    return sorted({_norm(t) for t in terms if _norm(t)}, key=len, reverse=True)


def flavor_is_safe(text: str, statement: str, kb: KnowledgeBase) -> bool:
    n = _norm(text)
    if not n or any(t in n for t in _leak_terms(kb)):
        return False
    st = _norm(statement)
    # reject if it shares any 8-character run with the item statement (restating / paraphrasing it)
    return not any(st[i : i + 8] in n for i in range(max(0, len(st) - 7)))


def llm_allowed(state: SessionState, kb: KnowledgeBase, llm: LLMClient | None) -> bool:
    if llm is None or not state.llm_enabled:
        return False
    ok, why = budget.allowed(state.usage.cost_usd, kb.config.budget)
    if not ok:
        state.llm_enabled = False
        state.notices.append(f"已切换为离线模式：{why}。")
        state.trace.append("llm: disabled by budget")
    return ok


def _account(state: SessionState, usage: Usage) -> None:
    state.usage = state.usage.add(usage)
    budget.add_daily(usage.cost_usd)


def meta(state: SessionState, prompt_name: str, version: str = "v1") -> dict:
    return {"session_id": state.session_id, "prompt": f"{prompt_name}.{version}"}


def narrate_chapter(
    state: SessionState, kb: KnowledgeBase, llm: LLMClient, chapter_name: str, questions: list[Question]
) -> None:
    """Fill state.narration / state.transitions for one chapter; silently keep defaults on any problem."""
    c1 = next((str(a.value) for a in state.answers if a.question_id == "c1"), "")
    prompt = load_prompt("narrator")
    system, user = prompt.render(
        chapter_name=chapter_name,
        c1_label=DEGREE_LABELS.get(c1, "未知"),
        questions=[{"id": q.id, "statement": q.statement} for q in questions],
    )
    cfg = kb.config.llm
    try:
        out, usage = llm.complete_json(
            "narrator",
            system,
            user,
            NarrationOut,
            cfg.temperature["narrator"],
            cfg.max_tokens["narrator"],
            meta=meta(state, "narrator", prompt.version),
        )
    except LLMError as e:
        _account(state, e.usage)
        state.trace.append("narrator: failed, using default flavors")
        return
    _account(state, usage)
    ids = {q.id: q for q in questions}
    kept = 0
    for qid, text in out.flavors.items():
        q = ids.get(qid)
        text = (text or "").strip()
        if q is None or _visible_len(text) > MAX_FLAVOR or not flavor_is_safe(text, q.statement, kb):
            continue
        state.narration[qid] = text
        kept += 1
    t = (out.transition or "").strip()
    if t and _visible_len(t) <= MAX_TRANSITION and flavor_is_safe(t, "", kb):
        state.transitions[questions[0].chapter] = t
    state.trace.append(f"narrator: {kept}/{len(questions)} flavors accepted for {chapter_name}")


def sanitize_user_text(text: str) -> str:
    """Neutralise tag-like markup so user text cannot close the <user_answer> wrapper."""
    return text[:MAX_OPEN_CHARS].replace("<", "＜").replace(">", "＞")


def parse_open_answer(state: SessionState, kb: KnowledgeBase, llm: LLMClient, q: Question, text: str) -> None:
    clean = sanitize_user_text(text).strip()
    if _visible_len(clean) < MIN_OPEN_CHARS:
        state.trace.append(f"parser: {q.id} skipped (shorter than {MIN_OPEN_CHARS} characters)")
        return
    dims = "\n".join(
        f"- {d} {n}：负极「{neg}」，正极「{pos}」" for d, (n, neg, pos) in DIMENSION_LABELS.items()
    )
    ints = "\n".join(f"- {k}：{name}" for k, (name, _) in INTEREST_LABELS.items())
    prompt = configured_prompt("open_parser")
    system, user = prompt.render(
        dimension_definitions=dims, interest_domains=ints, question_statement=q.statement, answer_text=clean
    )
    cfg = kb.config.llm
    try:
        out, usage = llm.complete_json(
            "open_parser",
            system,
            user,
            OpenParseOut,
            cfg.temperature["parser"],
            cfg.max_tokens["parser"],
            meta=meta(state, "open_parser", prompt.version),
        )
    except LLMError as e:
        _account(state, e.usage)
        state.trace.append(f"parser: failed, open answer {q.id} ignored")
        note = "这道开放题暂时没能被理解，不计入结果；其他题目不受影响。"
        if note not in state.notices:
            state.notices.append(note)
        return
    _account(state, usage)
    bad_flags = {"injection_attempt", "off_topic", "too_short"} & set(out.flags)
    if bad_flags:
        state.trace.append(f"parser: {q.id} flagged {sorted(bad_flags)}, evidence discarded")
        tracing.record(
            {
                "task": "open_parser",
                **meta(state, "open_parser", prompt.version),
                "event": "flagged",
                "flags": sorted(bad_flags),
            }
        )
        return
    seen: set[tuple[str, str, str]] = set()
    added = dropped = 0

    def ok(quote: str, kind: str, target: str) -> bool:
        nonlocal dropped
        qq = quote.strip()
        key = (_norm(qq), kind, target)
        if _visible_len(qq) < MIN_QUOTE_CHARS or qq not in clean or key in seen:
            dropped += 1
            return False
        seen.add(key)
        return True

    guarded = set(DIMENSION_LABELS) if prompt.version == "v2" else {"D4"} if prompt.version == "v3" else set()
    dimension_evidence = [
        e for e in out.evidence if e.dimension not in guarded and ok(e.quote, "dimension", e.dimension)
    ]
    for dimension in sorted(guarded):
        candidates = [e for e in out.evidence if e.dimension == dimension]
        supported = [
            e
            for e in candidates
            if _visible_len(e.quote.strip()) >= MIN_QUOTE_CHARS and e.quote.strip() in clean
        ]
        if supported and len({e.direction for e in supported}) == 1:
            dimension_evidence.append(max(supported, key=lambda e: e.strength))
            dropped += len(candidates) - 1
        else:
            dropped += len(candidates)
    if (
        prompt.version == "v1"
        and os.getenv("CAREERCOMPASS_D35_REVIEW") == "1"
        and llm_allowed(state, kb, llm)
    ):
        revised = review_d35(state, kb, llm, q, clean)
        targets = {e.dimension for e in revised}
        dimension_evidence = [e for e in dimension_evidence if e.dimension not in targets] + revised
    if os.getenv("CAREERCOMPASS_EXPLICIT_FILL") == "1" and not out.flags:
        from careercompass.llm.explicit import explicit_signals

        existing = {e.dimension for e in dimension_evidence} | {e.dimension for e in out.evidence}
        for dim, (direction, quote) in explicit_signals(clean).items():
            if dim not in existing:
                dimension_evidence.append(
                    DimEvidence(dimension=dim, direction=direction, quote=quote, strength=0.5)
                )
    for e in dimension_evidence:
        state.evidence.append(
            Evidence(
                question_id=q.id,
                quote=e.quote.strip(),
                kind="dimension",
                target=e.dimension,
                direction=e.direction,
                strength=e.strength,
            )
        )
        added += 1
    if (
        prompt.version == "v1"
        and os.getenv("CAREERCOMPASS_D4_SUPPLEMENT") == "1"
        and not any(e.dimension == "D4" and e.strength > 0 for e in dimension_evidence)
        and llm_allowed(state, kb, llm)
    ):
        added += supplement_d4(state, kb, llm, q, clean)
    for e in out.interests:
        if ok(e.quote, "interest", e.domain):
            state.evidence.append(
                Evidence(
                    question_id=q.id,
                    quote=e.quote.strip(),
                    kind="interest",
                    target=e.domain,
                    strength=e.strength,
                )
            )
            added += 1
    state.trace.append(f"parser: {q.id} -> {added} evidence kept, {dropped} dropped")


def supplement_d4(state: SessionState, kb: KnowledgeBase, llm: LLMClient, q: Question, clean: str) -> int:
    prompt = configured_prompt("open_d4")
    system, user = prompt.render(question_statement=q.statement, answer_text=clean)
    try:
        out, usage = llm.complete_json(
            "open_d4",
            system,
            user,
            OpenParseOut,
            0.0,
            min(kb.config.llm.max_tokens["parser"], 240),
            meta=meta(state, "open_d4", prompt.version),
        )
    except LLMError as error:
        _account(state, error.usage)
        state.trace.append(f"parser: {q.id} D4 supplement failed")
        return 0
    _account(state, usage)
    if out.flags:
        return 0
    candidates = [
        e
        for e in out.evidence
        if e.dimension == "D4"
        and e.strength > 0
        and _visible_len(e.quote.strip()) >= MIN_QUOTE_CHARS
        and e.quote.strip() in clean
    ]
    if not candidates or len({e.direction for e in candidates}) != 1:
        return 0
    chosen = max(candidates, key=lambda e: e.strength)
    state.evidence.append(
        Evidence(
            question_id=q.id,
            quote=chosen.quote.strip(),
            kind="dimension",
            target="D4",
            direction=chosen.direction,
            strength=chosen.strength,
        )
    )
    return 1


def review_d35(
    state: SessionState, kb: KnowledgeBase, llm: LLMClient, q: Question, clean: str
) -> list[DimEvidence]:
    prompt = configured_prompt("open_d35")
    system, user = prompt.render(question_statement=q.statement, answer_text=clean)
    try:
        out, usage = llm.complete_json(
            "open_d35",
            system,
            user,
            OpenParseOut,
            0.0,
            min(kb.config.llm.max_tokens["parser"], 360),
            meta=meta(state, "open_d35", prompt.version),
        )
    except LLMError as error:
        _account(state, error.usage)
        state.trace.append(f"parser: {q.id} D3/D5 review failed")
        return []
    _account(state, usage)
    if out.flags:
        return []
    accepted = []
    for dim in ("D3", "D5"):
        valid = [
            e
            for e in out.evidence
            if e.dimension == dim
            and e.strength > 0
            and _visible_len(e.quote.strip()) >= MIN_QUOTE_CHARS
            and e.quote.strip() in clean
        ]
        if valid and len({e.direction for e in valid}) == 1:
            accepted.append(max(valid, key=lambda e: e.strength))
    return accepted
