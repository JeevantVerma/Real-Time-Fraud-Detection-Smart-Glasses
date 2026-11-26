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
