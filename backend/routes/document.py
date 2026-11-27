"""Document verification and tampering detection routes."""

# Standard library imports
import os
from uuid import uuid4

# Third-party imports
from fastapi import APIRouter, File, UploadFile, HTTPException

# Local application imports
from utils import document_model
from utils.anti_spoofing import analyze_document_authenticity
from utils.collection import save_copy

# Create a router for document-related endpoints
router = APIRouter()


# Graded labels for the deployed document model's 0–1 score (names the dashboard already uses).
_DOC_BANDS = (
    (0.65, "LIKELY_AUTHENTIC", "Compression-error pattern is consistent with an unedited document."),
    (0.50, "BORDERLINE_REVIEW_RECOMMENDED",
     "Close to the authenticity threshold — recommend a manual re-check rather than an automatic decision."),
    (0.30, "ATYPICAL_COMPRESSION_PROFILE",
     "Error-level pattern leans edited. This may indicate localized digital editing — not confirmed as tampering."),
    (0.0, "STRONG_TAMPERING_INDICATORS", "The document model places this clearly on the edited side."),
)


def _doc_band(score):
    for floor, label, description in _DOC_BANDS:
        if score >= floor:
            return label, description
    return _DOC_BANDS[-1][1], _DOC_BANDS[-1][2]


@router.post("/document-check")
async def document_check(document: UploadFile = File(...)):
    """Handle ID card and official document forgery & tampering checks."""
    if not document.filename:
        raise HTTPException(status_code=400, detail="No document image provided")

    os.makedirs("uploads", exist_ok=True)

    file_ext = os.path.splitext(document.filename)[1] or ".jpg"
    safe_name = f"doc_{uuid4().hex}{file_ext}"
    file_path = os.path.join("uploads", safe_name)

    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await document.read())
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Failed to save document file") from exc

    try:
        # Perform Error Level Analysis (ELA) and face crop extraction
        doc_res = analyze_document_authenticity(file_path)
        if "ela_std" in doc_res["details"]:
            # Deployed approach (eval/results/document.md); the hand-set ELA score is kept as a comparison.
            d = doc_res["details"]
            model = document_model.assess(d["ela_std"], d["ela_mean"])
            label, description = _doc_band(model["doc_authenticity_score"])
            doc_res = dict(doc_res, doc_authenticity_score=model["doc_authenticity_score"],
                           is_tampered=model["is_tampered"], authenticity_status=label,
                           authenticity_status_description=description,
                           details=dict(d, model=model["model"], model_score=model["model_score"],
                                        heuristic_score=doc_res["doc_authenticity_score"]))
        save_copy(file_path, "image", "doc")  # consented T3 collection, off unless labelled — see utils/collection.py

        return {
            "module": "document_verification",
            "doc_authenticity_score": doc_res["doc_authenticity_score"],
            "is_tampered": doc_res["is_tampered"],
            "authenticity_status": doc_res["authenticity_status"],
            "authenticity_status_description": doc_res["authenticity_status_description"],
            "document_type": doc_res["document_type"],
            "has_id_portrait": doc_res.get("has_id_portrait", False),
            "details": doc_res["details"],
            "status": "success",
        }
    finally:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            pass
