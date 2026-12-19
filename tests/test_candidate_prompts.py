from careercompass.graph.nodes.llm_tasks import parse_open_answer
from careercompass.graph.session import render_candidate_report
from careercompass.graph.state import SessionState
from careercompass.kb.loader import default_kb
from careercompass.llm.fake import FakeLLM


def test_parser_v2_drops_conflicts_and_unsupported_quotes(monkeypatch):
    monkeypatch.setenv("CAREERCOMPASS_OPEN_PARSER_VERSION", "v2")
    kb = default_kb()
    text = "想做调度器和存储，也想完善网页交互。喜欢排查性能瓶颈和阅读调度日志。"
    fake = FakeLLM(
        {
            "open_parser": lambda *_: {
                "evidence": [
                    dict(quote="想做调度器和存储", dimension="D4", direction=-1, strength=0.9),
                    dict(quote="想完善网页交互", dimension="D4", direction=1, strength=0.8),
                    dict(quote="排查性能瓶颈", dimension="D3", direction=-1, strength=0.9),
                    dict(quote="阅读调度日志", dimension="D3", direction=-1, strength=0.8),
                    dict(quote="不存在的经历", dimension="D3", direction=1, strength=1),
                ]
            }
        }
    )
    state = SessionState(session_id="test", mode="deep", requested_mode="deep", llm_enabled=True)
    parse_open_answer(state, kb, fake, kb.questions["o1"], text)
    assert [(e.target, e.direction, e.quote) for e in state.evidence] == [
        ("D3", -1, "排查性能瓶颈"),
    ]


def test_candidate_report_fills_facts_and_refuses_extra_sections():
    facts = dict(
        role_name="系统工程",
        gene_code="ABC",
        structured_evidence=["有效答题证据"],
        weak_dims="先了解实际工作",
        thresholds=["真实门槛"],
        updated_at="2026-12-18",
    )
    suggestions = "## 需要的核心能力\n练习调试\n\n## 30 天行动计划\n完成一个练习"
    result = render_candidate_report(suggestions, facts)
    assert result is not None
    assert "有效答题证据" in result and "真实门槛" in result and "ABC" in result
    assert render_candidate_report(suggestions + "\n## 门槛提示\n虚构门槛", facts) is None


def test_open_d4_supplement_only_adds_missing_valid_evidence(monkeypatch):
    monkeypatch.setenv("CAREERCOMPASS_OPEN_PARSER_VERSION", "v1")
    monkeypatch.setenv("CAREERCOMPASS_D4_SUPPLEMENT", "1")
    kb = default_kb()
    text = "我最喜欢在调试调度器时追踪锁等待的原因，也喜欢记录实验结果。"
    baseline = {"evidence": [dict(quote="追踪锁等待的原因", dimension="D3", direction=-1, strength=0.7)]}
    d4 = dict(quote="我最喜欢在调试调度器时追踪锁等待的原因", dimension="D4", direction=-1, strength=0.8)
    for extra, expected in (({}, ["D3", "D4"]), ({"flags": ["injection_attempt"]}, ["D3"])):
        fake = FakeLLM(
            {
                "open_parser": lambda *_: baseline,
                "open_d4": lambda *_: {"evidence": [d4], **extra},
            }
        )
        state = SessionState(session_id="test", mode="deep", requested_mode="deep", llm_enabled=True)
        parse_open_answer(state, kb, fake, kb.questions["o1"], text)
        assert [e.target for e in state.evidence] == expected
        assert state.usage.calls == 2
    fake = FakeLLM({"open_parser": lambda *_: {"evidence": [d4]}})
    state = SessionState(session_id="test", mode="deep", requested_mode="deep", llm_enabled=True)
    parse_open_answer(state, kb, fake, kb.questions["o1"], text)
    assert [e.target for e in state.evidence] == ["D4"]
    assert state.usage.calls == 1


def test_selected_report_accepts_only_known_indices():
    from careercompass.graph.session import render_selected_report
    from careercompass.llm.schemas import ReportSelection

    facts = dict(
        role_name="系统工程",
        gene_code="ABC",
        structured_evidence=["有效答题证据"],
        weak_dims="先了解实际工作",
        thresholds=["真实门槛"],
        updated_at="2026-12-18",
        skill_options=["日志分析", "协作"],
        action_options=["完成一次本地练习", "做一次代码复盘"],
        stage_action="整理近期的实践记录",
    )
    result = render_selected_report(ReportSelection(skill_ids=[2], action_ids=[1, 2]), facts)
    assert result is not None
    assert "协作" in result and "日志分析" not in result
    assert "第 21–30 天：做一次代码复盘" in result
    assert render_selected_report(ReportSelection(skill_ids=[0], action_ids=[1]), facts) is None
    assert render_selected_report(ReportSelection(skill_ids=[1], action_ids=[1, 1]), facts) is None


def test_d35_review_replaces_supported_directions_and_leaves_other_evidence(monkeypatch):
    monkeypatch.setenv("CAREERCOMPASS_OPEN_PARSER_VERSION", "v1")
    monkeypatch.setenv("CAREERCOMPASS_D35_REVIEW", "1")
    kb = default_kb()
    text = "我最享受帮助两组解释对方的需求并达成共识，也想同时学习设计与交付。"
    quote = "帮助两组解释对方的需求并达成共识"
    baseline = [
        dict(quote=quote, dimension="D3", direction=-1, strength=0.8),
        dict(quote="同时学习设计与交付", dimension="D2", direction=1, strength=0.8),
    ]
    reviewed = [
        dict(quote=quote, dimension="D3", direction=1, strength=0.8),
        dict(quote="同时学习设计与交付", dimension="D5", direction=1, strength=0.8),
        dict(quote="这段引文不存在", dimension="D5", direction=-1, strength=0.9),
    ]
    fake = FakeLLM(
        {"open_parser": lambda *_: {"evidence": baseline}, "open_d35": lambda *_: {"evidence": reviewed}}
    )
    state = SessionState(session_id="test", mode="deep", requested_mode="deep", llm_enabled=True)
    parse_open_answer(state, kb, fake, kb.questions["o1"], text)
    assert {e.target: e.direction for e in state.evidence} == {"D2": 1, "D3": 1, "D5": 1}
    assert state.usage.calls == 2
