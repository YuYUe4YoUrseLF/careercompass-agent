"""LLM-backed node helpers: chapter narration and open-answer parsing, with budget checks and fallbacks."""

from __future__ import annotations

from careerquest.kb.loader import KnowledgeBase
from careerquest.kb.schema import DIMENSION_LABELS, INTEREST_LABELS, Question
from careerquest.llm import budget
from careerquest.llm.client import LLMClient, LLMError
from careerquest.llm.prompts import load_prompt
from careerquest.llm.schemas import NarrationOut, OpenParseOut
from careerquest.render.report import DEGREE_LABELS
from careerquest.scoring.types import Evidence

from ..state import SessionState

MAX_FLAVOR = 40
MAX_TRANSITION = 60


def _visible_len(s: str) -> int:
    return sum(1 for ch in s if not ch.isspace())


def llm_allowed(state: SessionState, kb: KnowledgeBase, llm: LLMClient | None) -> bool:
    if llm is None or not state.llm_enabled:
        return False
    ok, why = budget.allowed(state.usage.cost_usd, kb.config.budget)
    if not ok:
        state.llm_enabled = False
        state.notices.append(f"已切换为离线模式：{why}")
        state.trace.append(f"llm: disabled ({why})")
    return ok


def _account(state: SessionState, usage) -> None:
    state.usage = state.usage.add(usage)
    budget.add_daily(usage.cost_usd)


def narrate_chapter(
    state: SessionState, kb: KnowledgeBase, llm: LLMClient, chapter_name: str, questions: list[Question]
) -> None:
    """Fill state.narration / state.transitions for one chapter; silently keep defaults on any problem."""
    role_names = [r.name for r in kb.roles.values()] + [r.name.split("（")[0] for r in kb.roles.values()]
    c1 = next((str(a.value) for a in state.answers if a.question_id == "c1"), "")
    system, user = load_prompt("narrator").render(
        chapter_name=chapter_name,
        c1_label=DEGREE_LABELS.get(c1, "未知"),
        questions=[{"id": q.id, "statement": q.statement} for q in questions],
    )
    cfg = kb.config.llm
    try:
        out, usage = llm.complete_json(
            "narrator", system, user, NarrationOut, cfg.temperature["narrator"], cfg.max_tokens["narrator"]
        )
    except LLMError as e:
        state.trace.append(f"narrator: failed, using default flavors ({str(e)[:80]})")
        return
    _account(state, usage)
    ids = {q.id: q for q in questions}
    kept = 0
    for qid, text in out.flavors.items():
        q = ids.get(qid)
        text = (text or "").strip()
        if q is None or not text or _visible_len(text) > MAX_FLAVOR:
            continue
        if q.statement in text or any(n and n in text for n in role_names):
            continue  # must not restate the item or leak role names
        state.narration[qid] = text
        kept += 1
    t = (out.transition or "").strip()
    if t and _visible_len(t) <= MAX_TRANSITION and not any(n and n in t for n in role_names):
        state.transitions[questions[0].chapter] = t
    state.trace.append(f"narrator: {kept}/{len(questions)} flavors accepted for {chapter_name}")


def parse_open_answer(state: SessionState, kb: KnowledgeBase, llm: LLMClient, q: Question, text: str) -> None:
    dims = "\n".join(
        f"- {d} {n}：负极「{neg}」，正极「{pos}」" for d, (n, neg, pos) in DIMENSION_LABELS.items()
    )
    ints = "\n".join(f"- {k}：{name}" for k, (name, _) in INTEREST_LABELS.items())
    system, user = load_prompt("open_parser").render(
        dimension_definitions=dims, interest_domains=ints, question_statement=q.statement, answer_text=text
    )
    cfg = kb.config.llm
    try:
        out, usage = llm.complete_json(
            "open_parser", system, user, OpenParseOut, cfg.temperature["parser"], cfg.max_tokens["parser"]
        )
    except LLMError as e:
        state.trace.append(f"parser: failed, open answer ignored ({str(e)[:80]})")
        return
    _account(state, usage)
    norm = text.strip()
    added = dropped = 0
    if "injection_attempt" in out.flags:
        state.trace.append(f"parser: injection attempt flagged in {q.id}")
    for e in out.evidence:
        if e.quote.strip() and e.quote.strip() in norm:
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
        else:
            dropped += 1
    for e in out.interests:
        if e.quote.strip() and e.quote.strip() in norm:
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
        else:
            dropped += 1
    state.trace.append(
        f"parser: {q.id} -> {added} evidence kept, {dropped} dropped (quote not in answer)"
        + (f", flags={out.flags}" if out.flags else "")
    )
