"""HTTP API tests (AGENTS.md B12.4) -- offline, isolated SQLite file per test."""

from __future__ import annotations

import random

import pytest
from fastapi.testclient import TestClient

from careerquest.kb.loader import default_kb
from careerquest.scoring.simulate import random_policy
from careerquest.scoring.types import Answer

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
    assert "event: chunk" in body and "event: done" in body and "转职宣言" in body
    # cached on second read
    with client.stream("GET", f"/api/sessions/{sid}/report") as r:
        assert "转职宣言" in "".join(r.iter_text())
    png = client.get(f"/api/sessions/{sid}/poster.png")
    assert (
        png.status_code == 200
        and png.headers["content-type"] == "image/png"
        and png.content[:4] == b"\x89PNG"
    )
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
        == 400
    )
    assert client.post(f"/api/sessions/{sid}/back").status_code == 409


def test_rate_limit(client):
    limit = KB.config.budget.rate_limit_per_ip_per_hour
    codes = [client.post("/api/sessions", json={}).status_code for _ in range(limit + 1)]
    assert codes[:limit] == [200] * limit and codes[-1] == 429


def test_classes_and_assets(client):
    r = client.get("/api/classes").json()
    assert len(r["classes"]) == 22 and set(r["tracks"]) == set("ABCDEF")
    assert client.get("/assets/ip/").status_code in (200, 404)  # directory listing not required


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
