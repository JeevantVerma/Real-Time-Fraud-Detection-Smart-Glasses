"""Phone gateway: sits between the glasses and the analysis server, and serves the wearer app.

  /app/*   wearer app interface (session, status, history, live stream)
  /edge/*  glasses interface (X-Device-Token required)
  /        the built wearer app (APP_DIST), index.html for unknown paths

Privacy: images and audio are held in memory only for the length of one request
and forwarded to the server; they are never written to disk or logged. The
session (including the caller's number and link) lives in memory only and is
never logged.
"""

import asyncio
import hmac
import json
import logging
import time
import uuid
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, File, Form, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.formparsers import MultiPartParser

import events
from config import Settings
from server_client import ServerClient, ServerError, ServerUnreachable

log = logging.getLogger("gateway")

HISTORY_SIZE = 50
STATUS_POLL_SECONDS = 5.0
GLASSES_TIMEOUT_SECONDS = 30.0
MAX_CYCLE_BYTES = 8 * 1024 * 1024  # one cycle: a few-second WAV plus two VGA JPEGs is far below this
# The glasses wait 20 s for an answer (firmware/src/gateway.cpp). Whatever the server
# does, answer within this budget, falling back to the offline verdict if needed.
CYCLE_BUDGET_SECONDS = 17.0
RISK_SCORE_RESERVE_SECONDS = 3.0  # of that budget, kept back for the /risk-score call

# Starlette spools an uploaded file to a temporary file on disk once it passes
# spool_max_size (1 MB by default). Raise it above the largest request accepted,
# so uploads stay in memory and never touch the disk.
MultiPartParser.spool_max_size = MAX_CYCLE_BYTES + 1024 * 1024


class SessionIn(BaseModel):
    scenario: Literal["video_call", "voice_call", "in_person"]
    caller_number: Optional[str] = Field(default=None, max_length=32)
    caller_link: Optional[str] = Field(default=None, max_length=512)


class VoiceFeaturesIn(BaseModel):
    high_frequency_ratio: float = Field(ge=0.0)
    spectral_centroid_std: float = Field(ge=0.0)
    energy_variance: float = Field(ge=0.0)
    rms: Optional[float] = Field(default=None, ge=0.0)
    device_liveness_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class GatewayState:
    def __init__(self):
        self.session: Optional[dict] = None
        self.history: deque = deque(maxlen=HISTORY_SIZE)
        self.clients: set = set()
        self.server_reachable = False
        self.glasses_last_seen: Optional[float] = None  # monotonic
        self.glasses_last_seen_iso: Optional[str] = None
        self._last_status: Optional[tuple] = None

    def glasses_connected(self) -> bool:
        return (self.glasses_last_seen is not None
                and time.monotonic() - self.glasses_last_seen <= GLASSES_TIMEOUT_SECONDS)

    def status(self) -> dict:
        return {
            "gateway": "ok",
            "server_reachable": self.server_reachable,
            "glasses_connected": self.glasses_connected(),
            "last_seen": self.glasses_last_seen_iso,
        }

    async def broadcast(self, message: dict):
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def push_status_if_changed(self):
        key = (self.server_reachable, self.glasses_connected())
        if key != self._last_status:
            self._last_status = key
            await self.broadcast({"type": "status", "data": self.status()})

    async def push_verdict(self, event: dict):
        self.history.appendleft(event)
        await self.broadcast({"type": "verdict", "data": event})


def _score(resp: Optional[dict], key: str) -> Optional[float]:
    value = (resp or {}).get(key)
    return float(value) if isinstance(value, (int, float)) else None


