"""HTTP API (AGENTS.md B12.4). Run: ``uvicorn apps.api.main:app`` (single process; see DECISIONS.md)."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StrictInt, StrictStr
from sse_starlette.sse import EventSourceResponse

from careercompass import __version__, store
from careercompass.graph.session import (
    FINISHED,
    NOT_FINISHED,
    NOT_FOUND,
    REPORT_RESET,
    AnswerError,
    Runtime,
    answer_error_message,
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
from careercompass.llm import budget
from careercompass.llm.client import client_for
from careercompass.render.poster import font_path, poster_repo_url, render_poster

load_dotenv()
log = logging.getLogger("careercompass.api")
ROOT = Path(__file__).resolve().parents[2]
KB = default_kb()
MAX_BODY_BYTES = 16 * 1024


def _runtime() -> Runtime:
    demo = os.getenv("CAREERCOMPASS_DEMO") == "1"
    if demo:
        KB.config.budget.daily_usd = min(0.10, KB.config.budget.daily_usd)
    return Runtime(kb=KB, llm=client_for(KB), deep_only=demo)


RT = _runtime()


def _demo_owner(request: Request) -> None:
    sid = request.path_params.get("session_id")
    if sid is None or os.getenv("CAREERCOMPASS_DEMO") != "1":
        return
    token = request.cookies.get("cc_owner")
    if not token or hashlib.sha256(token.encode()).hexdigest() != sid:
        raise HTTPException(404, NOT_FOUND)


app = FastAPI(title="CareerCompass API", version=__version__, dependencies=[Depends(_demo_owner)])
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
    response = await call_next(request)
    if request.url.path.startswith("/api/sessions"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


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


def _answer_error(e: Exception) -> str:
    """User-facing (Chinese) message for a rejected answer; the English detail stays in the server log."""
    log.info("rejected answer: %s", _short(str(e)))
    return answer_error_message(e)


def _short(msg: str, limit: int = 200) -> str:
    return msg if len(msg) <= limit else msg[:limit] + "…"


# ----------------------------------------------------------------------------- routes
def deep_available() -> bool:
    return RT.llm is not None and budget.allowed(0, KB.config.budget)[0] and budget.demo_quota()


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "llm_enabled": RT.llm is not None,
        "deep_available": deep_available() if RT.deep_only else RT.llm is not None,
        "model": getattr(RT.llm, "model", None),
        "poster_font": font_path() is not None,
        "poster_qr": poster_repo_url() is not None,
    }


@app.post("/api/sessions")
def create_session(body: CreateSession, request: Request, response: Response) -> dict:
    if os.getenv("CAREERCOMPASS_DEMO") == "1" and body.mode == "deep":
        if RT.llm is None:
            raise HTTPException(403, "深度版暂未开放，请选择标准版。")
        if not deep_available():
            raise HTTPException(429, "深度版今日额度已用完，请选择标准版。")
    _rate_limit(request)
    if os.getenv("CAREERCOMPASS_DEMO") == "1":
        token = secrets.token_urlsafe(32)
        sid = hashlib.sha256(token.encode()).hexdigest()
        response.set_cookie(
            "cc_owner", token, path=f"/api/sessions/{sid}", httponly=True, secure=True, samesite="lax"
        )
        s = new_session(body.mode, RT, session_id=sid)
    else:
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
                    "main_color": ip.main_color,
                    "accent_color": ip.accent_color,
                    "art": art_url(ip.id),
                },
            }
        )
    return {"tracks": TRACKS, "classes": out}
