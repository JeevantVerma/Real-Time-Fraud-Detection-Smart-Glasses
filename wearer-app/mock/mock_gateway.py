"""Mock phone gateway for developing the wearer app without the real one.

Implements the app-facing interface from the wearer-app brief exactly:
  POST /app/session      start a session (scenario + optional caller number / link)
  GET  /app/status       gateway / server / glasses health
  GET  /app/history      last verdicts, newest first (?limit=N, max 50)
  WS   /app/stream       {"type": "verdict" | "status", "data": ...}

Every --interval seconds (default 10) it pushes a made-up VerdictEvent over the
WebSocket, cycling through all four verdicts, sometimes offline and sometimes
with a threat-intel match. It only ever produces scores and verdicts: no audio,
images or ID photos, same as the real gateway must.

If ../dist exists (after `npm run build`), it is served at / so the built PWA can
be tried exactly as the real gateway will serve it (http://localhost:8080).

Run:  python mock/mock_gateway.py            (from wearer-app/)
      python mock/mock_gateway.py --interval 5 --port 8080
"""

import argparse
import asyncio
import itertools
import random
import uuid
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional

import uvicorn
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

IST = timezone(timedelta(hours=5, minutes=30))
DIST = Path(__file__).resolve().parent.parent / "dist"

VERDICTS = ["TRUSTED", "NEEDS_SECONDARY_VERIFICATION", "HIGH_RISK_IMPERSONATION", "INSUFFICIENT_EVIDENCE"]
ACTIONS = {
    "TRUSTED": "No anomalies found. Proceed, following normal procedure.",
    "NEEDS_SECONDARY_VERIFICATION": "Call back on a number from the official directory before acting.",
    "HIGH_RISK_IMPERSONATION": "Do not act on this request. End the interaction and report it to your security team.",
    "INSUFFICIENT_EVIDENCE": "Not enough evidence yet. Keep the glasses pointed at the speaker, or verify another way.",
}
# Which modules each scenario checks (in_person = document + face-to-ID, no face liveness).
SCENARIO_MODULES = {
    "video_call": ["voice", "face"],
    "voice_call": ["voice"],
    "in_person": ["document", "face_id"],
}
# Score ranges per verdict (higher = more genuine).
SCORE_RANGE = {
    "TRUSTED": (0.75, 0.97),
    "NEEDS_SECONDARY_VERIFICATION": (0.40, 0.70),
    "HIGH_RISK_IMPERSONATION": (0.03, 0.30),
    "INSUFFICIENT_EVIDENCE": (0.35, 0.65),
}
THREAT_MATCHES = [
    {"type": "phone", "severity": "high", "note": "Number reported in earlier impersonation attempts (fictional seed data)."},
    {"type": "domain", "severity": "medium", "note": "Look-alike of an official domain (fictional seed data)."},
    {"type": "document_hash", "severity": "high", "note": "Same file as a previously flagged forged ID (fictional seed data)."},
]


def now_iso():
    return datetime.now(IST).isoformat(timespec="seconds")


def status_for(score):
    return "genuine" if score >= 0.65 else "suspicious" if score >= 0.35 else "fake"


class SessionIn(BaseModel):
    scenario: Literal["video_call", "voice_call", "in_person"]
    caller_number: Optional[str] = None
    caller_link: Optional[str] = None


