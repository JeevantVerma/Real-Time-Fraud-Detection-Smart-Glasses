"""Tests for the security layer, verdict layer and deployed voice model (TC07–TC15 in the source document).

Run from backend/:  .venv\\Scripts\\python.exe test_security.py
Uses a temporary audit database — never touches the real session_log.db.
"""

import os
import sqlite3
import tempfile
from pathlib import Path

os.environ["DISABLE_DEBUG_RECORDINGS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402
from utils import scoring, session_log, threat_intel, voice_model  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


IND = [
    {"id": "t1", "type": "phone", "value": "+919876543210", "severity": "high", "note": "x"},
    {"id": "t2", "type": "domain", "value": "bad.example", "severity": "medium", "note": "x"},
    {"id": "t3", "type": "document_sha256", "value": "ab" * 32, "severity": "low", "note": "x"},
]

# --- threat intel: normalisation and matching
for fmt in ("+91 98765 43210", "098765-43210", "9876543210", "(91) 98765 43210", "0091 9876543210"):
    check(f"phone format matches: {fmt}", threat_intel.check(phone_numbers=[fmt], indicators=IND)["matched"])
check("other number does not match", not threat_intel.check(phone_numbers=["9876543211"], indicators=IND)["matched"])
for url in ("bad.example", "https://login.bad.example/path?q=1", "HTTP://WWW.BAD.EXAMPLE:8443/", "user@bad.example"):
    check(f"domain matches: {url}", threat_intel.check(urls=[url], indicators=IND)["matched"])
check("notbad.example does NOT match bad.example", not threat_intel.check(urls=["notbad.example"], indicators=IND)["matched"])
check("document hash matches (case-insensitive)", threat_intel.check(document_sha256=["AB" * 32], indicators=IND)["matched"])
empty = threat_intel.check(indicators=IND)
check("empty request: no match, score 0", not empty["matched"] and empty["threat_score"] == 0.0)
check("score = highest severity", threat_intel.check(["9876543210"], ["bad.example"], indicators=IND)["threat_score"] == 1.0)

# --- verdict layer
f = scoring.fuse_multi_modal_scores
check("video call with voice only -> insufficient evidence",
      f(voice_liveness_score=0.9, scenario="video_call")["verdict"] == scoring.INSUFFICIENT)
check("voice call, genuine voice -> trusted", f(voice_liveness_score=0.95, scenario="voice_call")["verdict"] == scoring.TRUSTED)
check("voice call, voice 0.2 -> high risk", f(voice_liveness_score=0.2, scenario="voice_call")["verdict"] == scoring.HIGH_RISK)
check("voice call, voice 0.5 -> needs secondary", f(voice_liveness_score=0.5, scenario="voice_call")["verdict"] == scoring.SECONDARY)
check("borderline trusted is downgraded to secondary",
      f(voice_liveness_score=0.76, scenario="voice_call")["verdict"] == scoring.SECONDARY)
hi = {"matched": True, "threat_score": 1.0, "matches": [{"id": "t1"}]}
check("high-severity indicator overrides a trusted voice",
      f(voice_liveness_score=0.95, scenario="voice_call", threat_intel=hi)["verdict"] == scoring.HIGH_RISK)
check("no scores but scenario -> insufficient, no exception",
      f(scenario="in_person")["verdict"] == scoring.INSUFFICIENT)
check("in person, face-to-ID fails -> high risk, not insufficient",
      f(face_id_match_score=0.0, face_liveness_score=0.93, scenario="in_person")["verdict"] == scoring.HIGH_RISK)
check("in person, face matches the presented ID -> trusted (no document check required)",
      f(face_id_match_score=0.98, face_liveness_score=0.93, scenario="in_person")["verdict"] == scoring.TRUSTED)
check("in person, face only (no ID in frame) -> insufficient",
      f(face_liveness_score=0.93, scenario="in_person")["verdict"] == scoring.INSUFFICIENT)
check("video call, face passes but voice missing -> still insufficient",
      f(face_liveness_score=0.95, scenario="video_call")["verdict"] == scoring.INSUFFICIENT)
check("legacy call without scenario still has risk_level", f(voice_liveness_score=0.9)["risk_level"] == "SAFE")

# --- deployed voice model: speech gate
check("silence -> no voice score", voice_model.assess(1e-4, 5.0, 1e-3, rms=0.005)["voice_liveness_score"] is None)
check("steady tone (no centroid variation) -> no voice score",
      voice_model.assess(0.0, 0.02, 0.0, rms=0.3)["voice_liveness_score"] is None)

# --- audit chain on a temporary database
tmp = Path(tempfile.mkdtemp()) / "audit_test.db"
session_log.DB_PATH = tmp
for v in (0.9, 0.4, 0.2):
    session_log.log_session(f(voice_liveness_score=v, scenario="voice_call"))
check("fresh chain verifies", session_log.verify_chain() == {"ok": True, "checked": 3, "first_bad_id": None})
with sqlite3.connect(tmp) as conn:
    conn.execute("UPDATE sessions SET verdict = 'TRUSTED' WHERE id = 2")
res = session_log.verify_chain()
check("edited record is detected, with its id", not res["ok"] and res["first_bad_id"] == 2, str(res))
check("caller number never stored", "9876543210" not in tmp.read_bytes().decode("latin-1"))

# --- API key (security layer) and endpoints
client = TestClient(app_module.app)
app_module.API_KEY = "test-key-123"
check("request without key rejected", client.post("/threat-check", json={}).status_code == 401)
check("request with wrong key rejected",
      client.post("/threat-check", json={}, headers={"X-API-Key": "nope"}).status_code == 401)
r = client.post("/threat-check", json={"urls": ["https://gov-verify.example/login"]}, headers={"X-API-Key": "test-key-123"})
check("request with key accepted; seed domain matched", r.status_code == 200 and r.json()["matched"], r.text[:120])
check("health check stays open", client.get("/").status_code == 200)
app_module.API_KEY = None
r = client.post("/risk-score", json={"voice_liveness_score": 0.9, "scenario": "voice_call",
                                     "caller_number": "+91 00000 00001"})
check("risk-score: seed number escalates to high risk", r.json().get("verdict") == scoring.HIGH_RISK, r.text[:160])
check("audit verify endpoint", client.get("/sessions/verify").status_code == 200)
r = client.post("/voice-features", json={"high_frequency_ratio": 0.002, "spectral_centroid_std": 900.0,
                                         "energy_variance": 0.02, "rms": 0.1})
check("voice-features endpoint scores edge features", r.status_code == 200 and r.json()["source"] == "glasses", r.text[:120])

print(f"\n{'ALL SECURITY / VERDICT TESTS PASSED' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'}")
raise SystemExit(1 if FAILS else 0)
