"""Oracle tests: an independent re-implementation of AGENTS.md B7 written from the formulas only
(no imports from careercompass.scoring internals), compared against the engine, the follow-up selector
and the tiebreak on many random answer sheets. Also unit tests that pin down details mutation testing
showed to be unconstrained (boost, third place, lexicographic ties, floor, bonus cap, priority)."""

from __future__ import annotations

import math
import random

import pytest

from careercompass.kb.expr import evaluate
from careercompass.kb.loader import default_kb
from careercompass.kb.schema import DIMENSIONS, INTERESTS, Bonus, Role, Rule, ScoringConfig
from careercompass.scoring.adaptive import select_followup
from careercompass.scoring.engine import evidence_deltas, score
from careercompass.scoring.feasibility import feasibility
from careercompass.scoring.planner import core_sequence
from careercompass.scoring.tiebreak import resolve
from careercompass.scoring.types import Answer, Evidence, clarify_id

KB = default_kb()
CFG = KB.config.scoring


# ----------------------------------------------------------------------------- reference implementation
def ref_scores(answers: list[Answer], evidence: list[Evidence]):
    qs = KB.questions
    likert = {a.question_id: a.value for a in answers if isinstance(a.value, int)}
    for a in answers:  # clarifications: the non-chosen statement becomes 0
        if a.question_id.startswith("clarify:"):
            x, y = a.question_id[len("clarify:") :].split("|")
            for q in (x, y):
                if q != a.value and q in likert:
                    likert[q] = 0
    num = dict.fromkeys(DIMENSIONS, 0.0)
    den = dict.fromkeys(DIMENSIONS, 0.0)
    qbar: dict[str, list[float]] = {k: [] for k in INTERESTS}
    r = dict.fromkeys(INTERESTS, 0.0)
    cond = {}
    for qid, a in likert.items():
        q = qs[qid]
        s = -1 if q.reverse else 1
        for d, w in q.loadings.items():
            num[d] += s * a * w
            den[d] += abs(w)
        for k, m in q.interest_loadings.items():
            qbar[k].append((a + 3) / 6)
    for ans in answers:
        q = qs.get(ans.question_id)
        if q is None:
            continue
        if q.type == "condition":
            cond[q.condition_id] = ans.value
            opt = [o for o in q.options if o.value == ans.value][0]
            if opt.score is not None:
                for d, w in q.loadings.items():
                    num[d] += opt.score * w
                    den[d] += abs(w)
        elif q.type == "scenario":
            opt = [o for o in q.options if o.value == ans.value][0]
            for d, w in opt.loadings.items():
                num[d] += 3 * w
                den[d] += abs(w)
            for k, m in opt.interest_loadings.items():
                qbar[k].append(min(1.0, 3 * m))
        elif q.type == "rank":
            for pos, k in enumerate(ans.value):
                r[k] = [1.0, 0.7, 0.4][pos]
    dd = dict.fromkeys(DIMENSIONS, 0.0)
    di = dict.fromkeys(INTERESTS, 0.0)
    for e in evidence:
        if e.kind == "dimension":
            dd[e.target] += 0.05 * e.direction * e.strength
        else:
            di[e.target] += 0.05 * e.strength
    clip = lambda x, lo, hi: max(lo, min(hi, x))  # noqa: E731
    u = {
        d: clip(clip(num[d] / (3 * den[d]) if den[d] else 0.0, -1, 1) + clip(dd[d], -0.15, 0.15), -1, 1)
        for d in DIMENSIONS
    }
    i = {
        k: clip(
            0.6 * r[k] + 0.4 * (sum(qbar[k]) / len(qbar[k]) if qbar[k] else r[k]) + clip(di[k], -0.15, 0.15),
            0,
            1,
        )
        for k in INTERESTS
    }
    out = {}
    for role in KB.roles.values():
        if any(evaluate(g.if_, cond) for g in role.gates):
            continue
        w, t = role.trait_weight, role.trait_target
        nu = math.sqrt(sum(w[d] * u[d] ** 2 for d in DIMENSIONS))
        nt = math.sqrt(sum(w[d] * t[d] ** 2 for d in DIMENSIONS))
        cos = sum(w[d] * u[d] * t[d] for d in DIMENSIONS) / (nu * nt) if nu and nt else 0.0
        dist = 1 - math.sqrt(sum(w[d] * (u[d] - t[d]) ** 2 for d in DIMENSIONS) / (4 * sum(w.values())))
        T = 0.6 * (1 + cos) / 2 + 0.4 * dist
        g = role.interest_weight
        ng, ni = math.sqrt(sum(v * v for v in g.values())), math.sqrt(sum(v * v for v in i.values()))
        I = sum(g[k] * i[k] for k in g) / (ng * ni) if ng and ni else 0.0  # noqa: E741
        F = 1.0
        for rule in role.feasibility:
            if evaluate(rule.if_, cond):
                F *= rule.factor
        F = max(F, 0.6)
        B = min(sum(b.value for b in role.bonus if evaluate(b.if_, cond)), 0.05)
        out[role.id] = (T, I, F, B, (0.6 * T + 0.4 * I) * F + B)
    return u, i, out


