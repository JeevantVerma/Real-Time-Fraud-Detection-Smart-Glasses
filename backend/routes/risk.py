"""Unified multi-modal risk scoring, threat-intel and audit routes."""

# Standard library imports
from typing import List, Literal, Optional

# Third-party imports
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

# Local application imports
from utils import threat_intel
from utils.scoring import fuse_multi_modal_scores
from utils.session_log import head, log_session, recent_sessions, verify_chain

# Create a router for risk-related endpoints
router = APIRouter()

Scenario = Literal["video_call", "voice_call", "in_person"]


class MultiModalRiskRequest(BaseModel):
    """Request model for multi-modal decision fusion.

    A score left unset means that modality was not evaluated for this
    interaction — it is excluded from fusion, not assumed genuine. `scenario`
    (optional) tells fusion which checks are required; the caller's number and
    link (optional) are checked against threat indicators and never stored.
    """

    voice_liveness_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    face_liveness_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    face_id_match_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    doc_authenticity_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    scenario: Optional[Scenario] = None
    caller_number: Optional[str] = Field(default=None, max_length=32)
    caller_link: Optional[str] = Field(default=None, max_length=512)


@router.post("/risk-score")
def risk_score(payload: MultiModalRiskRequest):
    """Return a fused fraud risk score, verdict and recommended action."""
    threat = None
    if payload.caller_number or payload.caller_link:
        threat = threat_intel.check(phone_numbers=[payload.caller_number], urls=[payload.caller_link])
    try:
        fusion_result = fuse_multi_modal_scores(
            voice_liveness_score=payload.voice_liveness_score,
            face_liveness_score=payload.face_liveness_score,
            face_id_match_score=payload.face_id_match_score,
            doc_authenticity_score=payload.doc_authenticity_score,
            scenario=payload.scenario,
            threat_intel=threat,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    log_session(fusion_result)
    return {"module": "decision_fusion_engine", "status": "success", **fusion_result}


class ThreatCheckRequest(BaseModel):
    phone_numbers: List[str] = Field(default_factory=list, max_length=20)
    urls: List[str] = Field(default_factory=list, max_length=20)
    document_sha256: List[str] = Field(default_factory=list, max_length=20)


@router.post("/threat-check")
def threat_check(payload: ThreatCheckRequest):
    """Check indicators against the curated threat-intelligence list (nothing is stored)."""
    result = threat_intel.check(payload.phone_numbers, payload.urls, payload.document_sha256)
    return {"module": "threat_intel", "status": "success", **result}


@router.get("/sessions")
def list_sessions(limit: int = 50):
    """Most recent fused verdicts, newest first — metadata only, never biometric data."""
    return {"module": "session_log", "status": "success", "sessions": recent_sessions(limit)}


@router.get("/sessions/verify")
def sessions_verify():
    """Recompute the audit hash chain; reports the first altered record, if any."""
    return {"module": "audit_log", "status": "success", **verify_chain()}


@router.get("/sessions/head")
def sessions_head():
    """Latest audit-chain hash, for anchoring outside this server."""
    return {"module": "audit_log", "status": "success", **head()}
