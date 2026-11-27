"""Calls to the analysis server, with retry and back-off.

Uploads are passed through as bytes held in memory; nothing is written to disk.
"""

import asyncio
import logging
from typing import Optional, Sequence

import httpx

log = logging.getLogger("gateway.server")

RETRY_DELAYS = (1.0, 2.0)  # two retries: wait 1 s, then 2 s
ANALYSIS_TIMEOUT = 60.0     # face-to-ID loads its model on the first call
CONNECT_TIMEOUT = 3.0       # fail fast when the server can't be reached at all
HEALTH_TIMEOUT = 3.0
_RETRY_STATUS = {502, 503, 504}


class ServerUnreachable(Exception):
    """The server could not be reached (or kept failing with 502/503/504) after all retries."""


class ServerError(Exception):
    """The server answered, but with an error (bad request, wrong API key, ...)."""

    def __init__(self, status: int, detail: str):
        super().__init__(f"HTTP {status}: {detail}")
        self.status = status
        self.detail = detail


def _detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        return str(body.get("detail", body)) if isinstance(body, dict) else str(body)
    except ValueError:
        return resp.text[:200]


class ServerClient:
    def __init__(self, base_url: str, api_key: Optional[str] = None, verify=True,
                 transport: Optional[httpx.AsyncBaseTransport] = None,
                 retry_delays: Sequence[float] = RETRY_DELAYS):
        headers = {"X-API-Key": api_key} if api_key else {}
        self.retry_delays = tuple(retry_delays)
        self.client = httpx.AsyncClient(base_url=base_url, headers=headers, verify=verify,
                                        timeout=httpx.Timeout(ANALYSIS_TIMEOUT, connect=CONNECT_TIMEOUT),
                                        transport=transport)

    async def close(self):
        await self.client.aclose()

    async def _post(self, path: str, **kwargs) -> dict:
        last_error = "unknown error"
        for attempt in range(len(self.retry_delays) + 1):
            if attempt:
                await asyncio.sleep(self.retry_delays[attempt - 1])
            try:
                resp = await self.client.post(path, **kwargs)
            except httpx.TransportError as exc:
                last_error = type(exc).__name__
                log.warning("%s: %s (attempt %d)", path, last_error, attempt + 1)
                continue
            if resp.status_code in _RETRY_STATUS:
                last_error = f"HTTP {resp.status_code}"
                log.warning("%s: %s (attempt %d)", path, last_error, attempt + 1)
                continue
            if resp.status_code >= 400:
                raise ServerError(resp.status_code, _detail(resp))
            return resp.json()
        raise ServerUnreachable(f"{path}: {last_error}")

    async def healthy(self) -> bool:
        """GET / with a short timeout and no retries (polled every few seconds)."""
        try:
            resp = await self.client.get("/", timeout=HEALTH_TIMEOUT)
            return resp.status_code < 500
        except httpx.TransportError:
            return False

    # ---- analysis endpoints -------------------------------------------------
    async def voice_features(self, features: dict) -> dict:
        return await self._post("/voice-features", json=features)

    async def voice_check(self, wav: bytes) -> dict:
        return await self._post("/voice-check", files={"audio": ("voice.wav", wav, "audio/wav")})

    async def face_check(self, jpeg: bytes) -> dict:
        return await self._post("/face-check", files={"image": ("frame.jpg", jpeg, "image/jpeg")})

    async def document_check(self, jpeg: bytes) -> dict:
        return await self._post("/document-check", files={"document": ("document.jpg", jpeg, "image/jpeg")})

    async def face_to_id(self, live_jpeg: bytes, id_jpeg: bytes) -> dict:
        return await self._post("/face-to-id-sync", files={
            "live_image": ("live.jpg", live_jpeg, "image/jpeg"),
            "id_document": ("id.jpg", id_jpeg, "image/jpeg"),
        })

    async def risk_score(self, payload: dict) -> dict:
        return await self._post("/risk-score", json=payload)