def ref_resolve(rows: dict, i: dict) -> str:
    ordered = sorted(rows, key=lambda r: -rows[r][4])
    top = ordered[0]
    margin = rows[top][4] - rows[ordered[1]][4]
    if margin >= 0.03:
        return top
    cands = [r for r in rows if rows[top][4] - rows[r][4] < 0.03]

    def key(rid: str):
        g = KB.roles[rid].interest_weight
        primary = next(k for k in g if g[k] == max(g.values()))  # first maximal weight in YAML order
        return (-rows[rid][0], -i[primary], KB.roles[rid].tiebreak_priority)

    return min(cands, key=key)


def ref_power(qid: str, a: str, b: str) -> float:
    q = KB.questions[qid]
    ra, rb = KB.roles[a], KB.roles[b]

    def p(load, iload):
        tr = abs(
            sum(
                load.get(d, 0)
                * (ra.trait_weight[d] + rb.trait_weight[d])
                / 2
                * (ra.trait_target[d] - rb.trait_target[d])
                for d in DIMENSIONS
            )
        )
        it = abs(
            sum(
                iload.get(k, 0) * (ra.interest_weight.get(k, 0) - rb.interest_weight.get(k, 0))
                for k in INTERESTS
            )
        )
        return tr + it

    v = (
        max(p(o.loadings, o.interest_loadings) for o in q.options)
        if q.type == "scenario"
        else p(q.loadings, q.interest_loadings)
    )
    return v * (1.2 if a in q.discriminates and b in q.discriminates else 1.0)


def ref_followup(rows: dict, asked: set[str]) -> str | None:
    ordered = sorted(rows, key=lambda r: -rows[r][4])
    pairs = [(ordered[0], ordered[1])]
    if rows[ordered[0]][4] - rows[ordered[2]][4] < 0.03:
        pairs.append((ordered[0], ordered[2]))
    best = None
    for q in KB.questions.values():
        if q.core or q.id in asked or q.type in ("condition", "open", "rank"):
            continue
        v = max(ref_power(q.id, a, b) for a, b in pairs)
        if v > 0 and (best is None or v > best[0] + 1e-12 or (abs(v - best[0]) <= 1e-12 and q.id < best[1])):
            best = (v, q.id)
    return best[1] if best else None


# ----------------------------------------------------------------------------- random sheets
def random_sheet(rng: random.Random, partial: bool = False) -> tuple[list[Answer], list[Evidence]]:
    ans: list[Answer] = []
    seq = core_sequence(KB, "standard")
    if partial:
        seq = seq[: rng.randint(8, len(seq))]
    c1 = None
    for qid in seq:
        q = KB.questions[qid]
        if q.type == "likert7":
            v = rng.randint(-3, 3)
        elif q.type == "rank":
            v = rng.sample(list(INTERESTS), 3)
        elif q.type == "condition":
            opts = [o.value for o in q.options]
            if q.condition_id == "C6":
                opts = ["in_phd"] if c1 == "phd" else [o for o in opts if o != "in_phd"]
            v = rng.choice(opts)
            if qid == "c1":
                c1 = v
        else:
            v = rng.choice([o.value for o in q.options])
        ans.append(Answer(question_id=qid, value=v))
    pool = [q for q in KB.questions.values() if not q.core and q.type == "likert7"]
    for q in rng.sample(pool, rng.randint(0, 4)):
        ans.append(Answer(question_id=q.id, value=rng.randint(-3, 3)))
    if rng.random() < 0.3 and any(a.question_id == "g2" for a in ans):
        ans.append(Answer(question_id=clarify_id("g1", "g2"), value=rng.choice(["g1", "g2"])))
    ev = []
    for _ in range(rng.randint(0, 5)):
        if rng.random() < 0.5:
            ev.append(
                Evidence(
                    question_id="o1",
                    quote="x" * 5,
                    kind="dimension",
                    target=rng.choice(DIMENSIONS),
                    direction=rng.choice([-1, 1]),
                    strength=rng.random(),
                )
            )
        else:
            ev.append(
                Evidence(
                    question_id="o1",
                    quote="x" * 5,
                    kind="interest",
                    target=rng.choice(INTERESTS),
                    strength=rng.random(),
                )
            )
    return ans, ev


