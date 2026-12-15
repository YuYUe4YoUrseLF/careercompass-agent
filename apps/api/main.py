"""HTTP API (AGENTS.md B12.4). Run: ``uvicorn apps.api.main:app`` (single process; see DECISIONS.md)."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StrictInt, StrictStr
from sse_starlette.sse import EventSourceResponse

from careercompass import __version__, store
from careercompass.graph.session import (
    REPORT_RESET,
    AnswerError,
    Runtime,
    art_url,
    compose_report_text,
    event,
    go_back,
    new_session,
    result_payload,
    submit,
)
from careercompass.graph.state import Mode
from careercompass.kb.loader import default_kb
from careercompass.kb.schema import TRACKS
from careercompass.llm.client import client_for
from careercompass.render.poster import font_path, poster_repo_url, render_poster

load_dotenv()
log = logging.getLogger("careercompass.api")
ROOT = Path(__file__).resolve().parents[2]
KB = default_kb()
MAX_BODY_BYTES = 16 * 1024


def _runtime() -> Runtime:
    return Runtime(kb=KB, llm=client_for(KB), compose_report=False)


RT = _runtime()
app = FastAPI(title="CareerCompass API", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip() for o in os.getenv("WEB_ORIGINS", "http://localhost:3000").split(",") if o.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)
(ROOT / "assets").mkdir(exist_ok=True)
app.mount("/assets", StaticFiles(directory=ROOT / "assets", check_dir=False), name="assets")

if font_path() is None:
    log.warning(
        "No CJK font found: poster text will not render. Install fonts-noto-cjk or set CAREERCOMPASS_FONT."
    )
if poster_repo_url() is None:
    log.warning("PUBLIC_REPO_URL is not set: posters will be generated without a QR code.")


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
        return JSONResponse({"detail": "请求内容过大"}, status_code=413)
    return await call_next(request)


# ----------------------------------------------------------------------------- rate limit
_HITS: dict[str, deque[float]] = defaultdict(deque)
_HITS_LOCK = threading.Lock()


def _rate_limit(request: Request) -> None:
    """Per client IP, counts session creations only (B14). In-memory, so per process."""
    # CAREERCOMPASS_RATE_LIMIT overrides config.yaml (e.g. for end-to-end tests that start many sessions)
    limit = int(os.getenv("CAREERCOMPASS_RATE_LIMIT") or KB.config.budget.rate_limit_per_ip_per_hour)
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    with _HITS_LOCK:
        for k in [k for k, q in _HITS.items() if not q or now - q[-1] > 3600]:
            del _HITS[k]  # keep the table small
        q = _HITS[ip]
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= limit:
            retry = int(3600 - (now - q[0])) + 1
            raise HTTPException(
                429, f"每小时最多开始 {limit} 次测评，请稍后再试", headers={"Retry-After": str(retry)}
            )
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
        raise HTTPException(404, NOT_FOUND)
    return s


NOT_FOUND = "找不到这次测评：它可能已被删除，或链接有误。"
FINISHED = "这次测评已经完成，请查看结果页。"
NOT_FINISHED = "这次测评还没有完成，请先答完所有题目。"


def _answer_error(e: Exception) -> str:
    """User-facing (Chinese) message for a rejected answer; the English detail stays in the server log."""
    msg = str(e)
    if msg.startswith("expected an answer to"):
        return "这道题已经不是当前题目（可能在另一个页面答过了），请刷新到当前题目。"
    if "already finished" in msg:
        return FINISHED
    return "这个回答的格式不对，请重新作答。（" + _short(msg, 120) + "）"


def _short(msg: str, limit: int = 200) -> str:
    return msg if len(msg) <= limit else msg[:limit] + "…"


# ----------------------------------------------------------------------------- routes
@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "llm_enabled": RT.llm is not None,
        "model": getattr(RT.llm, "model", None),
        "poster_font": font_path() is not None,
        "poster_qr": poster_repo_url() is not None,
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
    with store.session_lock(session_id):
        s = _load(session_id)
        if s.done:
            raise HTTPException(409, FINISHED)
        try:
            s = submit(s, body.question_id, body.value, RT)
        except AnswerError as e:
            raise HTTPException(400, _answer_error(e)) from e
        if not store.update_existing(s):
            raise HTTPException(404, NOT_FOUND)
    return {"session_id": s.session_id, "event": event(s, RT)}


@app.post("/api/sessions/{session_id}/back")
def back(session_id: str) -> dict:
    with store.session_lock(session_id):
        s = _load(session_id)
        if s.done:
            raise HTTPException(409, FINISHED)
        s = go_back(s, RT)
        if not store.update_existing(s):
            raise HTTPException(404, NOT_FOUND)
    return {"session_id": s.session_id, "event": event(s, RT)}


@app.get("/api/sessions/{session_id}/result")
def result(session_id: str) -> dict:
    s = _load(session_id)
    if not s.done:
        raise HTTPException(409, NOT_FINISHED)
    return result_payload(s, RT)


@app.get("/api/sessions/{session_id}/report")
def report(session_id: str) -> EventSourceResponse:
    if not _load(session_id).done:
        raise HTTPException(409, NOT_FINISHED)

    def gen():
        # one report generation per session at a time: a second request waits, then reads the cache,
        # so concurrent requests can never multiply LLM spending
        with store.session_lock(session_id):
            s = store.load(session_id)
            if s is None:
                yield {"event": "error", "data": json.dumps({"message": NOT_FOUND})}
                return
            if s.report_md:
                text = s.report_md
                for i in range(0, len(text), 80):
                    yield {
                        "event": "chunk",
                        "data": json.dumps({"text": text[i : i + 80]}, ensure_ascii=False),
                    }
            else:
                parts: list[str] = []
                for piece in compose_report_text(s, RT):
                    if piece == REPORT_RESET:
                        parts.clear()
                        yield {"event": "reset", "data": "{}"}
                        continue
                    parts.append(piece)
                    yield {"event": "chunk", "data": json.dumps({"text": piece}, ensure_ascii=False)}
                s.report_md = "".join(parts)
                store.update_existing(s)  # never resurrects a session deleted meanwhile
        yield {"event": "done", "data": json.dumps({"usage": s.usage.model_dump()})}

    return EventSourceResponse(gen())


@app.get("/api/sessions/{session_id}/poster.png")
def poster(session_id: str, download: bool = False) -> Response:
    s = _load(session_id)
    if not s.done:
        raise HTTPException(409, NOT_FINISHED)
    png = render_poster(result_payload(s, RT))
    return Response(
        png,
        media_type="image/png",
        headers={
            "Content-Disposition": f"{'attachment' if download else 'inline'}; "
            f'filename="careercompass-{s.result_role}.png"'
        },
    )


@app.delete("/api/sessions/{session_id}")
def delete(session_id: str) -> dict:
    with store.session_lock(session_id):
        if not store.delete(session_id):
            raise HTTPException(404, NOT_FOUND)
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
                    "art": art_url(ip.id),
                },
            }
        )
    return {"tracks": TRACKS, "classes": out}
