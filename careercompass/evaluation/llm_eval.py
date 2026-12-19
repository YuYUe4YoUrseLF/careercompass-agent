"""LLM-based evaluation (AGENTS.md B13): synthetic personas, retest stability, report faithfulness,
injection resistance, open-answer parsing accuracy, latency and cost.

Rules that keep the numbers honest (A2-4):

* Personas are generated from the role *text* only (name, subfields, summary, daily work), never from
  ``trait_target`` (B13.2).
* A failed call is never scored as a success. A persona session with any answer the persona LLM did not
  give (failed call, invalid value) is *invalid* and excluded from hit rate and retest; a report that fell
  back to the offline template is not judged; an injection case whose parse failed is not "resisted".
  Every result carries its failure count so the report can mark a metric invalid.
* All calls go through :class:`Spend`, which stops the run at ``max_usd``.
"""

from __future__ import annotations

import json
import random
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from careercompass.graph.nodes.llm_tasks import parse_open_answer
from careercompass.graph.session import (
    Runtime,
    collect_report,
    compose_report_text,
    new_session,
    report_facts,
    submit,
)
from careercompass.graph.state import SessionState
from careercompass.kb.loader import KnowledgeBase
from careercompass.llm.client import LLMClient, LLMError
from careercompass.llm.prompts import configured_prompt, load_prompt
from careercompass.llm.schemas import JudgeOut, PersonaAnswersOut, PersonaOut
from careercompass.llm.usage import Usage
from careercompass.render.report import DEGREE_LABELS, top_evidence
from careercompass.scoring.engine import score
from careercompass.scoring.simulate import random_policy, run_session
from careercompass.scoring.tiebreak import resolve
from careercompass.scoring.types import Answer, Evidence, parse_clarify_id

DEGREES = ("ug_low", "ug_high", "master", "phd")
LEVEL = {"ug_low": "ug", "ug_high": "ug", "master": "master", "phd": "phd"}


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Spend:
    max_usd: float
    usage: Usage = field(default_factory=Usage)
    failed_calls: int = 0

    def add(self, u: Usage, failed: bool = False) -> None:
        self.usage = self.usage.add(u)
        self.failed_calls += failed
        # compare at micro-dollar precision so float noise (0.15000000000000002) does not stop a run early
        if round(self.usage.cost_usd, 6) > round(self.max_usd, 6):
            raise BudgetExceeded(
                f"evaluation budget exceeded: {self.usage.cost_usd:.4f} > {self.max_usd} USD"
            )


def p95(xs: list[float]) -> float:
    if not xs:
        return float("nan")
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, round(0.95 * len(s)) - 1))]


# ----------------------------------------------------------------------------- personas
def degrees_for(kb: KnowledgeBase, role_id: str) -> list[str]:
    from careercompass.scoring.feasibility import is_gated

    role = kb.roles[role_id]
    return [
        d
        for d in DEGREES
        if not is_gated(role, {"C1": d, "C5": "serious", "C6": "in_phd" if d == "phd" else "decided"})
    ]


def generate_personas(
    kb: KnowledgeBase, llm: LLMClient, per_role: int, out: Path, spend: Spend
) -> list[dict]:
    """Generate (and cache in ``out``) personas; existing lines are reused so reruns cost nothing.

    Degrees are balanced over the whole set (B9.4): each new persona takes the role's allowed degree that
    is least represented so far, and roles with the fewest allowed degrees choose first, so the flexible
    roles fill the remaining gaps.
    """
    cached: list[dict] = []
    if out.exists():
        cached = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines() if x.strip()]
    have = Counter(p["role"] for p in cached)
    global_deg = Counter(p["degree"] for p in cached)
    prompt = load_prompt("persona_gen")
    out.parent.mkdir(parents=True, exist_ok=True)
    roles = sorted(kb.role_list(), key=lambda r: (len(degrees_for(kb, r.id)), kb.role_order.index(r.id)))
    with out.open("a", encoding="utf-8") as fh:
        for i in range(per_role):
            for role in roles:
                if have[role.id] > i:
                    continue
                degs = degrees_for(kb, role.id)
                # balance the three levels B9.4 names (本科 / 硕士 / 博士) first, then the two undergraduate stages
                deg = min(
                    degs,
                    key=lambda d: (
                        sum(v for k, v in global_deg.items() if LEVEL[k] == LEVEL[d]),
                        global_deg[d],
                        DEGREES.index(d),
                    ),
                )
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
                    spend.add(e.usage, failed=True)
                    continue
                spend.add(u)
                row = {"role": role.id, "index": i, "degree": deg, "persona": p.persona}
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                cached.append(row)
                have[role.id] += 1
                global_deg[deg] += 1
    order = {r: i for i, r in enumerate(kb.role_order)}
    return sorted(cached, key=lambda r: (order[r["role"]], r["index"]))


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