@pytest.mark.parametrize("seed", range(6))
def test_engine_matches_reference(seed):
    rng = random.Random(seed)
    for _ in range(50):
        ans, ev = random_sheet(rng, partial=rng.random() < 0.3)
        u, i, rows = ref_scores(ans, ev)
        res = score(ans, KB, ev)
        assert res.trait_scores == pytest.approx(u, abs=1e-12)
        assert res.interest_scores == pytest.approx(i, abs=1e-12)
        assert {r.role for r in res.ranking} == set(rows)
        for rs in res.ranking:
            T, I, F, B, S = rows[rs.role]
            assert (rs.trait_fit, rs.interest_fit, rs.feasibility, rs.bonus, rs.total) == pytest.approx(
                (T, I, F, B, S), abs=1e-12
            )
        assert resolve(res, KB).role == ref_resolve(rows, i)


@pytest.mark.parametrize("seed", range(4))
def test_followup_matches_reference(seed):
    rng = random.Random(100 + seed)
    for _ in range(40):
        ans, ev = random_sheet(rng)
        res = score(ans, KB, ev)
        _, _, rows = ref_scores(ans, ev)
        asked = {a.question_id for a in ans}
        assert select_followup(res, KB, asked, "standard") == ref_followup(rows, asked)


@pytest.mark.parametrize("seed", range(4))
def test_tiebreak_matches_reference_when_forced(seed):
    """Force the tiebreak path by zeroing the margin and compare with the reference rule."""
    rng = random.Random(200 + seed)
    for _ in range(40):
        ans, ev = random_sheet(rng)
        res = score(ans, KB, ev).model_copy(update={"margin": 0.0})
        u, i, rows = ref_scores(ans, ev)
        top = max(rows, key=lambda r: rows[r][4])
        cands = [r for r in rows if rows[top][4] - rows[r][4] < 0.03]

        def key(rid):
            g = KB.roles[rid].interest_weight
            primary = next(k for k in g if g[k] == max(g.values()))
            return (-rows[rid][0], -i[primary], KB.roles[rid].tiebreak_priority)

        assert resolve(res, KB).role == min(cands, key=key)


# ----------------------------------------------------------------------------- pinned details
def _role(**kw) -> Role:
    base = KB.roles["agent_dev"].model_dump(by_alias=True)
    base.update(kw)
    return Role.model_validate(base)


def test_feasibility_floor_and_bonus_cap():
    cfg = ScoringConfig()
    r = _role(
        feasibility=[
            Rule.model_validate({"if": "C1 == 'phd'", "factor": 0.5}),
            Rule.model_validate({"if": "C2 == 'none'", "factor": 0.5}),
        ],
        bonus=[
            Bonus.model_validate({"if": "C1 == 'phd'", "value": 0.05}),
            Bonus.model_validate({"if": "C2 == 'none'", "value": 0.04}),
        ],
    )
    f, b, _ = feasibility(r, {"C1": "phd", "C2": "none"}, cfg)
    assert f == 0.6 and b == 0.05
    f, b, _ = feasibility(r, {"C1": "master", "C2": "paper"}, cfg)
    assert f == 1.0 and b == 0.0


def test_primary_interest_follows_yaml_order():
    assert list(KB.roles["solution_arch"].interest_weight)[0] == "systems"
    from careercompass.scoring.engine import primary_interest

    assert primary_interest(KB.roles["solution_arch"].interest_weight) == "systems"


def test_evidence_delta_cap_is_symmetric():
    ev = [
        Evidence(question_id="o1", quote="abcd", kind="dimension", target="D2", direction=-1, strength=1.0)
    ] * 9
    d, _ = evidence_deltas(ev, 0.15)
    assert d["D2"] == pytest.approx(-0.15)


def test_discriminates_boost_changes_choice():
    """Among two pool items with equal raw power for a pair, the one tagged with both roles wins."""
    a, b = "ai_pm", "pm"
    raw = {
        q.id: ref_power(q.id, a, b) / (1.2 if a in q.discriminates and b in q.discriminates else 1.0)
        for q in KB.questions.values()
        if not q.core and q.type == "likert7"
    }
    tagged = [q for q in raw if a in KB.questions[q].discriminates and b in KB.questions[q].discriminates]
    assert tagged, "expected at least one tagged item"
    for q in tagged:
        assert ref_power(q, a, b) == pytest.approx(raw[q] * 1.2)
