"""HTTP API (AGENTS.md B12.4). Run: ``uvicorn apps.api.main:app --reload``."""

from __future__ import annotations

import json
import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StrictInt, StrictStr
from sse_starlette.sse import EventSourceResponse

from careerquest import __version__, store
from careerquest.graph.session import (
    AnswerError,
    Runtime,
    compose_report_text,
    event,
    go_back,
    new_session,
    result_payload,
    submit,
)
from careerquest.graph.state import Mode
from careerquest.kb.loader import default_kb
from careerquest.kb.schema import TRACKS
from careerquest.llm.client import client_from_env
from careerquest.render.poster import render_poster

load_dotenv()
ROOT = Path(__file__).resolve().parents[2]
KB = default_kb()


def _runtime() -> Runtime:
    llm = client_from_env(KB.config.llm.timeout_s, KB.config.llm.max_retries)
    return Runtime(kb=KB, llm=llm, compose_report=False)


RT = _runtime()
app = FastAPI(title="CareerQuest API", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip() for o in os.getenv("WEB_ORIGINS", "http://localhost:3000").split(",") if o.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")

# ----------------------------------------------------------------------------- rate limit
_HITS: dict[str, deque[float]] = defaultdict(deque)
_HITS_LOCK = threading.Lock()


def _rate_limit(request: Request) -> None:
    limit = KB.config.budget.rate_limit_per_ip_per_hour
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    with _HITS_LOCK:
        q = _HITS[ip]
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, f"每小时最多开始 {limit} 次测评，请稍后再试")
        q.append(now)


# ----------------------------------------------------------------------------- models
class CreateSession(BaseModel):
    mode: Mode = "standard"


class AnswerIn(BaseModel):
    question_id: StrictStr
    value: StrictInt | StrictStr | list[StrictStr]


def _load(session_id: str):
    s = store.load(session_id)
    if s is None:
        raise HTTPException(404, "session not found")
    return s


# ----------------------------------------------------------------------------- routes
@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "llm_enabled": RT.llm is not None,
        "model": getattr(RT.llm, "model", None),
    }


@app.post("/api/sessions")
def create_session(body: CreateSession, request: Request) -> dict:
    _rate_limit(request)
    s = new_session(body.mode, RT)
    store.save(s)
    return {"session_id": s.session_id, "event": event(s, RT)}


@app.get("/api/sessions/{session_id}")
def current(session_id: str) -> dict:
    s = _load(session_id)
    return {"session_id": s.session_id, "event": event(s, RT)}


@app.post("/api/sessions/{session_id}/answers")
def answer(session_id: str, body: AnswerIn) -> dict:
    s = _load(session_id)
    try:
        s = submit(s, body.question_id, body.value, RT)
    except AnswerError as e:
        raise HTTPException(400, str(e)) from e
    store.save(s)
    return {"session_id": s.session_id, "event": event(s, RT)}


@app.post("/api/sessions/{session_id}/back")
def back(session_id: str) -> dict:
    s = _load(session_id)
    try:
        s = go_back(s, RT)
    except AnswerError as e:
        raise HTTPException(409, str(e)) from e
    store.save(s)
    return {"session_id": s.session_id, "event": event(s, RT)}


@app.get("/api/sessions/{session_id}/result")
def result(session_id: str) -> dict:
    s = _load(session_id)
    if not s.done:
        raise HTTPException(409, "session not finished")
    return result_payload(s, RT)


@app.get("/api/sessions/{session_id}/report")
def report(session_id: str) -> EventSourceResponse:
    s = _load(session_id)
    if not s.done:
        raise HTTPException(409, "session not finished")

    def gen():
        if s.report_md:
            text = s.report_md
            for i in range(0, len(text), 80):
                yield {"event": "chunk", "data": json.dumps({"text": text[i : i + 80]}, ensure_ascii=False)}
        else:
            parts: list[str] = []
            for piece in compose_report_text(s, RT):
                parts.append(piece)
                yield {"event": "chunk", "data": json.dumps({"text": piece}, ensure_ascii=False)}
            s.report_md = "".join(parts)
            store.save(s)
        yield {"event": "done", "data": json.dumps({"usage": s.usage.model_dump()})}

    return EventSourceResponse(gen())


@app.get("/api/sessions/{session_id}/poster.png")
def poster(session_id: str) -> Response:
    s = _load(session_id)
    if not s.done:
        raise HTTPException(409, "session not finished")
    png = render_poster(result_payload(s, RT))
    return Response(
        png,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="careerquest-{s.result_role}.png"'},
    )


@app.delete("/api/sessions/{session_id}")
def delete(session_id: str) -> dict:
    if not store.delete(session_id):
        raise HTTPException(404, "session not found")
    return {"deleted": True}


@app.get("/api/classes")
def classes() -> dict:
    out = []
    for r in KB.role_list():
        ip = KB.ips[r.ip]
        out.append(
            {
                "id": r.id,
                "name": r.name,
                "track": r.track,
                "track_name": r.track_name,
                "track_color": TRACKS[r.track]["color"],
                "subfields": r.subfields,
                "portrait": r.portrait,
                "knowledge": r.knowledge.model_dump(),
                "ip": {
                    "id": ip.id,
                    "name": ip.name,
                    "glyph": ip.glyph,
                    "catchphrase": ip.catchphrase,
                    "skills": ip.skills,
                    "main_color": ip.main_color,
                    "accent_color": ip.accent_color,
                },
            }
        )
    return {"tracks": TRACKS, "classes": out}
