"""DEV ONLY: push hand-made verdicts to the wearer app, for testing how it renders each state.

Enabled only when DEV_FEAT=1 (off by default). Then:

  GET  /dev               a small control panel (open it from any device on the hotspot)
  POST /dev/inject        build a verdict from the given values and push it to the app
  GET  /dev/history       the injected verdicts, for the dashboard's dev feed
  POST /dev/clear         remove every injected verdict from the gateway's history

Injected verdicts never touch the analysis server: no /risk-score call, so nothing reaches
the backend's session log or its audit hash chain. They live only in the gateway's in-memory
history and go when the gateway restarts.
"""

from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import events

PANEL = Path(__file__).resolve().parent / "dev_panel.html"

_LEVEL = {events.TRUSTED: "SAFE", events.SECONDARY: "SUSPICIOUS", events.HIGH_RISK: "FRAUD", events.INSUFFICIENT: None}

# Same wording as the backend (utils/scoring.py _ACTIONS), so the app looks as it would for real.
_ACTION = {
    events.TRUSTED: "No impersonation indicators found. Proceed, following normal procedure.",
    events.SECONDARY: "Do not act yet. End the call and call back on a number from the official directory.",
    events.HIGH_RISK: "Likely impersonation. Do not share information, approve requests or make payments. "
                      "End the call and report it to your security team.",
    events.INSUFFICIENT: "Not enough evidence for a verdict. Capture again, or verify through another "
                         "channel before acting.",
}
_ACTION_IN_PERSON = {
    events.SECONDARY: "Do not grant access yet. Verify the ID with the issuing office or a second officer first.",
    events.HIGH_RISK: "Likely impersonation. Do not grant access; keep the visitor at the desk and contact security.",
}

# Indicator ids from the backend's fictional seed list, so the dashboard shows a familiar id.
_THREAT_ID = {"phone": "ti-001", "domain": "ti-003", "document_hash": "ti-005"}

Score = Optional[float]


class InjectIn(BaseModel):
    verdict: Literal["TRUSTED", "NEEDS_SECONDARY_VERIFICATION", "HIGH_RISK_IMPERSONATION", "INSUFFICIENT_EVIDENCE"]
    scenario: Literal["video_call", "voice_call", "in_person"] = "voice_call"
    risk_score: Score = Field(default=None, ge=0.0, le=1.0)
    voice: Score = Field(default=None, ge=0.0, le=1.0)
    face: Score = Field(default=None, ge=0.0, le=1.0)
    document: Score = Field(default=None, ge=0.0, le=1.0)
    face_id: Score = Field(default=None, ge=0.0, le=1.0)
    threat_match: bool = False
    threat_type: Literal["phone", "domain", "document_hash"] = "phone"
    threat_severity: Literal["low", "medium", "high"] = "high"
    threat_note: Optional[str] = Field(default=None, max_length=200)
    offline: bool = False
    recommended_action: Optional[str] = Field(default=None, max_length=400)


def build_event(body: InjectIn, session: Optional[dict]) -> dict:
    scores = {m: getattr(body, m) for m in events.MODULES if getattr(body, m) is not None}
    sources = {m: ("glasses" if body.offline and m == "voice" else "server") for m in scores}
    action = (body.recommended_action or "").strip()
    if not action:
        action = (_ACTION_IN_PERSON.get(body.verdict) if body.scenario == "in_person" else None) or _ACTION[body.verdict]
    threat = {"matched": False, "matches": []}
    if body.threat_match:
        threat = {"matched": True, "matches": [{
            "id": _THREAT_ID[body.threat_type],
            "type": body.threat_type,
            "severity": body.threat_severity,
            "note": (body.threat_note or "").strip() or None,
        }]}
    return {
        "id": events.new_id(),
        "timestamp": events.now_iso(),
        "session_id": session["session_id"] if session else None,
        "scenario": body.scenario,
        "verdict": body.verdict,
        "recommended_action": action,
        "risk_score": body.risk_score,
        "risk_level": _LEVEL[body.verdict],
        "modules": events.build_modules(scores, sources),
        "threat_intel": threat,
        "offline": body.offline,
    }


def make_router(state) -> APIRouter:
    router = APIRouter(prefix="/dev", include_in_schema=False)
    injected = set()  # ids of the verdicts made here, so they can be told apart without a flag on the event

    @router.get("")
    async def panel():
        return FileResponse(PANEL, headers={"Cache-Control": "no-store"})

    @router.get("/history")
    async def history():
        """Injected verdicts only, for the dashboard's dev feed. Real history stays on /app/history."""
        return {"verdicts": [e for e in state.history if e["id"] in injected]}

    @router.post("/inject")
    async def inject(body: InjectIn):
        event = build_event(body, state.session)
        injected.add(event["id"])
        await state.push_verdict(event)
        return {"ok": True, "id": event["id"], "event": event}

    @router.post("/clear")
    async def clear():
        removed = [e["id"] for e in state.history if e["id"] in injected]
        kept = [e for e in state.history if e["id"] not in injected]
        state.history.clear()
        state.history.extend(kept)
        injected.clear()
        await state.broadcast({"type": "dev_cleared", "data": {"ids": removed}})
        return {"ok": True, "removed": len(removed)}

    return router
