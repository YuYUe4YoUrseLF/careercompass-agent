"""Unit and property tests for the scoring engine (AGENTS.md B7)."""

from __future__ import annotations

import random

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from careercompass.kb.loader import default_kb
from careercompass.kb.schema import DIMENSIONS, INTERESTS
from careercompass.scoring.adaptive import select_followup
from careercompass.scoring.consistency import find_contradictions, single_response_style
from careercompass.scoring.engine import confidence_label, evidence_deltas, fit_percent, score
from careercompass.scoring.fit import interest_fit, trait_fit, weighted_cosine
from careercompass.scoring.planner import core_sequence, decide
from careercompass.scoring.simulate import random_policy, run_session
from careercompass.scoring.tiebreak import resolve
from careercompass.scoring.traits import gene_code, trait_scores
from careercompass.scoring.types import Answer, Evidence, clarify_id

KB = default_kb()
SETTINGS = settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])


# ----------------------------------------------------------------------------- helpers
def base_conditions(**over: str) -> list[Answer]:
    cond = {
        "C1": "master",
        "C2": "project",
        "C3": "intern1",
        "C4": "solid",
        "C5": "maybe",
        "C6": "lean_no",
        "C7": "any",
        "C8": "some",
    }
    cond.update(over)
    return [Answer(question_id=f"c{i}", value=cond[f"C{i}"]) for i in range(1, 9)]


@st.composite
def answer_sheets(draw, mode: str = "standard") -> list[Answer]:
    out: list[Answer] = []
    c1 = None
    for qid in core_sequence(KB, mode):
        q = KB.questions[qid]
        if q.type == "likert7":
            v = draw(st.integers(-3, 3))
        elif q.type == "rank":
            v = draw(st.permutations(list(INTERESTS)))[:3]
        elif q.type == "open":
            v = draw(st.text(max_size=20))
        elif q.type == "condition" and q.condition_id == "C6":
            opts = ["in_phd"] if c1 == "phd" else ["decided", "hesitant", "lean_no", "never"]
            v = draw(st.sampled_from(opts))
        else:
            v = draw(st.sampled_from([o.value for o in q.options]))
        if qid == "c1":
            c1 = v
        out.append(Answer(question_id=qid, value=v))
    return out


# ----------------------------------------------------------------------------- properties
@SETTINGS
@given(answer_sheets())
def test_deterministic(ans):
    a, b = score(ans, KB), score(list(ans), KB)
    assert a.model_dump() == b.model_dump()
    assert resolve(a, KB).role == resolve(b, KB).role


@SETTINGS
@given(answer_sheets())
def test_exactly_one_eligible_winner(ans):
    res = score(ans, KB)
    win = resolve(res, KB)
    assert win.role in KB.roles
    assert win.role not in res.gated
    assert len({rs.role for rs in res.ranking}) == len(res.ranking) == 22 - len(res.gated)


@SETTINGS
@given(answer_sheets())
def test_value_ranges(ans):
    res = score(ans, KB)
    assert all(-1 <= res.trait_scores[d] <= 1 for d in DIMENSIONS)
    assert all(0 <= res.interest_scores[k] <= 1 for k in INTERESTS)
    for rs in res.ranking:
        assert 0 <= rs.trait_fit <= 1 + 1e-9
        assert 0 <= rs.interest_fit <= 1 + 1e-9
        assert 0.6 - 1e-9 <= rs.feasibility <= 1
        assert 0 <= rs.bonus <= 0.05 + 1e-9
    totals = [rs.total for rs in res.ranking]
    assert totals == sorted(totals, reverse=True)
    assert res.margin >= 0
    assert len(res.gene_code) == 6


@SETTINGS
@given(answer_sheets(), st.sampled_from(["never"]))
def test_gate_civil_service(ans, c5):
    ans = [a if a.question_id != "c5" else Answer(question_id="c5", value=c5) for a in ans]
    res = score(ans, KB)
    assert "civil_service" in res.gated
    assert resolve(res, KB).role != "civil_service"


