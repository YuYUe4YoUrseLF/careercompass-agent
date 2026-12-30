"""HTTP API tests (AGENTS.md B12.4) -- offline, isolated SQLite file per test."""

from __future__ import annotations

import random

import pytest
from fastapi.testclient import TestClient

from careercompass.kb.loader import default_kb
from careercompass.scoring.simulate import random_policy
from careercompass.scoring.types import Answer

KB = default_kb()


@pytest.fixture()
def client(monkeypatch):
    import apps.api.main as m

    monkeypatch.setattr(m, "RT", m.Runtime(kb=KB, llm=None, compose_report=False))
    m._HITS.clear()
    return TestClient(m.app)


def _question(ev: dict) -> dict:
    return ev["payload"]["question"] if ev["type"] == "transition" else ev["payload"]


def finish(client, mode="standard", seed=0) -> tuple[str, dict]:
    r = client.post("/api/sessions", json={"mode": mode})
    assert r.status_code == 200, r.text
    sid, ev = r.json()["session_id"], r.json()["event"]
    pol = random_policy(random.Random(seed))
    answers: list[Answer] = []
    while ev["type"] != "result":
        q = _question(ev)
        val = pol(KB.questions.get(q["id"]), q["id"], answers)
        answers.append(Answer(question_id=q["id"], value=val))
        r = client.post(f"/api/sessions/{sid}/answers", json={"question_id": q["id"], "value": val})
        assert r.status_code == 200, r.text
        ev = r.json()["event"]
    return sid, ev