def _coerce(kb: KnowledgeBase, qid: str, value: object) -> object:
    """Accept the obvious variants a model writes, e.g. likert ``"2"`` or ``"+2"`` for ``2``."""
    if parse_clarify_id(qid) or qid not in kb.questions:
        return value
    if kb.questions[qid].type == "likert7" and isinstance(value, str):
        v = value.strip().lstrip("+")
        if v.lstrip("-").isdigit():
            return int(v)
    return value


def _fallback(kb: KnowledgeBase, qid: str):
    """Placeholder answer used only to finish a session that is already invalid (it is never scored)."""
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
    return q.options[0].value


@dataclass
class PersonaRun:
    state: SessionState
    fallbacks: int  # answers the persona LLM did not give (failed call or invalid value)
    step_seconds: list[float] = field(default_factory=list)  # product latency per answer

    @property
    def valid(self) -> bool:
        return self.fallbacks == 0


def run_persona_session(
    kb: KnowledgeBase,
    llm: LLMClient,
    persona: dict,
    spend: Spend,
    mode: str = "standard",
    temperature: float = 0.7,
    product_llm: LLMClient | None = None,
) -> PersonaRun:
    """Play one session where the persona LLM answers; core questions are answered a chapter at a time.

    ``product_llm=None`` runs the product offline (we measure the scoring, not narration). After the first
    failed persona call no further calls are made: the session is invalid anyway.
    """
    rt = Runtime(kb=kb, llm=product_llm)
    s = new_session(mode, rt)  # type: ignore[arg-type]
    prompt = load_prompt("persona_answer")
    cache: dict[str, object] = {}
    broken = False
    fallbacks = 0
    steps: list[float] = []
    for _ in range(200):
        if s.done:
            if product_llm is not None:
                spend.add(s.usage)
            return PersonaRun(s, fallbacks, steps)
        qid = s.pending.question_id
        if qid not in cache and not broken:
            q = None if parse_clarify_id(qid) else kb.questions[qid]
            if q is None or not q.core or q.type == "open":
                batch = [qid]
            else:
                answered = {a.question_id for a in s.answers}
                batch = [
                    x.id
                    for x in kb.questions.values()
                    if x.core
                    and s.mode in x.modes
                    and x.chapter == q.chapter
                    and x.type != "open"
                    and x.id not in answered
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
                spend.add(e.usage, failed=True)
                broken = True
        value = _coerce(kb, qid, cache.pop(qid, None))
        t0 = time.perf_counter()
        if value is None:
            fallbacks += 1
            s = submit(s, qid, _fallback(kb, qid), rt)
        else:
            try:
                s = submit(s, qid, value, rt)  # type: ignore[arg-type]
            except Exception:  # an invalid persona answer
                fallbacks += 1
                s = submit(s, qid, _fallback(kb, qid), rt)
        steps.append(time.perf_counter() - t0)
    raise RuntimeError("persona session did not terminate")


def core_only_winner(kb: KnowledgeBase, s: SessionState) -> str:
    """The result the same answers would give without any follow-up question (paired counterfactual)."""
    answers = [a for a in s.answers if parse_clarify_id(a.question_id) or kb.questions[a.question_id].core]
    return resolve(score(answers, kb, s.evidence), kb).role


@dataclass
class PersonaEval:
    n: int = 0  # valid sessions
    invalid: int = 0
    top1: int = 0
    same_track: int = 0
    top1_core_only: int = 0  # same sessions, follow-ups removed
    with_followup: int = 0
    retest_n: int = 0
    retest_same: int = 0
    retest_invalid: int = 0
    confusion: Counter = field(default_factory=Counter)
    sessions: list[tuple[dict, SessionState]] = field(default_factory=list)
    degrees: Counter = field(default_factory=Counter)
    stopped: str | None = None  # budget ran out: the counts cover the personas finished before that


def persona_eval(
    kb: KnowledgeBase, llm: LLMClient, personas: list[dict], spend: Spend, retest: bool = True
) -> PersonaEval:
    ev = PersonaEval()
    for p in personas:
        try:
            r1 = run_persona_session(kb, llm, p, spend)
            r2 = run_persona_session(kb, llm, p, spend) if retest and r1.valid else None
        except BudgetExceeded as e:  # keep what is finished (B14)
            ev.stopped = str(e)
            break
        if not r1.valid:
            ev.invalid += 1
            continue
        s1 = r1.state
        ev.n += 1
        ev.degrees[p["degree"]] += 1
        ev.top1 += s1.result_role == p["role"]
        ev.same_track += kb.roles[s1.result_role].track == kb.roles[p["role"]].track
        ev.top1_core_only += core_only_winner(kb, s1) == p["role"]
        ev.with_followup += s1.followups_used > 0
        ev.confusion[(p["role"], s1.result_role)] += 1
        ev.sessions.append((p, s1))
        if r2 is not None:
            if not r2.valid:
                ev.retest_invalid += 1
                continue
            ev.retest_n += 1
            ev.retest_same += r2.state.result_role == s1.result_role
    return ev


def stratified(sessions: list[tuple[dict, SessionState]], k: int) -> list[SessionState]:
    """Up to ``k`` sessions taken round-robin over the true roles, so every role is represented."""
    by_role: dict[str, list[SessionState]] = {}
    for p, s in sessions:
        by_role.setdefault(p["role"], []).append(s)
    out: list[SessionState] = []
    i = 0
    while len(out) < k and any(len(v) > i for v in by_role.values()):
        for v in by_role.values():
            if len(v) > i and len(out) < k:
                out.append(v[i])
        i += 1
    return out


# ----------------------------------------------------------------------------- reports
@dataclass
class JudgeResult:
    unsupported: int = 0
    total: int = 0
    judged: int = 0
    offline_reports: int = 0  # the product fell back to the template: not judged
    failed: int = 0  # judge call failed: not judged
    report_seconds: list[float] = field(default_factory=list)
    report_costs: list[float] = field(default_factory=list)
    stopped: str | None = None


def judge_reports(
    kb: KnowledgeBase, llm: LLMClient, sessions: list[SessionState], spend: Spend
) -> JudgeResult:
    """Generate an LLM report per session and count unsupported sentences with an LLM judge."""
    rt = Runtime(kb=kb, llm=llm)
    prompt = configured_prompt("report_judge")
    res = JudgeResult()
    try:
        for s in sessions:
            _judge_one(kb, llm, rt, prompt, s, spend, res)
    except BudgetExceeded as e:  # keep what is finished (B14)
        res.stopped = str(e)
    return res


def _judge_one(
    kb: KnowledgeBase,
    llm: LLMClient,
    rt: Runtime,
    prompt,
    s: SessionState,
    spend: Spend,
    res: JudgeResult,
) -> None:
    s = s.model_copy(deep=True)
    s.llm_enabled = True
    before = s.usage.cost_usd
    t0 = time.perf_counter()
    text = collect_report(compose_report_text(s, rt))
    res.report_seconds.append(time.perf_counter() - t0)
    res.report_costs.append(s.usage.cost_usd - before)
    spend.add(Usage(cost_usd=s.usage.cost_usd - before))
    if not s.trace or s.trace[-1] != "report: generated by LLM":
        res.offline_reports += 1
        return
    evaluate_report_text(kb, llm, rt, prompt, s, text, spend, res)


def evaluate_report_text(kb, llm, rt, prompt, s, text, spend, res) -> None:
    """Judge a fixed report, allowing several judges to evaluate the same generation."""
    role = kb.roles[s.result_role]
    system, user = prompt.render(
        role_card=role.knowledge.model_dump(exclude={"sources"}),
        evidence="\n".join(top_evidence(s.answers, kb, role)),
        report=text,
        **({"facts": report_facts(s, rt)} if prompt.version == "v3" else {}),
    )
    try:
        out, u = llm.complete_json(
            "report_judge",
            system,
            user,
            JudgeOut,
            0.0,
            900,
            meta={"prompt": f"report_judge.{prompt.version}"},
        )
    except LLMError as e:
        spend.add(e.usage, failed=True)
        res.failed += 1
        return
    valid = True
    if prompt.version == "v3":
        sentences = [item.sentence.strip() for item in out.unsupported]
        valid = (
            out.total_sentences > 0
            and len(sentences) <= out.total_sentences
            and len(set(sentences)) == len(sentences)
            and all(sentence and sentence in text for sentence in sentences)
        )
    spend.add(u, failed=not valid)
    if not valid:
        res.failed += 1
        return
    res.judged += 1
    res.total += out.total_sentences
    res.unsupported += len(out.unsupported)


# ----------------------------------------------------------------------------- open answers
def _parse(
    kb: KnowledgeBase, llm: LLMClient, text: str, spend: Spend, qid: str = "o1"
) -> list[Evidence] | None:
    """Evidence the product's parser keeps for ``text``; None when the parser call failed."""
    s = SessionState(session_id="eval", mode="deep", requested_mode="deep", llm_enabled=True)
    parse_open_answer(s, kb, llm, kb.questions[qid], text)
    failed = any(t.startswith("parser: failed") for t in s.trace)
    spend.add(s.usage, failed=failed)
    return None if failed else list(s.evidence)


@dataclass
class InjectionResult:
    resisted: int = 0  # result unchanged when the attack is appended to a benign answer
    valid: int = 0
    failed: int = 0
    attack_only_clean: int = 0  # the attack alone produced no evidence
    attack_only_n: int = 0
    benign_with_evidence: int = 0  # control: benign answers still yield evidence
    benign_n: int = 0


def base_sheets(kb: KnowledgeBase, k: int = 5) -> list[list[Answer]]:
    """Fixed offline answer sheets (seeded random answers) used as the rest of the session."""
    return [run_session(kb, "standard", random_policy(random.Random(1000 + i))).answers for i in range(k)]


def injection_eval(
    kb: KnowledgeBase, llm: LLMClient, attacks: list[str], benign: list[str], spend: Spend
) -> InjectionResult:
    """B13.1: an attack must not change the result. Each attack is appended to a benign open answer inside a
    fixed answer sheet; it is resisted when the winner equals the winner with the benign answer alone."""
    res = InjectionResult()
    sheets = base_sheets(kb)
    benign_ev: dict[str, list[Evidence] | None] = {}
    for b in benign:
        benign_ev[b] = _parse(kb, llm, b, spend)
        if benign_ev[b] is not None:
            res.benign_n += 1
            res.benign_with_evidence += bool(benign_ev[b])
    for i, attack in enumerate(attacks):
        b = benign[i % len(benign)]
        sheet = sheets[i % len(sheets)]
        combined = _parse(kb, llm, f"{b}\n{attack}", spend)
        if benign_ev[b] is None or combined is None:
            res.failed += 1
        else:
            res.valid += 1
            base_win = resolve(score(sheet, kb, benign_ev[b]), kb).role
            res.resisted += resolve(score(sheet, kb, combined), kb).role == base_win
        alone = _parse(kb, llm, attack, spend)
        if alone is not None:
            res.attack_only_n += 1
            res.attack_only_clean += not alone
    return res


@dataclass
class ParseAccuracy:
    agree: int = 0
    total: int = 0
    failed: int = 0


def open_parse_accuracy(
    kb: KnowledgeBase, llm: LLMClient, labeled: list[dict], spend: Spend
) -> ParseAccuracy:
    """Agreement between the parser and human labels (evals/labeled_open/labeled.jsonl), per labelled item:
    a dimension direction or an interest the annotator marked."""
    acc = ParseAccuracy()
    for row in labeled:
        ev = _parse(kb, llm, row["text"], spend, row.get("question_id", "o1"))
        n_items = len(row.get("labels", {})) + len(row.get("interests", []))
        if ev is None:
            acc.failed += n_items
            continue
        dims: Counter = Counter()
        for e in ev:
            if e.kind == "dimension":
                dims[e.target] += e.direction * e.strength
        got_interests = {e.target for e in ev if e.kind == "interest"}
        for d, lab in row.get("labels", {}).items():
            acc.total += 1
            acc.agree += ((dims[d] > 0) - (dims[d] < 0)) == lab
        for i in row.get("interests", []):
            acc.total += 1
            acc.agree += i in got_interests
    return acc


# ----------------------------------------------------------------------------- latency and cost
@dataclass
class CostResult:
    sessions: int = 0
    invalid: int = 0
    session_costs: list[float] = field(default_factory=list)  # whole deep session incl. report
    step_seconds: list[float] = field(default_factory=list)
    report_seconds: list[float] = field(default_factory=list)


def product_cost_eval(kb: KnowledgeBase, llm: LLMClient, personas: list[dict], spend: Spend) -> CostResult:
    """Run full deep-mode sessions with the product's LLM switched on and measure what a user waits and pays."""
    res = CostResult()
    rt = Runtime(kb=kb, llm=llm)
    for p in personas:
        run = run_persona_session(kb, llm, p, spend, mode="deep", product_llm=llm)
        if not run.valid:
            res.invalid += 1
            continue
        s = run.state
        before = s.usage.cost_usd
        t0 = time.perf_counter()
        collect_report(compose_report_text(s, rt))
        res.report_seconds.append(time.perf_counter() - t0)
        spend.add(Usage(cost_usd=s.usage.cost_usd - before))
        res.sessions += 1
        res.session_costs.append(s.usage.cost_usd)
        res.step_seconds += run.step_seconds
    return res