@SETTINGS
@given(answer_sheets())
def test_degree_gates(ans):
    res = score(ans, KB)
    c1 = res.conditions["C1"]
    win = resolve(res, KB).role
    if c1 == "phd":
        assert {"phd", "research_assistant"} <= set(res.gated)
        assert win not in ("phd", "research_assistant")
    else:
        assert "faculty_postdoc" in res.gated
        assert win != "faculty_postdoc"


@SETTINGS
@given(answer_sheets())
def test_followup_is_unasked_pool_question(ans):
    res = score(ans, KB)
    asked = {a.question_id for a in ans}
    qid = select_followup(res, KB, asked, "standard")
    assert qid is None or (qid not in asked and not KB.questions[qid].core)
    assert qid == select_followup(res, KB, asked, "standard")


@settings(max_examples=25, deadline=None)
@given(st.integers(0, 10_000), st.sampled_from(["quick", "standard"]))
def test_full_session_terminates_within_limits(seed, mode):
    run = run_session(KB, mode, random_policy(random.Random(seed)))
    assert run.final.kind == "resolve" and run.final.winner in KB.roles
    follow = sum(1 for t in run.trace if t.startswith("followup"))
    clar = sum(1 for t in run.trace if t.startswith("clarify"))
    assert follow <= KB.config.scoring.max_followups[mode]
    assert clar <= KB.config.scoring.max_clarifications
    # same seed -> same answers -> same winner
    again = run_session(KB, mode, random_policy(random.Random(seed)))
    assert again.final.winner == run.final.winner and again.answers == run.answers


# ----------------------------------------------------------------------------- unit tests
def _likert(qid: str, agree_with_positive_pole: int) -> Answer:
    """Answer so that the effect points to the positive pole with strength 0..3 (negative -> negative pole)."""
    q = KB.questions[qid]
    v = -agree_with_positive_pole if q.reverse else agree_with_positive_pole
    return Answer(question_id=qid, value=v)


def profile(dims: dict[str, int], rank: list[str], scen: dict[str, str], **cond: str) -> list[Answer]:
    ans = base_conditions(**cond)
    for qid in (
        "g1",
        "g2",
        "g3",
        "g4",
        "g5",
        "g6",
        "l1",
        "l2",
        "l3",
        "l4",
        "l5",
        "l6",
        "t1",
        "t2",
        "t3",
        "f1",
        "f2",
        "f3",
    ):
        d = max(KB.questions[qid].loadings.items(), key=lambda kv: abs(kv[1]))[0]
        ans.append(_likert(qid, dims[d]))
    ans.append(Answer(question_id="f4", value=rank))
    for k, v in scen.items():
        ans.append(Answer(question_id=k, value=v))
    return ans


@pytest.mark.parametrize(
    "dims,rank,scen,cond,expected",
    [
        (
            {"D1": 2, "D2": 3, "D3": 0, "D4": 1, "D5": 1, "D6": 3},
            ["ai", "product_web", "data"],
            {"s1": "C", "s2": "D", "s3": "C"},
            {"C3": "intern1"},
            "agent_dev",
        ),
        (
            {"D1": -3, "D2": 2, "D3": 2, "D4": 1, "D5": 2, "D6": -3},
            ["public", "product_web", "data"],
            {"s1": "A", "s2": "C", "s3": "A"},
            {"C5": "preparing"},
            "civil_service",
        ),
        (
            {"D1": 0, "D2": -3, "D3": -2, "D4": 0, "D5": -3, "D6": 1},
            ["research", "ai", "systems"],
            {"s1": "D", "s2": "A", "s3": "B"},
            {"C6": "decided", "C2": "paper"},
            "phd",
        ),
        (
            {"D1": -1, "D2": -3, "D3": 2, "D4": 0, "D5": -3, "D6": 0},
            ["research", "data", "public"],
            {"s1": "D", "s2": "A", "s3": "A"},
            {"C1": "phd", "C6": "in_phd", "C2": "top_paper"},
            "faculty_postdoc",
        ),
        (
            {"D1": 1, "D2": 0, "D3": -3, "D4": -3, "D5": -2, "D6": 0},
            ["systems", "ai", "data"],
            {"s1": "B", "s2": "B", "s3": "B"},
            {},
            "ai_infra",
        ),
        (
            {"D1": 0, "D2": 3, "D3": 3, "D4": 3, "D5": 2, "D6": 1},
            ["product_web", "data", "ai"],
            {"s1": "A", "s2": "B", "s3": "A"},
            {},
            "pm",
        ),
    ],
)
def test_archetypes(dims, rank, scen, cond, expected):
    res = score(profile(dims, rank, scen, **cond), KB)
    assert resolve(res, KB).role == expected, [(r.role, round(r.total, 3)) for r in res.ranking[:4]]