def test_health(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["llm_enabled"] is False


def test_full_flow_result_report_poster_delete(client):
    sid, ev = finish(client)
    p = ev["payload"]
    assert p["role"]["id"] in KB.roles and p["disclaimer"]
    assert client.get(f"/api/sessions/{sid}/result").json()["gene_code"] == p["gene_code"]
    with client.stream("GET", f"/api/sessions/{sid}/report") as r:
        body = "".join(r.iter_text())
    assert "event: chunk" in body and "event: done" in body and "你的方向" in body
    # cached on second read
    with client.stream("GET", f"/api/sessions/{sid}/report") as r:
        assert "你的方向" in "".join(r.iter_text())
    png = client.get(f"/api/sessions/{sid}/poster.png")
    assert (
        png.status_code == 200
        and png.headers["content-type"] == "image/png"
        and png.content[:4] == b"\x89PNG"
    )
    assert png.headers["content-disposition"].startswith("inline")
    dl = client.get(f"/api/sessions/{sid}/poster.png?download=1")
    assert dl.headers["content-disposition"].startswith("attachment")
    assert client.delete(f"/api/sessions/{sid}").json() == {"deleted": True}
    assert client.get(f"/api/sessions/{sid}").status_code == 404
    assert client.delete(f"/api/sessions/{sid}").status_code == 404


def test_result_payload_only_reveals_the_winner(client):
    _, ev = finish(client, seed=3)
    p = ev["payload"]
    other = [r.name for r in KB.roles.values() if r.id != p["role"]["id"]]
    text = str({k: v for k, v in p.items() if k not in ("trace",)})
    assert not any(n in text for n in other)


def test_back_and_resume(client):
    r = client.post("/api/sessions", json={"mode": "quick"}).json()
    sid = r["session_id"]
    client.post(f"/api/sessions/{sid}/answers", json={"question_id": "c1", "value": "master"})
    ev = client.post(f"/api/sessions/{sid}/back").json()["event"]
    assert _question(ev)["id"] == "c1"
    assert _question(client.get(f"/api/sessions/{sid}").json()["event"])["id"] == "c1"


@pytest.mark.parametrize(
    "body,status",
    [
        ({"question_id": "c2", "value": "none"}, 400),
        ({"question_id": "c1", "value": "nope"}, 400),
        ({"question_id": "c1", "value": True}, 422),
        ({"question_id": "c1"}, 422),
    ],
)
def test_bad_answers(client, body, status):
    sid = client.post("/api/sessions", json={}).json()["session_id"]
    assert client.post(f"/api/sessions/{sid}/answers", json=body).status_code == status


def test_not_finished_and_unknown(client):
    sid = client.post("/api/sessions", json={}).json()["session_id"]
    assert client.get(f"/api/sessions/{sid}/result").status_code == 409
    assert client.get(f"/api/sessions/{sid}/report").status_code == 409
    assert client.get(f"/api/sessions/{sid}/poster.png").status_code == 409
    assert client.get("/api/sessions/nope").status_code == 404
    assert client.post("/api/sessions", json={"mode": "expert"}).status_code == 422


def test_finished_session_rejects_answers(client):
    sid, _ = finish(client, mode="quick", seed=1)
    assert (
        client.post(f"/api/sessions/{sid}/answers", json={"question_id": "c1", "value": "phd"}).status_code
        == 409
    )
    assert client.post(f"/api/sessions/{sid}/back").status_code == 409


def test_rate_limit(client):
    limit = KB.config.budget.rate_limit_per_ip_per_hour
    codes = [client.post("/api/sessions", json={}).status_code for _ in range(limit + 1)]
    assert codes[:limit] == [200] * limit and codes[-1] == 429


def test_classes_and_assets(client):
    r = client.get("/api/classes").json()
    assert len(r["classes"]) == 22 and set(r["tracks"]) == set("ABCDEF")
    assert all("glyph" in c["ip"] and "art" in c["ip"] for c in r["classes"])
    assert client.get("/assets/ip/raw/.gitkeep").status_code == 200
    assert client.get("/assets/../careercompass/store.py").status_code == 404


def test_health_reports_poster_capabilities(client):
    h = client.get("/api/health").json()
    assert {"poster_font", "poster_qr"} <= set(h)


def test_body_size_limit(client):
    sid = client.post("/api/sessions", json={}).json()["session_id"]
    big = {"question_id": "c1", "value": "x" * 20000}
    assert client.post(f"/api/sessions/{sid}/answers", json=big).status_code == 413


def test_long_error_messages_are_truncated(client):
    sid = client.post("/api/sessions", json={}).json()["session_id"]
    r = client.post(f"/api/sessions/{sid}/answers", json={"question_id": "q" * 5000, "value": 1})
    assert r.status_code == 400 and len(r.json()["detail"]) < 300


def test_report_after_delete_does_not_resurrect(client):
    sid, _ = finish(client, seed=6)
    assert client.delete(f"/api/sessions/{sid}").status_code == 200
    from careercompass import store

    assert store.load(sid) is None


def test_concurrent_report_requests_spend_once(monkeypatch):
    import threading

    import apps.api.main as m
    from careercompass.llm.fake import FakeLLM

    body = (
        "## 你的方向\n"
        + "欢迎你，新同伴。" * 40
        + "\n## 为什么适合你\n- a\n## 需要的核心能力\n- b\n## 可能的挑战\n- c\n## 30 天行动计划\n1. d\n## 门槛提示\n- e"
    )
    llm = FakeLLM(
        {"narrator": lambda *a: {"transition": "", "flavors": {}}, "report": lambda *a: body},
        cost_per_call=0.0001,
    )
    monkeypatch.setattr(m, "RT", m.Runtime(kb=KB, llm=llm, compose_report=False))
    m._HITS.clear()
    c = TestClient(m.app)
    sid, _ = finish(c, seed=2)
    outs: list[str] = []

    def hit():
        with c.stream("GET", f"/api/sessions/{sid}/report") as r:
            outs.append("".join(r.iter_text()))

    ts = [threading.Thread(target=hit) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sum(1 for call in llm.calls if call[0] == "report") == 1
    assert all("你的方向" in o for o in outs)


def test_concurrent_answer_and_back_keep_consistent_state(client):
    import threading

    r = client.post("/api/sessions", json={"mode": "quick"}).json()
    sid = r["session_id"]
    client.post(f"/api/sessions/{sid}/answers", json={"question_id": "c1", "value": "master"})
    codes: list[int] = []

    def ans():
        codes.append(
            client.post(
                f"/api/sessions/{sid}/answers", json={"question_id": "c2", "value": "none"}
            ).status_code
        )

    def back():
        codes.append(client.post(f"/api/sessions/{sid}/back").status_code)

    ts = [threading.Thread(target=f) for f in (ans, back, ans, back)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    from careercompass import store

    s = store.load(sid)
    answered = [a.question_id for a in s.answers]
    expected_next = {0: "c1", 1: "c2", 2: "c3"}[len(answered)]
    assert s.pending.question_id == expected_next and 500 not in codes


@pytest.mark.slow
def test_mcp_smoke_script():
    import subprocess
    import sys

    out = subprocess.run(
        [sys.executable, "scripts/mcp_smoke.py", "--mode", "quick", "--seed", "4"],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert out.returncode == 0, out.stderr[-2000:]
    assert "MCP SMOKE OK" in out.stdout


def test_errors_are_chinese_and_poster_can_be_downloaded(client):
    r = client.get("/api/sessions/nope/result")
    assert r.status_code == 404 and "找不到" in r.json()["detail"]
    sid = client.post("/api/sessions", json={"mode": "quick"}).json()["session_id"]
    r = client.get(f"/api/sessions/{sid}/result")
    assert r.status_code == 409 and "还没有完成" in r.json()["detail"]
    r = client.post(f"/api/sessions/{sid}/answers", json={"question_id": "zzz", "value": 1})
    assert r.status_code == 400 and "不是当前题目" in r.json()["detail"]


def test_demo_browser_ownership(client, monkeypatch):
    monkeypatch.setenv("CAREERCOMPASS_DEMO", "1")
    owner = TestClient(client.app, base_url="https://testserver")
    stranger = TestClient(client.app, base_url="https://testserver")
    created = owner.post("/api/sessions", json={"mode": "standard"})
    path = "/api/sessions/" + created.json()["session_id"]
    assert "no-store" in created.headers["cache-control"]
    assert "HttpOnly" in created.headers["set-cookie"]
    assert owner.get(path).status_code == 200
    foreign = stranger.post("/api/sessions", json={"mode": "standard"})
    assert foreign.json()["session_id"] != created.json()["session_id"]
    for suffix in ("", "/result", "/report", "/poster.png"):
        assert stranger.get(path + suffix).status_code == 404
    assert stranger.post(path + "/back").status_code == 404
    assert stranger.post(path + "/answers", json={"question_id": "c1", "value": "master"}).status_code == 404
    assert stranger.delete(path).status_code == 404
    assert owner.delete(path).status_code == 200


def test_demo_only_enables_model_for_deep_mode(client, monkeypatch):
    import apps.api.main as m
    from careercompass.llm.fake import FakeLLM

    monkeypatch.setenv("CAREERCOMPASS_DEMO", "1")
    model = FakeLLM()
    monkeypatch.setattr(m, "RT", m.Runtime(kb=KB, llm=model, deep_only=True))
    for mode in ("quick", "standard", "deep"):
        created = client.post("/api/sessions", json={"mode": mode}).json()
        session = m.store.load(created["session_id"])
        assert session.llm_enabled == (mode == "deep")
    assert not model.calls
    monkeypatch.setattr(m.budget, "DEMO_DAILY_CALLS", 0)
    assert client.get("/api/health").json()["deep_available"] is False
    assert client.post("/api/sessions", json={"mode": "deep"}).status_code == 429
    assert client.post("/api/sessions", json={"mode": "standard"}).status_code == 200


def test_demo_attempts_are_atomic_and_capped(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from careercompass.llm import budget

    monkeypatch.setattr(budget, "DEMO_DAILY_CALLS", 4)
    with ThreadPoolExecutor(6) as pool:
        assert sum(pool.map(lambda _: budget.demo_quota("one", "open_parser"), range(6))) == 2
    assert budget.demo_quota("one", "report")
    assert not budget.demo_quota("one", "report_selection")
    assert budget.demo_quota("two", "open_parser")
    assert not budget.demo_quota("two", "report")
    assert not budget.demo_quota()


def test_demo_deepseek_transport(monkeypatch):
    from unittest.mock import MagicMock

    from careercompass.llm.client import client_from_env
    from careercompass.llm.schemas import OpenParseOut

    monkeypatch.setenv("CAREERCOMPASS_DEMO", "1")
    monkeypatch.setenv("LLM_API_KEY", "fake")
    monkeypatch.setenv("LLM_MODEL", "deepseek-flash")
    llm = client_from_env(max_retries=0)
    transport = MagicMock()
    llm._client = transport
    create = transport.chat.completions.create
    create.return_value.choices[0].message.content = '{"evidence":[],"interests":[],"flags":[]}'
    create.return_value.usage = None
    meta = {"session_id": "transport-test"}
    llm.complete_json("open_parser", "system", "answer", OpenParseOut, 0, 500, meta)
    create.return_value = []
    list(llm.stream_text("report", "system", "facts", 0, 1600, meta))
    assert create.call_count == 2
    for call in create.call_args_list:
        assert call.kwargs["extra_body"] == {"thinking": {"type": "disabled"}}
