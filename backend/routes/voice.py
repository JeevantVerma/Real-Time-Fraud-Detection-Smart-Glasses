"""Voice anti-spoofing and liveness verification routes."""

# Standard library imports
import os
from uuid import uuid4

# Third-party imports
import soundfile as sf
from fastapi import APIRouter, File, UploadFile, HTTPException
from pydantic import BaseModel, Field

# Local application imports
from utils import voice_model
from utils.anti_spoofing import analyze_voice_liveness, voice_features
from utils.collection import save_copy

# Create a router for voice-related endpoints
router = APIRouter()

# Graded labels for the deployed model's 0–1 liveness score (same bands the
# dashboard already styles). Honest wording: a low score is evidence, not proof.
_BANDS = (
    (0.65, "LIKELY_GENUINE", "Consistent with genuine live speech."),
    (0.50, "BORDERLINE_CLOSE_TO_GENUINE",
     "Close to the genuine threshold — recommend a manual re-check rather than an automatic decision."),
    (0.30, "ATYPICAL_SPECTRAL_PROFILE",
     "Spectral profile leans synthetic. This may indicate synthetic speech, or a capture channel the model has "
     "not seen — not confirmed as either."),
    (0.0, "STRONG_SPOOFING_INDICATORS", "The voice model places this clearly on the synthetic side."),
)


def _band(liveness: float):
    for floor, label, description in _BANDS:
        if liveness >= floor:
            return label, description
    return _BANDS[-1][1], _BANDS[-1][2]


def _response(assessment: dict, features: tuple, source: str, extra_details: dict) -> dict:
    if assessment["voice_liveness_score"] is None:
        spoof_type, description = "NO_SPEECH_DETECTED", (
            "No speech in this clip (too quiet, or no speech-like variation) — voice not evaluated.")
    else:
        spoof_type, description = _band(assessment["voice_liveness_score"])
    hf, cstd, evar = features
    return {
        "module": "voice_anti_spoofing",
        "voice_liveness_score": assessment["voice_liveness_score"],
        "spoof_detected": assessment["is_spoof"],
        "spoof_type": spoof_type,
        "spoof_type_description": description,
        "model": assessment["model"],
        "source": source,
        "details": {
            "high_frequency_ratio": round(float(hf), 5),
            "spectral_centroid_std": round(float(cstd), 2),
            "energy_variance": round(float(evar), 4),
            "model_score": assessment["model_score"],
            **extra_details,
        },
        "status": "success",
    }


@router.post("/voice-check")
async def voice_check(audio: UploadFile = File(...)):
    """Raw-audio path: extract features on the server, score with the deployed voice model."""
    if not audio.filename:
        raise HTTPException(status_code=400, detail="No audio file provided")

    os.makedirs("uploads", exist_ok=True)
    file_ext = os.path.splitext(audio.filename)[1] or ".audio"
    file_path = os.path.join("uploads", f"voice_{uuid4().hex}{file_ext}")

    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await audio.read())
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Failed to save audio file") from exc

    try:
        # No stored reference — analyses the live capture itself.
        data, sample_rate = sf.read(file_path, dtype="float32", always_2d=True)
        mono = data.mean(axis=1)
        features = voice_features(mono, sample_rate)
        rms = float((mono ** 2).mean() ** 0.5)
        assessment = voice_model.assess(*features, rms=rms)
        # The old hand-set heuristic is kept only as a reported comparison.
        heuristic = analyze_voice_liveness(file_path)["voice_liveness_score"]

        save_copy(file_path, "voice", "voice")  # consented T3 collection — see utils/collection.py

        return _response(assessment, features, "server", {"heuristic_score": heuristic})
    except (RuntimeError, ValueError) as exc:  # unreadable / empty audio
        raise HTTPException(status_code=400, detail=f"Could not analyse audio: {exc}") from exc
    finally:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            pass


class VoiceFeatures(BaseModel):
    """Features computed on the glasses (no audio leaves the device)."""

    high_frequency_ratio: float = Field(ge=0.0)
    spectral_centroid_std: float = Field(ge=0.0)
    energy_variance: float = Field(ge=0.0)
    rms: float | None = Field(default=None, ge=0.0)
    device_liveness_score: float | None = Field(default=None, ge=0.0, le=1.0)


@router.post("/voice-features")
def voice_features_check(payload: VoiceFeatures):
    """Edge path: score features extracted on the glasses with the same deployed model."""
    features = (payload.high_frequency_ratio, payload.spectral_centroid_std, payload.energy_variance)
    assessment = voice_model.assess(*features, rms=payload.rms)
    extra = {}
    if payload.device_liveness_score is not None:
        extra["device_liveness_score"] = payload.device_liveness_score
    return _response(assessment, features, "glasses", extra)
