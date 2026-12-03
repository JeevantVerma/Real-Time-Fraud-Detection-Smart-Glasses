"""Deployed face liveness / deepfake model: EfficientNet-B0 fine-tuned on FaceForensics++.

Chosen by the approach ladder: 12.9% video-level EER on the FF++ c23 test split vs.
49.1% (hand-set heuristic) and 44.4% (learned weights) — eval/results/face.md. Trained
by training/face/finetune_cnn.py, exported to TorchScript by training/export_torchscript.py
into backend/models/face_effb0.ts.pt (git-ignored, like all weights — share the file
separately). If the file is missing the face route falls back to the heuristic.

Input handling mirrors training exactly (training/face/extract_ffpp.py): frame downscaled
to at most 640 px wide, largest MTCNN face (confidence >= 0.9), square crop with 1.3x
margin, 224x224, ImageNet normalisation. Output for fusion: a 0–1 score aligned so the
logit threshold frozen on FF++ validation lands on fusion's 0.65 line.
"""

import json
import math
import threading
from pathlib import Path

import cv2
import numpy as np

import os

# FDS_MODEL_SET=adapted (opt-in) loads the FF++ model fine-tuned on new real-person and
# AI-avatar videos (training/adapt/adapt_media.py, 3 Dec 2026; eval/results/adapt_media.md),
# with its threshold frozen on the adaptation dev set. Falls back to the FF++ model if missing.
_MODELS = Path(__file__).resolve().parent.parent / "models"
MODEL_PATH = _MODELS / "face_effb0.ts.pt"
if os.environ.get("FDS_MODEL_SET", "").strip().lower() == "adapted" and (_MODELS / "face_effb0_adapt.ts.pt").exists():
    MODEL_PATH = _MODELS / "face_effb0_adapt.ts.pt"
FLAG_LINE = 0.65
_lock = threading.Lock()
_model = _meta = _detector = None


def available() -> bool:
    return MODEL_PATH.exists()


def _load():
    global _model, _meta, _detector
    with _lock:
        if _model is None:
            import torch
            from mtcnn import MTCNN
            _model = torch.jit.load(str(MODEL_PATH), map_location="cpu").eval()
            _meta = json.loads(MODEL_PATH.with_suffix(".json").read_text(encoding="utf-8"))
            _detector = MTCNN()
    return _model, _meta, _detector


def face_crop(frame_bgr, detector):
    """Largest confident face, square 1.3x crop, 224x224 BGR — or None."""
    if frame_bgr.shape[1] > 640:
        frame_bgr = cv2.resize(frame_bgr, (640, int(frame_bgr.shape[0] * 640 / frame_bgr.shape[1])),
                               interpolation=cv2.INTER_AREA)
    h, w = frame_bgr.shape[:2]
    faces = [f for f in detector.detect_faces(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)) if f.get("confidence", 0) >= 0.9]
    if not faces:
        return None
    x, y, bw, bh = max(faces, key=lambda f: f["box"][2] * f["box"][3])["box"]
    cx, cy, side = x + bw / 2, y + bh / 2, max(bw, bh) * 1.3
    x0, y0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
    x1, y1 = int(min(w, cx + side / 2)), int(min(h, cy + side / 2))
    if x1 - x0 < 32 or y1 - y0 < 32:
        return None
    return cv2.resize(frame_bgr[y0:y1, x0:x1], (224, 224), interpolation=cv2.INTER_AREA)


def assess(frame_bgr) -> dict:
    """{'face_liveness_score': 0–1 or None (no face), 'logit', 'face_found'}."""
    import torch
    model, meta, detector = _load()
    crop = face_crop(frame_bgr, detector)
    if crop is None:
        return {"face_liveness_score": None, "logit": None, "face_found": False}
    x = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    x = (x - np.array(meta["mean"], dtype=np.float32)) / np.array(meta["std"], dtype=np.float32)
    with torch.no_grad():
        logit = float(model(torch.from_numpy(x.transpose(2, 0, 1)).unsqueeze(0))[0, 0])
    shift = math.log(FLAG_LINE / (1 - FLAG_LINE)) - meta["threshold"]
    return {"face_liveness_score": round(1 / (1 + math.exp(-(logit + shift))), 4), "logit": round(logit, 4),
            "face_found": True}