def test_trait_scores_neutral_and_extremes():
    assert all(v == 0 for v in trait_scores([], KB).values())
    up = profile(dict.fromkeys(DIMENSIONS, 3), ["ai", "data", "game"], {}, C8="intense")
    u = trait_scores(up, KB)
    assert all(u[d] > 0.8 for d in DIMENSIONS)
    assert gene_code(u) == "VAHTWF"


def test_reverse_items_flip_direction():
    u = trait_scores([Answer(question_id="g2", value=3)], KB)  # "I want a predictable life" -> stable pole
    assert u["D1"] == -1.0


def test_c8_counts_towards_d1():
    u = trait_scores([Answer(question_id="c8", value="intense")], KB)
    assert u["D1"] == pytest.approx(2 * 0.8 / (3 * 0.8))


def test_open_evidence_is_capped():
    ev = [
        Evidence(question_id="o1", quote="x", kind="dimension", target="D1", direction=1, strength=1.0)
    ] * 10
    d, _ = evidence_deltas(ev, 0.15)
    assert d["D1"] == pytest.approx(0.15)
    u = trait_scores([], KB, d)
    assert u["D1"] == pytest.approx(0.15)


def test_fit_functions_bounds():
    role = KB.roles["agent_dev"]
    u = dict(role.trait_target)
    assert weighted_cosine(u, role) == pytest.approx(1.0)
    assert trait_fit(u, role, 0.6) == pytest.approx(1.0)
    assert interest_fit(dict.fromkeys(INTERESTS, 0.0), role) == 0.0


def test_contradiction_and_clarification():
    ans = base_conditions() + [Answer(question_id="g1", value=3), Answer(question_id="g2", value=3)]
    assert find_contradictions(ans, KB) == [("g1", "g2")]
    act = decide(ans, KB, "standard")
    assert act.kind == "clarify" and act.question_id == clarify_id("g1", "g2")
    ans2 = ans + [Answer(question_id=act.question_id, value="g1")]
    assert find_contradictions(ans2, KB) == []
    # the non-chosen statement is neutralised (answer 0, still counted in the denominator);
    # D1 = (g1: 3*1 + g2: 0 + c8 "some": 0*0.8) / (3 * (1 + 1 + 0.8))
    assert trait_scores(ans2, KB)["D1"] == pytest.approx(3 / (3 * 2.8))


def test_single_response_style():
    ans = [Answer(question_id=q, value=1) for q in ("g1", "g2", "g3", "g4", "g5", "g6")]
    assert single_response_style(ans, KB)
    assert not single_response_style(ans[:5] + [Answer(question_id="g6", value=2)], KB)


def test_display_helpers():
    assert fit_percent(0.3) == 60 and fit_percent(0.995) == 98 and fit_percent(0.85) == 85
    assert confidence_label(0.1) == "高" and confidence_label(0.05) == "中"
    assert confidence_label(0.01) == "中（经追问确定）"


def test_tiebreak_prefers_higher_trait_fit():
    res = score(profile(dict.fromkeys(DIMENSIONS, 0), ["ai", "research", "data"], {}), KB)
    forced = res.model_copy(update={"margin": 0.0})
    win = resolve(forced, KB)
    eps = KB.config.scoring.epsilon
    cands = [r for r in res.ranking if res.ranking[0].total - r.total < eps]
    assert win.trait_fit == max(r.trait_fit for r in cands)