class State:
    def __init__(self):
        self.session = {"session_id": "s_demo", "scenario": "video_call", "started_at": now_iso(),
                        "caller_number": None, "caller_link": None}
        self.history = deque(maxlen=50)
        self.clients: set[WebSocket] = set()
        self.counter = itertools.count(1)
        self.verdict_cycle = itertools.cycle(VERDICTS)
        self.glasses_connected = True
        self.server_reachable = True
        self.last_seen = now_iso()

    def status(self):
        return {"gateway": "ok", "server_reachable": self.server_reachable,
                "glasses_connected": self.glasses_connected,
                "last_seen": self.last_seen if self.glasses_connected else None}

    def make_event(self):
        n = next(self.counter)
        verdict = next(self.verdict_cycle)
        scenario = self.session["scenario"]
        offline = random.random() < 0.2
        # Offline: the glasses scored voice on-device; nothing reached the server.
        checked = ["voice"] if offline else SCENARIO_MODULES[scenario]
        if verdict == "INSUFFICIENT_EVIDENCE" and not offline and len(checked) > 1:
            checked = checked[:1]  # a required check is missing

        lo, hi = SCORE_RANGE[verdict]
        modules = {}
        for name in ["voice", "face", "document", "face_id"]:
            if name in checked:
                score = round(random.uniform(lo, hi), 2)
                modules[name] = {"checked": True, "score": score, "status": status_for(score),
                                 "source": "glasses" if offline else "server"}
            else:
                modules[name] = {"checked": False, "score": None, "status": None, "source": None}

        matched = not offline and (verdict == "HIGH_RISK_IMPERSONATION" or random.random() < 0.15)
        matches = random.sample(THREAT_MATCHES, k=1) if matched else []
        scores = [m["score"] for m in modules.values() if m["checked"]]
        risk = round(1 - sum(scores) / len(scores), 2)

        return {
            "id": f"v_{n:06d}",
            "timestamp": now_iso(),
            "session_id": self.session["session_id"],
            "scenario": scenario,
            "verdict": verdict,
            "recommended_action": ACTIONS[verdict],
            "risk_score": risk,
            "modules": modules,
            "threat_intel": {"matched": matched, "matches": matches},
            "offline": offline,
        }

    async def broadcast(self, message):
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


state = State()


async def ticker(interval):
    while True:
        await asyncio.sleep(interval)
        # Occasionally flip the glasses link, so the status bar can be tested.
        if random.random() < 0.1:
            state.glasses_connected = not state.glasses_connected
            await state.broadcast({"type": "status", "data": state.status()})
            if not state.glasses_connected:
                continue
        state.last_seen = now_iso()
        event = state.make_event()
        state.history.appendleft(event)
        await state.broadcast({"type": "verdict", "data": event})
        print(f"pushed {event['id']} {event['verdict']}"
              f"{' offline' if event['offline'] else ''}"
              f"{' threat' if event['threat_intel']['matched'] else ''} -> {len(state.clients)} client(s)")


def build_app(interval):
    @asynccontextmanager
    async def lifespan(_app):
        task = asyncio.create_task(ticker(interval))
        yield
        task.cancel()

    app = FastAPI(title="Mock wearer gateway", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.post("/app/session")
    async def start_session(body: SessionIn):
        state.session = {"session_id": f"s_{uuid.uuid4().hex[:4]}", "scenario": body.scenario,
                         "started_at": now_iso(), "caller_number": body.caller_number,
                         "caller_link": body.caller_link}
        # Indicators are checked once, server-side; the mock just keeps them for this session.
        return {k: state.session[k] for k in ("session_id", "scenario", "started_at")}

    @app.get("/app/status")
    async def get_status():
        return state.status()

    @app.get("/app/history")
    async def get_history(limit: int = Query(50, ge=1, le=50)):
        return {"verdicts": list(state.history)[:limit]}

    @app.websocket("/app/stream")
    async def stream(ws: WebSocket):
        await ws.accept()
        state.clients.add(ws)
        await ws.send_json({"type": "status", "data": state.status()})
        try:
            while True:
                await ws.receive_text()  # keep the socket open; the app sends nothing
        except WebSocketDisconnect:
            pass
        finally:
            state.clients.discard(ws)

    if DIST.is_dir():
        app.mount("/", StaticFiles(directory=DIST, html=True), name="app")

    return app


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to reach it from a phone on the same network")
    p.add_argument("--interval", type=float, default=10.0, help="seconds between pushed verdicts")
    args = p.parse_args()
    print(f"mock gateway on http://{args.host}:{args.port}  (verdict every {args.interval:g}s"
          f"{', serving ' + str(DIST) if DIST.is_dir() else ''})")
    uvicorn.run(build_app(args.interval), host=args.host, port=args.port, log_level="warning")
