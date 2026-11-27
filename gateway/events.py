"""VerdictEvents for the wearer app, plus the offline fallback verdict.

A VerdictEvent only ever holds scores, verdicts and threat-intel matches: never
audio, images, ID photos or the caller's number/link.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

IST = timezone(timedelta(hours=5, minutes=30))
MODULES = ("voice", "face", "document", "face_id")
GENUINE_FROM = 0.65   # backend utils/scoring.py MODULE_FLAG_THRESHOLD
FAKE_BELOW = 0.35     # backend utils/scoring.py HARD_FAIL_THRESHOLD

TRUSTED = "TRUSTED"
SECONDARY = "NEEDS_SECONDARY_VERIFICATION"
HIGH_RISK = "HIGH_RISK_IMPERSONATION"
INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


def now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def new_id() -> str:
    # Random, so ids never repeat across gateway restarts (the app dedups by id).
    return "v_" + uuid.uuid4().hex[:12]


def module_status(score: Optional[float]) -> Optional[str]:
    if score is None:
        return None
    if score >= GENUINE_FROM:
        return "genuine"
    if score >= FAKE_BELOW:
        return "suspicious"
    return "fake"


def module_entry(score: Optional[float], source: Optional[str]) -> dict:
    if score is None:
        return {"checked": False, "score": None, "status": None, "source": None}
    return {"checked": True, "score": round(float(score), 4), "status": module_status(score), "source": source}


def build_modules(scores: dict, sources: dict) -> dict:
    """scores / sources keyed by module name (voice, face, document, face_id)."""
    return {m: module_entry(scores.get(m), sources.get(m, "server")) for m in MODULES}


def _threat(threat_intel: Optional[dict]) -> dict:
    if not threat_intel:
        return {"matched": False, "matches": []}
    return {"matched": bool(threat_intel.get("matched")), "matches": threat_intel.get("matches") or []}


def from_risk_score(resp: dict, modules: dict, session: Optional[dict]) -> dict:
    """VerdictEvent from a /risk-score response."""
    return {
        "id": new_id(),
        "timestamp": now_iso(),
        "session_id": session["session_id"] if session else None,
        "scenario": session["scenario"] if session else resp.get("scenario"),
        "verdict": resp.get("verdict"),
        "recommended_action": resp.get("recommended_action"),
        "risk_score": resp.get("fraud_risk_score"),
        "risk_level": resp.get("risk_level"),
        "modules": modules,
        "threat_intel": _threat(resp.get("threat_intel")),
        "offline": False,
    }


def offline_verdict(voice_score: float) -> tuple[str, str, float, str]:
    """(verdict, risk_level, risk_score, recommended_action) from the glasses' own voice score.

    Mirrors the server's fusion rules for a single voice score (utils/scoring.py):
    under 0.35 is a hard fail, under 0.65 is flagged, and a score within 0.03 of
    the 0.25 risk boundary is borderline and goes to secondary verification. The
    scenario's other required checks are ignored: offline, voice is all there is.
    """
    risk = round(1.0 - voice_score, 2)
    if voice_score < FAKE_BELOW or risk >= 0.65:
        level, verdict = "FRAUD", HIGH_RISK
    elif voice_score < GENUINE_FROM or risk >= 0.25 or abs(risk - 0.25) <= 0.03:
        level, verdict = "SUSPICIOUS", SECONDARY
    else:
        level, verdict = "SAFE", TRUSTED
    action = {
        TRUSTED: "Voice looks genuine, but this was checked on the glasses only (server unreachable). "
                 "Follow normal procedure and re-check once the connection is back.",
        SECONDARY: "Server unreachable; the glasses' voice check is not conclusive. Do not act yet: "
                   "call back on a number from the official directory.",
        HIGH_RISK: "Likely synthetic voice (checked on the glasses; server unreachable). Do not share "
                   "information, approve requests or make payments. End the call and report it.",
    }[verdict]
    return verdict, level, risk, action


def offline_event(voice_score: float, session: Optional[dict]) -> dict:
    verdict, level, risk, action = offline_verdict(voice_score)
    return {
        "id": new_id(),
        "timestamp": now_iso(),
        "session_id": session["session_id"] if session else None,
        "scenario": session["scenario"] if session else None,
        "verdict": verdict,
        "recommended_action": action,
        "risk_score": risk,
        "risk_level": level,
        "modules": build_modules({"voice": voice_score}, {"voice": "glasses"}),
        "threat_intel": {"matched": False, "matches": []},
        "offline": True,
    }


def no_evidence_event(session: Optional[dict]) -> dict:
    """Nothing usable in a cycle and no session scenario to judge it against."""
    return {
        "id": new_id(),
        "timestamp": now_iso(),
        "session_id": session["session_id"] if session else None,
        "scenario": session["scenario"] if session else None,
        "verdict": INSUFFICIENT,
        "recommended_action": "Nothing usable was captured. Keep the glasses on the speaker, "
                              "or verify through another channel before acting.",
        "risk_score": None,
        "risk_level": None,
        "modules": build_modules({}, {}),
        "threat_intel": {"matched": False, "matches": []},
        "offline": False,
    }
