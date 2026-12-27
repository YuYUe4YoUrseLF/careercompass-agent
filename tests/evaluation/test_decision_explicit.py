from careercompass.evaluation.followup_candidate import decision_selector
from careercompass.kb.loader import default_kb
from careercompass.llm.explicit import explicit_signals
from careercompass.scoring.engine import score


def test_explicit_boundaries():
    assert explicit_signals("我喜欢深入钻研。") == {"D5": (-1, "我喜欢深入钻研")}
    assert explicit_signals("我希望全栈发展。")["D5"][0] == 1
    assert explicit_signals("我喜欢用户访谈。")["D3"][0] == 1
    assert not explicit_signals("我不喜欢用户访谈。")
    assert not explicit_signals("我喜欢全栈开发。也想专精。")
    assert not explicit_signals("和同事一起工作。")


def test_decision_excludes_asked():
    kb = default_kb()
    choose = decision_selector(kb)
    result = score([], kb)
    first = choose(result, kb, set(), "standard")
    assert first and not kb.questions[first].core
    assert first == choose(result, kb, set(), "standard")
    assert first != choose(result, kb, {first}, "standard")
    assert choose(result, kb, set(kb.questions), "standard") is None