def create_app(settings: Settings, transport: Optional[httpx.AsyncBaseTransport] = None,
               retry_delays=None, poll_server: bool = True, cycle_budget: float = CYCLE_BUDGET_SECONDS) -> FastAPI:
    """transport / retry_delays / poll_server / cycle_budget exist for the tests."""
    if not settings.device_token:
        raise ValueError("DEVICE_TOKEN is not set: the glasses interface would be open to anyone.")

    state = GatewayState()
    client_kwargs = {"transport": transport}
    if retry_delays is not None:
        client_kwargs["retry_delays"] = retry_delays
    server = ServerClient(settings.server_url, settings.server_api_key, settings.tls_verify(), **client_kwargs)

    async def status_loop():
        while True:
            state.server_reachable = await server.healthy()
            await state.push_status_if_changed()
            await asyncio.sleep(STATUS_POLL_SECONDS)

    @asynccontextmanager
    async def lifespan(_app):
        task = asyncio.create_task(status_loop()) if poll_server else None
        yield
        if task:
            task.cancel()
        await server.close()

    app = FastAPI(title="Smart-glasses phone gateway", lifespan=lifespan)
    app.state.gateway = state
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def edge_guard(request: Request, call_next):
        # Checked before the body is read, so an unauthenticated upload is never parsed.
        if request.url.path.startswith("/edge/"):
            token = request.headers.get("x-device-token", "")
            if not hmac.compare_digest(token.encode(), settings.device_token.encode()):
                return JSONResponse(status_code=401, content={"detail": "Missing or invalid X-Device-Token"})
            if request.method == "POST":
                length = request.headers.get("content-length")
                if length is None or not length.isdigit():
                    return JSONResponse(status_code=411, content={"detail": "Content-Length required"})
                if int(length) > MAX_CYCLE_BYTES:
                    return JSONResponse(status_code=413, content={"detail": "Request too large"})
            state.glasses_last_seen = time.monotonic()
            state.glasses_last_seen_iso = events.now_iso()
            await state.push_status_if_changed()
        return await call_next(request)

    # ---- wearer app interface ----------------------------------------------
    @app.post("/app/session")
    async def start_session(body: SessionIn):
        state.session = {
            "session_id": "s_" + uuid.uuid4().hex[:8],
            "scenario": body.scenario,
            "started_at": events.now_iso(),
            "caller_number": (body.caller_number or "").strip() or None,
            "caller_link": (body.caller_link or "").strip() or None,
        }
        log.info("session %s started (%s)", state.session["session_id"], body.scenario)  # no caller data
        return {k: state.session[k] for k in ("session_id", "scenario", "started_at")}

    @app.get("/app/status")
    async def get_status():
        return state.status()

    @app.get("/app/history")
    async def get_history(limit: int = Query(HISTORY_SIZE, ge=1, le=HISTORY_SIZE)):
        return {"verdicts": list(state.history)[:limit]}

    @app.websocket("/app/stream")
    async def stream(ws: WebSocket):
        await ws.accept()
        state.clients.add(ws)
        await ws.send_json({"type": "status", "data": state.status()})
        try:
            while True:
                await ws.receive_text()  # the app sends nothing; this keeps the socket open
        except WebSocketDisconnect:
            pass
        finally:
            state.clients.discard(ws)

    # ---- glasses interface -------------------------------------------------
    @app.get("/edge/ping")
    async def edge_ping():
        # The scenario tells the glasses what to capture (in person: face, then the ID card).
        return {"ok": True, "scenario": state.session["scenario"] if state.session else None}

    @app.post("/edge/cycle")
    async def edge_cycle(
        voice_features: Optional[str] = Form(None),
        voice_audio: Optional[UploadFile] = File(None),
        image: Optional[UploadFile] = File(None),
        kind: Optional[str] = Form(None),
        sharpness: Optional[float] = Form(None),
        brightness: Optional[float] = Form(None),
        id_document: Optional[UploadFile] = File(None),
    ):
        features = None
        if voice_features:
            try:
                features = VoiceFeaturesIn(**json.loads(voice_features))
            except (ValueError, TypeError, ValidationError) as exc:
                return JSONResponse(status_code=422, content={"detail": f"Bad voice_features: {exc}"})
        kind = (kind or "face").strip().lower()
        if image is not None and kind not in ("face", "document"):
            return JSONResponse(status_code=422, content={"detail": "kind must be 'face' or 'document'"})

        # Read the uploads into memory (they were never spooled to disk; see spool_max_size).
        wav = await voice_audio.read() if voice_audio is not None else None
        jpeg = await image.read() if image is not None else None
        id_jpeg = await id_document.read() if id_document is not None else None

        loop = asyncio.get_running_loop()
        deadline = loop.time() + cycle_budget

        # Fan out to the server in parallel.
        calls = {}
        if features is not None:
            calls["voice_features"] = server.voice_features(features.model_dump(exclude_none=True))
        if wav:
            calls["voice_check"] = server.voice_check(wav)
        if jpeg and kind == "face":
            calls["face"] = server.face_check(jpeg)
        # In person the ID card is only used for face-to-ID matching. Document tamper detection
        # is not run on it: the experimental ELA model flags genuine printed cards (future work).
        if jpeg and kind == "document" and not id_jpeg:
            calls["document"] = server.document_check(jpeg)
        if jpeg and id_jpeg:
            calls["face_id"] = server.face_to_id(jpeg, id_jpeg)

        # Checks that finish within the budget count; the rest are left out as "not
        # checked". A slow check is not an unreachable server: only connection failures
        # (after retries) are. Time is kept back for /risk-score.
        checks_budget = cycle_budget - min(RISK_SCORE_RESERVE_SECONDS, cycle_budget / 4)
        tasks = {name: asyncio.ensure_future(coro) for name, coro in calls.items()}
        results, timed_out = {}, []
        if tasks:
            done, pending = await asyncio.wait(tasks.values(), timeout=checks_budget)
            for task in pending:
                task.cancel()
            for name, task in tasks.items():
                if task in done:
                    results[name] = task.exception() or task.result()
                else:
                    timed_out.append(name)
            if timed_out:
                log.warning("not finished within %.0f s, left out as not checked: %s",
                            checks_budget, ", ".join(timed_out))
        unreachable = any(isinstance(r, ServerUnreachable) for r in results.values())
        # Nothing at all came back in time: no evidence from the server this cycle.
        no_answer = bool(tasks) and not results
        for name, r in results.items():
            if isinstance(r, ServerError):
                log.warning("server rejected %s: %s", name, r)
            elif isinstance(r, Exception) and not isinstance(r, ServerUnreachable):
                log.error("%s failed: %s", name, type(r).__name__)
        ok = {k: v for k, v in results.items() if isinstance(v, dict)}

        # Prefer the glasses' own features for voice; fall back to the raw-audio check.
        scores, sources = {}, {}
        if _score(ok.get("voice_features"), "voice_liveness_score") is not None:
            scores["voice"], sources["voice"] = _score(ok["voice_features"], "voice_liveness_score"), "glasses"
        elif _score(ok.get("voice_check"), "voice_liveness_score") is not None:
            scores["voice"], sources["voice"] = _score(ok["voice_check"], "voice_liveness_score"), "server"
        for module, key in (("face", "face_liveness_score"), ("document", "doc_authenticity_score"),
                            ("face_id", "face_id_match_score")):
            if _score(ok.get(module), key) is not None:
                scores[module], sources[module] = _score(ok[module], key), "server"

        session = state.session
        event = None
        too_slow = no_answer
        if not unreachable and not no_answer:
            payload = {
                "voice_liveness_score": scores.get("voice"),
                "face_liveness_score": scores.get("face"),
                "doc_authenticity_score": scores.get("document"),
                "face_id_match_score": scores.get("face_id"),
            }
            payload = {k: v for k, v in payload.items() if v is not None}
            if session:
                payload["scenario"] = session["scenario"]
                for key in ("caller_number", "caller_link"):
                    if session.get(key):
                        payload[key] = session[key]
            if not scores and not session:
                event = events.no_evidence_event(session)
            else:
                try:
                    remaining = max(deadline - loop.time(), 0.5)
                    resp = await asyncio.wait_for(server.risk_score(payload), timeout=remaining)
                    event = events.from_risk_score(resp, events.build_modules(scores, sources), session)
                except ServerUnreachable:
                    unreachable = True
                except asyncio.TimeoutError:
                    log.warning("/risk-score did not answer within the cycle budget")
                    too_slow = True
                except ServerError as exc:
                    log.warning("server rejected /risk-score: %s", exc)
                    return JSONResponse(status_code=502, content={"detail": f"Analysis server error: {exc}"})

        if unreachable or too_slow:
            if unreachable and state.server_reachable:
                state.server_reachable = False
                await state.push_status_if_changed()
            device_score = features.device_liveness_score if features else None
            if device_score is None:
                reason = "unreachable" if unreachable else "too slow to answer"
                return JSONResponse(status_code=503, content={
                    "detail": f"Analysis server {reason} and no device_liveness_score to fall back on"})
            event = events.offline_event(device_score, session)
        elif not state.server_reachable:
            state.server_reachable = True
            await state.push_status_if_changed()

        await state.push_verdict(event)
        log.info("verdict %s %s%s (checked: %s)", event["id"], event["verdict"],
                 " offline" if event["offline"] else "",
                 ", ".join(m for m, v in event["modules"].items() if v["checked"]) or "none")
        return {
            "verdict": event["verdict"],
            "risk_level": event.get("risk_level"),
            "recommended_action": event["recommended_action"],
            "offline": event["offline"],
            "id": event["id"],
            "scenario": state.session["scenario"] if state.session else None,
        }

    # ---- DEV ONLY: hand-made verdicts (DEV_FEAT=1); never reaches the server ----
    if settings.dev_feat:
        import dev_feat
        app.include_router(dev_feat.make_router(state))

    # ---- the built wearer app ----------------------------------------------
    dist = Path(settings.app_dist)

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):
        if path.startswith(("app/", "edge/", "dev/")) or path == "dev":
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        index = dist / "index.html"
        if not index.is_file():
            return JSONResponse(status_code=404, content={
                "detail": f"Wearer app not built: run `npm run build` in wearer-app/ (APP_DIST={dist})"})
        if path:
            target = (dist / path).resolve()
            if target.is_file() and target.is_relative_to(dist.resolve()):
                return FileResponse(target)
        return FileResponse(index)

    return app
