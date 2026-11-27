"""FastAPI application entry point."""

# Standard library imports
import hmac
import os

# Third-party imports
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Local application imports
from routes.face import router as face_router
from routes.voice import router as voice_router
from routes.document import router as document_router
from routes.risk import router as risk_router

# Initialize FastAPI app
app = FastAPI(title="Real-Time Smart Glasses AI Fraud Detection Engine", version="1.0.0")

# Ensure uploads directory exists on startup
os.makedirs("uploads", exist_ok=True)

# Enable CORS for local frontend & gateway development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API-key authentication (security layer). Off unless FDS_API_KEY is set, so local
# development and the direct glasses->server path keep working; the gateway and the
# dashboard send the key as the X-API-Key header when it is on.
API_KEY = os.environ.get("FDS_API_KEY")
_OPEN_PATHS = {"/", "/docs", "/redoc", "/openapi.json"}


@app.middleware("http")
async def require_api_key(request: Request, call_next):
    if API_KEY and request.method != "OPTIONS" and request.url.path not in _OPEN_PATHS:
        if not hmac.compare_digest(request.headers.get("x-api-key", ""), API_KEY):
            return JSONResponse(status_code=401, content={"detail": "Missing or invalid API key"})
    return await call_next(request)


# Load the face model (TorchScript + MTCNN) in the background at startup, so the first
# live check isn't delayed by ~25 s of loading and warm-up.
@app.on_event("startup")
def _warm_up_models():
    import threading

    def warm():
        try:
            import numpy as np
            from utils import face_model
            if face_model.available():
                face_model.assess(np.zeros((480, 640, 3), dtype=np.uint8))
                print("[startup] face model ready")
        except Exception as exc:  # never block startup on a model problem
            print(f"[startup] face model warm-up failed: {exc}")
        try:
            # Face-to-ID loads FaceNet + MTCNN on its first call (~15 s), which alone would blow
            # the phone gateway's 17 s cycle budget — load them now on a blank pair of images.
            import numpy as np
            from deepface import DeepFace
            from routes.face import FACE_ID_DETECTOR
            blank = np.zeros((160, 160, 3), dtype=np.uint8)
            DeepFace.verify(img1_path=blank, img2_path=blank, detector_backend=FACE_ID_DETECTOR,
                            model_name="Facenet", enforce_detection=False)
            print("[startup] face-to-ID model ready")
        except Exception as exc:
            print(f"[startup] face-to-ID warm-up failed: {exc}")

    threading.Thread(target=warm, daemon=True).start()


# Include modular routers
app.include_router(face_router)
app.include_router(voice_router)
app.include_router(document_router)
app.include_router(risk_router)


@app.get("/")
def root():
    """Root health check endpoint."""
    return {
        "message": "Real-Time Fraud Detection Smart Glasses AI Cloud Engine Running",
        "version": "1.0.0",
        "architecture": "Edge-Gateway-Cloud (ESP32-S3 TinyML Enabled)",
    }
