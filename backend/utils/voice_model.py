"""Deployed voice-liveness model: learned weights on the three heuristic voice features.

Chosen by the approach ladder (docs/THREAT_MODEL.md §6): best of five approaches on
real-world audio (In-the-Wild EER 31.96%) and on the glasses' own microphone. Trained
by training/voice/heuristic_logreg.py — class-balanced logistic regression on
log-scaled, standardised features from ASVspoof 2019 LA train. These numbers are the
whole model; the glasses run the same ones on-device (TinyML, firmware).

Output for fusion: a 0–1 liveness score, monotone in the model score and aligned so
that the threshold frozen on ASVspoof dev lands exactly on fusion's 0.65 flag line
(liveness > 0.65  <=>  model says genuine at its frozen threshold).
"""

import math
import os

MODEL = {
    "name": "Heuristic features, learned weights (logistic regression)",
    "trained_on": "ASVspoof 2019 LA train",
    # mean / std of log(max(feature, 1e-12)) over the training set: hf_ratio, centroid_std, energy_variance
    "mu": (-7.823074240468219, 7.06371809083187, -3.958512883966468),
    "sd": (1.5741753414202304, 0.3823128307400057, 0.5813350406802779),
    # bias, then one weight per standardised feature
    "w": (-0.08187, 0.662448, -0.578904, -0.028559),
    # EER threshold on ASVspoof 2019 LA dev (frozen)
    "threshold": 0.120982,
}
# Opt-in alternative (FDS_MODEL_SET=adapted): the same three features with weights refit on
# new real-person and AI-avatar videos (training/adapt/adapt_media.py, 3 Dec 2026). Better on
# modern avatars and through the glasses (eval/results/adapt_media.md) but its threshold comes
# from a 3-video dev set, so it rejects more genuine speech. Standardised values capped at ±5.
MODEL_ADAPTED = {
    "name": "Heuristic features, learned weights (adapted to modern AI avatars)",
    "trained_on": "adaptation videos, 3 Dec 2026 (8 real + 9 AI-avatar training videos)",
    "mu": (-8.941218, 6.813637, -4.287655),
    "sd": (2.594563, 0.567712, 0.457522),
    "w": (-0.008726, -2.91782, -0.489565, -0.508836),
    "threshold": 1.233908,
    "z_cap": 5.0,
}
if os.environ.get("FDS_MODEL_SET", "").strip().lower() == "adapted":
    SPEECH_GATE_MODEL = MODEL  # the speech gate keeps the original statistics
    MODEL = MODEL_ADAPTED
FLAG_LINE = 0.65  # utils/scoring.py MODULE_FLAG_THRESHOLD

# Speech gate. Logistic regression extrapolates wildly outside its training data:
# silence or a steady tone (near-zero spectral-centroid variation) scores as
# confidently "genuine". So no score is given unless the clip looks like speech:
#   - RMS >= 0.02 (silent glasses clip: 0.0096; quietest real glasses speech: 0.096)
#   - standardised centroid variation >= -8 (real speech, incl. the glasses mic,
#     stays above about -5.5; excludes <0.1% of In-the-Wild clips; silence was -10.8)
MIN_RMS = 0.02
MIN_CENTROID_Z = -8.0
_SHIFT = math.log(FLAG_LINE / (1 - FLAG_LINE)) - MODEL["threshold"]


def speech_present(centroid_std: float, rms: float | None = None) -> bool:
    g = globals().get("SPEECH_GATE_MODEL", MODEL)
    centroid_z = (math.log(max(centroid_std, 1e-12)) - g["mu"][1]) / g["sd"][1]
    return centroid_z >= MIN_CENTROID_Z and (rms is None or rms >= MIN_RMS)


def model_score(hf_ratio: float, centroid_std: float, energy_variance: float) -> float:
    """Raw logistic-regression score (higher = more likely genuine)."""
    feats = (hf_ratio, centroid_std, energy_variance)
    w = MODEL["w"]
    cap = MODEL.get("z_cap", float("inf"))
    z = (
        max(-cap, min(cap, (math.log(max(f, 1e-12)) - mu) / sd))
        for f, mu, sd in zip(feats, MODEL["mu"], MODEL["sd"])
    )
    return w[0] + sum(wi * zi for wi, zi in zip(w[1:], z))


def liveness(score: float) -> float:
    """Map a raw model score to the 0–1 scale fusion uses (threshold-aligned)."""
    return 1.0 / (1.0 + math.exp(-(score + _SHIFT)))


def assess(hf_ratio: float, centroid_std: float, energy_variance: float, rms: float | None = None) -> dict:
    if not speech_present(centroid_std, rms):
        return {"voice_liveness_score": None, "is_spoof": None, "model_score": None, "model": MODEL["name"]}
    s = model_score(hf_ratio, centroid_std, energy_variance)
    live = liveness(s)
    return {
        "voice_liveness_score": round(live, 4),
        "is_spoof": live < FLAG_LINE,
        "model_score": round(s, 6),
        "model": MODEL["name"],
    }
