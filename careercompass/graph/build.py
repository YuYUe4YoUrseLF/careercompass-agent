"""The LangGraph state graph (AGENTS.md B8).

One invocation = one user step: ingest the answer (or a "back" request) -> route (planner) ->
either present the next question, or finalize the result (and optionally compose the report).
The graph ends whenever it needs the user again, so the CLI, API and MCP server share it.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from careercompass.kb.loader import KnowledgeBase
from careercompass.llm import tracing
from careercompass.llm.client import LLMClient
from careercompass.scoring.engine import confidence_label, fit_percent
from careercompass.scoring.planner import Action, decide
from careercompass.scoring.types import Answer, parse_clarify_id

from .nodes.llm_tasks import llm_allowed, narrate_chapter, parse_open_answer
from .state import Pending, SessionState

CHAPTER_NAMES = {
    "prologue": "基本情况",
    "guild": "工作方式",
    "library": "学习与研究",
    "tavern": "协作风格",
    "forge": "兴趣方向",
    "fate": "情境选择",
    "trial": "开放问题",
    "followup": "补充问题",
    "clarify": "再确认一下",
}
DEFAULT_TRANSITIONS = {
    "prologue": "先了解一下你目前的情况。这些信息只用来判断哪些方向对你可行。",
    "guild": "下面是一些关于工作方式的描述，凭第一感觉选出最接近你的程度。",
    "library": "这一部分关于你如何对待学习与研究。",
    "tavern": "这一部分关于你和他人协作的方式。",
    "forge": "这一部分关于你真正感兴趣的技术领域。",
    "fate": "接下来是几个具体情境，选出你最可能的做法。",
    "trial": "用你自己的话回答两个问题，写得越具体，结果越准确。",
    "followup": "你在两个方向之间非常接近，再回答一个问题帮助区分。",
    "clarify": "你对两道意思相反的题给出了同样强烈的回答，请再确认一次。",
}


class AnswerError(ValueError):
    pass


@dataclass
class Runtime:
    kb: KnowledgeBase
    llm: LLMClient | None = None
    compose_report: bool = (
        False  # compose the report inside the graph (CLI / MCP); the API streams it instead
    )
    deep_only: bool = False


class GraphState(TypedDict, total=False):
    session: SessionState
    incoming: Answer | None
    back: bool
    action: Action | None


def _rt(config: RunnableConfig) -> Runtime:
    return config["configurable"]["rt"]


def validate_answer(kb: KnowledgeBase, pending: Pending | None, ans: Answer) -> Answer:
    if pending is None:
        raise AnswerError("no question is waiting for an answer")
    if ans.question_id != pending.question_id:
        raise AnswerError(f"expected an answer to {pending.question_id}, got {ans.question_id}")
    v = ans.value
    pair = parse_clarify_id(ans.question_id)
    if pair:
        if v not in pair:
            raise AnswerError(f"clarification answer must be one of {list(pair)}")
        return ans
    q = kb.questions[ans.question_id]
    if q.type == "likert7":
        if isinstance(v, bool) or not isinstance(v, int) or not -3 <= v <= 3:
            raise AnswerError("likert answer must be an integer from -3 to 3")
    elif q.type in ("condition", "scenario"):
        if not isinstance(v, str) or v not in {o.value for o in q.options}:
            raise AnswerError(f"answer must be one of {[o.value for o in q.options]}")
    elif q.type == "rank":
        valid = {o.value for o in q.options}
        if not isinstance(v, list) or len(v) != 3 or len(set(v)) != 3 or not set(v) <= valid:
            raise AnswerError("rank answer must be a list of 3 distinct chest values")
    elif q.type == "open":
        if not isinstance(v, str) or len(v) > 2000:
            raise AnswerError("open answer must be text of at most 2000 characters")
    return ans


# ----------------------------------------------------------------------------- nodes
def ingest(state: GraphState, config: RunnableConfig) -> GraphState:
    rt = _rt(config)
    s = state["session"].model_copy(deep=True)
    if state.get("back"):
        if s.answers:
            last = s.answers.pop()
            s.evidence = [e for e in s.evidence if e.question_id != last.question_id]
            s.trace.append(f"back: removed answer to {last.question_id}")
        return {"session": s, "incoming": None, "back": False}
    ans = state.get("incoming")
    if ans is not None:
        ans = validate_answer(rt.kb, s.pending, ans)
        s.answers.append(ans)
        q = rt.kb.questions.get(ans.question_id)
        if q is not None and q.type == "open" and str(ans.value).strip():
            if llm_allowed(s, rt.kb, rt.llm):
                parse_open_answer(s, rt.kb, rt.llm, q, str(ans.value))
            else:
                s.trace.append(f"parser: offline, open answer {q.id} not scored")
    return {"session": s, "incoming": None}


def route(state: GraphState, config: RunnableConfig) -> GraphState:
    rt = _rt(config)
    s = state["session"].model_copy(deep=True)
    act = decide(s.answers, rt.kb, s.mode, s.evidence)
    res = act.result
    s.trait_scores, s.interest_scores = res.trait_scores, res.interest_scores
    s.ranking = [(r.role, round(r.total, 6)) for r in res.ranking]
    s.gated_roles, s.margin = res.gated, res.margin
    s.single_response_style = res.single_response_style
    s.followups_used = sum(1 for a in s.answers if (q := rt.kb.questions.get(a.question_id)) and not q.core)
    s.clarifications_used = sum(1 for a in s.answers if parse_clarify_id(a.question_id))
    s.trace.append(act.reason)
    tracing.record({"task": "router", "session_id": s.session_id, "decision": act.kind, "reason": act.reason})
    return {"session": s, "action": act}


def present(state: GraphState, config: RunnableConfig) -> GraphState:
    rt = _rt(config)
    s = state["session"].model_copy(deep=True)
    act = state["action"]
    assert act is not None and act.question_id is not None
    if act.kind == "clarify":
        s.pending = Pending(
            kind="clarify",
            question_id=act.question_id,
            chapter="clarify",
            transition=DEFAULT_TRANSITIONS["clarify"],
        )
        return {"session": s}
    q = rt.kb.questions[act.question_id]
    chapter = "followup" if act.kind == "followup" else q.chapter
    transition = None
    if act.kind == "followup":
        transition = DEFAULT_TRANSITIONS["followup"]
    elif chapter not in s.chapters_seen:
        s.chapters_seen.append(chapter)
        if not rt.deep_only and llm_allowed(s, rt.kb, rt.llm):
            qs = [rt.kb.questions[i] for i in _chapter_ids(rt.kb, s.mode, chapter)]
            narrate_chapter(s, rt.kb, rt.llm, CHAPTER_NAMES[chapter], qs)
        transition = s.transitions.get(chapter, DEFAULT_TRANSITIONS[chapter])
    flavor = s.narration.get(q.id, q.flavor)
    s.pending = Pending(
        kind=act.kind, question_id=q.id, chapter=chapter, transition=transition, flavor=flavor
    )
    return {"session": s}


def finalize(state: GraphState, config: RunnableConfig) -> GraphState:
    s = state["session"].model_copy(deep=True)
    act = state["action"]
    assert act is not None and act.winner
    win = next(r for r in act.result.ranking if r.role == act.winner)
    s.pending = None
    s.result_role = act.winner
    s.gene_code = act.result.gene_code
    s.fit_percent = fit_percent(win.total)
    s.confidence = confidence_label(act.result.margin)
    return {"session": s}


def compose(state: GraphState, config: RunnableConfig) -> GraphState:
    from .session import collect_report, compose_report_text  # local import: session imports this module

    rt = _rt(config)
    s = state["session"].model_copy(deep=True)
    s.report_md = collect_report(compose_report_text(s, rt))
    return {"session": s}


def _chapter_ids(kb: KnowledgeBase, mode: str, chapter: str) -> list[str]:
    return [q.id for q in kb.questions.values() if q.core and mode in q.modes and q.chapter == chapter]


def _after_route(state: GraphState) -> str:
    act = state.get("action")
    return "finalize" if act is not None and act.kind == "resolve" else "present"


def _after_finalize(state: GraphState, config: RunnableConfig) -> str:
    return "compose" if _rt(config).compose_report else END


@lru_cache(maxsize=1)
def build_graph():
    g = StateGraph(GraphState)
    g.add_node("ingest", ingest)
    g.add_node("route", route)
    g.add_node("present", present)
    g.add_node("finalize", finalize)
    g.add_node("compose", compose)
    g.add_edge(START, "ingest")
    g.add_edge("ingest", "route")
    g.add_conditional_edges("route", _after_route, {"present": "present", "finalize": "finalize"})
    g.add_edge("present", END)
    g.add_conditional_edges("finalize", _after_finalize, {"compose": "compose", END: END})
    g.add_edge("compose", END)
    return g.compile()
