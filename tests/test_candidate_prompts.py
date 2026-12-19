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
