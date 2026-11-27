"""Face anti-spoofing, deepfake liveness, and face-to-ID verification routes."""

# Standard library imports
import os
from uuid import uuid4

# Third-party imports
from fastapi import APIRouter, File, UploadFile, HTTPException

# Local application imports
import cv2

from utils import face_model
from utils.anti_spoofing import analyze_facial_liveness
from utils.collection import save_copy

# Create a router for face-related endpoints
router = APIRouter()

# Face-to-ID operating point (eval/face_id/score_lfw.py --detector mtcnn, 2026-11-26):
# the OpenCV detector + whole-frame fallback gave 16.0% EER on LFW; MTCNN gives 8.2%.
# FACE_ID_THRESHOLD is the raw similarity (1 - cosine distance / 0.8) chosen on 9 LFW
# folds for <=1% false matches (tested on the 10th: FMR 1.03%, FNMR 14.5%). The score
# sent to fusion is remapped so this threshold lands on fusion's 0.65 flag line.
FACE_ID_DETECTOR = "mtcnn"
FACE_ID_THRESHOLD = 0.312
FLAG_LINE = 0.65


def _aligned(similarity: float) -> float:
    """Piecewise-linear, monotone: [0, thr] -> [0, 0.65], [thr, 1] -> [0.65, 1]."""
    if similarity <= FACE_ID_THRESHOLD:
        return FLAG_LINE * similarity / FACE_ID_THRESHOLD
    return FLAG_LINE + (1 - FLAG_LINE) * (similarity - FACE_ID_THRESHOLD) / (1 - FACE_ID_THRESHOLD)


# Graded labels for the deployed face model's 0–1 score (same names the dashboard styles).
_FACE_BANDS = (
    (0.65, "LIKELY_GENUINE", "Consistent with a genuine live face."),
    (0.50, "BORDERLINE_CLOSE_TO_GENUINE",
     "Close to the genuine threshold — recommend a manual re-check rather than an automatic decision."),
    (0.30, "ATYPICAL_VISUAL_PROFILE",
     "The face model leans manipulated. This may indicate a deepfake or replayed face, or capture conditions the "
     "model has not seen — not confirmed as either."),
    (0.0, "STRONG_PRESENTATION_ATTACK_INDICATORS", "The face model places this clearly on the manipulated side."),
)


def _face_band(score):
    for floor, label, description in _FACE_BANDS:
        if score >= floor:
            return label, description
    return _FACE_BANDS[-1][1], _FACE_BANDS[-1][2]


@router.post("/face-check")
async def face_check(image: UploadFile = File(...)):
    """Handle face liveness and deepfake detection requests."""
    if not image.filename:
        raise HTTPException(status_code=400, detail="No image file provided")

    os.makedirs("uploads", exist_ok=True)

    file_ext = os.path.splitext(image.filename)[1] or ".jpg"
    safe_name = f"face_{uuid4().hex}{file_ext}"
    file_path = os.path.join("uploads", safe_name)

    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await image.read())
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Failed to save uploaded image") from exc

    try:
        # Facial Liveness & Deepfake Analysis (no stored reference — analyzes the live capture itself)
        liveness_res = analyze_facial_liveness(file_path)
        save_copy(file_path, "image", "face")  # consented T3 collection, off unless labelled — see utils/collection.py

        if face_model.available():
            # Deployed approach (eval/results/face.md); the heuristic is kept as a reported comparison.
            res = face_model.assess(cv2.imread(file_path))
            details = {"model": "EfficientNet-B0 fine-tuned on FaceForensics++", "logit": res["logit"],
                       "heuristic_score": liveness_res["face_liveness_score"]}
            if not res["face_found"]:
                return {"module": "facial_deepfake_liveness", "face_liveness_score": None, "is_deepfake": None,
                        "liveness_status": "NO_FACE_DETECTED",
                        "liveness_status_description": "No face was detected in frame — face not evaluated.",
                        "details": details, "status": "success"}
            label, description = _face_band(res["face_liveness_score"])
            return {"module": "facial_deepfake_liveness", "face_liveness_score": res["face_liveness_score"],
                    "is_deepfake": res["face_liveness_score"] < face_model.FLAG_LINE, "liveness_status": label,
                    "liveness_status_description": description, "details": details, "status": "success"}

        return {
            "module": "facial_deepfake_liveness",
            "face_liveness_score": liveness_res["face_liveness_score"],
            "is_deepfake": liveness_res["is_deepfake"],
            "liveness_status": liveness_res["liveness_status"],
            "liveness_status_description": liveness_res["liveness_status_description"],
            "details": liveness_res["details"],
            "status": "success",
        }
    finally:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            pass


@router.post("/face-to-id-sync")
async def face_to_id_sync(
    live_image: UploadFile = File(...),
    id_document: UploadFile = File(...),
):
    """Match live wearable camera face against scanned ID document portrait photo."""
    os.makedirs("uploads", exist_ok=True)

    live_path = os.path.join("uploads", f"live_{uuid4().hex}.jpg")
    id_path = os.path.join("uploads", f"id_{uuid4().hex}.jpg")

    try:
        with open(live_path, "wb") as buffer:
            buffer.write(await live_image.read())
        with open(id_path, "wb") as buffer:
            buffer.write(await id_document.read())

        # Compare the live face with the ID presented in this same request only.
        try:
            from deepface import DeepFace
            res = DeepFace.verify(
                img1_path=live_path,
                img2_path=id_path,
                detector_backend=FACE_ID_DETECTOR,
                model_name="Facenet",
                enforce_detection=False,
            )
            similarity = max(0.0, min(1.0, 1.0 - (res.get("distance", 1.0) / 0.8)))
        except Exception as exc:
            # A failed match is "not evaluated", never a silent low score that would read as a hard fail.
            return {
                "module": "face_to_id_sync",
                "face_id_match_score": None,
                "verified_identity": None,
                "detail": f"Face-to-ID matching failed: {type(exc).__name__}",
                "status": "success",
            }

        score = _aligned(similarity)
        return {
            "module": "face_to_id_sync",
            "face_id_match_score": round(score, 4),
            "verified_identity": score > FLAG_LINE,
            "raw_similarity": round(similarity, 4),
            "detector": FACE_ID_DETECTOR,
            "status": "success",
        }
    finally:
        for p in (live_path, id_path):
            try:
                if os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass
