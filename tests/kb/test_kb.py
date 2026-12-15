import pytest

from careerquest.kb.expr import ExprError, compile_expr, evaluate
from careerquest.kb.loader import default_kb
from careerquest.kb.schema import DIMENSIONS, INTERESTS, Question
from careerquest.kb.validate import validate


@pytest.fixture(scope="module")
def kb():
    return default_kb()


def test_validate_passes(kb):
    rep = validate(kb)
    assert rep.ok, rep.errors


def test_counts(kb):
    assert len(kb.roles) == 22
    assert len(kb.ips) == 23
    assert len([q for q in kb.questions.values() if q.core]) == 32
    assert len([q for q in kb.questions.values() if not q.core]) >= 48


def test_spec_parameters_match(kb):
    # spot-check values copied from AGENTS.md B5
    r = kb.roles["industry_researcher"]
    assert r.trait_target == {"D1": 0.2, "D2": -0.6, "D3": -0.3, "D4": -0.1, "D5": -0.6, "D6": 0.4}
    assert r.trait_weight["D2"] == 1.4 and r.trait_weight["D5"] == 1.4 and r.trait_weight["D1"] == 1.0
    assert kb.roles["gamedev"].interest_weight == {"game": 1.0, "product_web": 0.5}
    assert kb.roles["security"].interest_weight == {"security": 1.0, "systems": 0.5}
    assert [g.if_ for g in kb.roles["faculty_postdoc"].gates] == ["C1 != 'phd'"]
    assert kb.config.scoring.alpha == 0.6 and kb.config.scoring.beta == 0.6


def test_role_order_is_tiebreak_priority(kb):
    prios = [kb.roles[r].tiebreak_priority for r in kb.role_order]
    assert prios == sorted(prios) == list(range(1, 23))


def test_core_question_texts_are_verbatim(kb):
    q = kb.questions["l1"]
    assert q.statement == "一个方法突然有效了，我更想先弄懂为什么，而不是马上用起来。"
    assert q.reverse is True and q.loadings == {"D2": 1.0}
    s2 = kb.questions["s2"]
    assert [o.label for o in s2.options][2] == "备考一场重要考试，换一个稳定的未来"
    assert s2.options[2].loadings == {"D1": -0.8, "D6": -0.3}
    assert s2.options[2].interest_loadings == {"public": 0.2}


def test_quick_mode_core_set(kb):
    quick_core = {q.id for q in kb.questions.values() if q.core and "quick" in q.modes}
    assert quick_core == {
        "c1",
        "c2",
        "c3",
        "c4",
        "c5",
        "c6",
        "c7",
        "c8",
        "g1",
        "g4",
        "l1",
        "l4",
        "t2",
        "f1",
        "f4",
    }


def test_open_questions_deep_only(kb):
    for qid in ("o1", "o2"):
        assert kb.questions[qid].modes == ["deep"]


def test_ip_image_prompt(kb):
    p = kb.ips["octo"].image_prompt()
    assert "purple octopus" in p and "#F5F1EA" in p and "no text" in p


@pytest.mark.parametrize(
    "src,env,expected",
    [
        ("C1 == 'phd'", {"C1": "phd"}, True),
        ("C1 != 'phd'", {"C1": "master"}, True),
        ("C6 in ('never', 'in_phd') or C1 == 'phd'", {"C6": "hesitant", "C1": "master"}, False),
        ("C6 in ('never', 'in_phd') or C1 == 'phd'", {"C6": "never", "C1": "master"}, True),
        ("C2 == 'none' and C3 in ('none', 'personal')", {"C2": "none", "C3": "personal"}, True),
        ("not C5 == 'never'", {"C5": "maybe"}, True),
        ("C5 == 'never'", {}, False),
    ],
)
def test_expr_evaluate(src, env, expected):
    assert evaluate(src, env) is expected


@pytest.mark.parametrize(
    "src",
    [
        "__import__('os')",
        "C1.upper() == 'X'",
        "C9 == 'a'",
        "C1 == 1",
        "C1 < 'b'",
        "[x for x in C1]",
        "lambda: 1",
    ],
)
def test_expr_rejects_unsafe(src):
    with pytest.raises(ExprError):
        compile_expr(src)


def test_schema_rejects_bad_question():
    with pytest.raises(ValueError):
        Question.model_validate(
            {
                "id": "x",
                "chapter": "guild",
                "type": "likert7",
                "flavor": "",
                "statement": "s",
                "loadings": {"D9": 1},
            }
        )
    with pytest.raises(ValueError):
        Question.model_validate(
            {
                "id": "x",
                "chapter": "forge",
                "type": "rank",
                "flavor": "",
                "statement": "s",
                "options": [{"value": "ai", "label": "a"}],
            }
        )


def test_constants():
    assert len(DIMENSIONS) == 6 and len(INTERESTS) == 9
