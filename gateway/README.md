# Phone Gateway

A small Python service (FastAPI + uvicorn + httpx) that runs on the wearer's phone in Termux, or unchanged on a laptop. It sits between the glasses and the analysis server, and serves the wearer app.

```
glasses ──/edge/cycle──▶ gateway ──X-API-Key──▶ analysis server (backend/)
                            │
                            └──/app/* + the built app──▶ wearer app (phone browser / PWA)
```

For each glasses cycle it forwards the parts it received to the server in parallel, calls `/risk-score` with the scores and the current session, turns the answer into a verdict event, pushes that event to the wearer app, and answers the glasses.

**Privacy:** images and audio only pass through memory for the length of one request. They are never written to disk or logged. The session, including the caller's number and link, is kept in memory only and is never logged. History holds verdict events only (scores, verdicts, threat-intel matches), and only the last 50.

## Setup on a laptop

From `gateway/`:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy config.example.env .env
```

Edit `.env`. At minimum, set `DEVICE_TOKEN` to a long random string:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(24))"
```

Build the wearer app once, so the gateway has something to serve:

```powershell
cd ..\wearer-app; npm install; npm run build; cd ..\gateway
```

Start the analysis server (another terminal, from `backend/`):

```powershell
$env:FDS_API_KEY = "some-key"; uvicorn app:app --port 8000
```

Then set `SERVER_API_KEY=some-key` in `.env` (or leave both unset to run without a key), and run:

```powershell
.venv\Scripts\python.exe main.py
```

Open http://localhost:8080 for the wearer app. Its status bar should show Gateway, Server and Glasses.

## Setup on the phone (Termux)

Install Termux from F-Droid (the Play Store build is outdated). Then, in Termux:

```sh
pkg update && pkg install python git nodejs
git clone https://github.com/JeevantVerma/Real-Time-Fraud-Detection-Smart-Glasses.git
cd Real-Time-Fraud-Detection-Smart-Glasses/wearer-app && npm install && npm run build
cd ../gateway
pip install -r requirements.txt
cp config.example.env .env      # then edit it: nano .env
python main.py
```

- If `pip` fails while building `pydantic-core`, install Rust first (`pkg install rust`) and run `pip install -r requirements.txt` again. It takes a while on a phone.
- Instead of building the app on the phone, you can copy a `dist/` folder built on the laptop and point `APP_DIST` at it.
- Open `http://localhost:8080` in Chrome on the phone. `localhost` counts as a secure origin, so notifications and the home-screen install work without any flags.
- Keep Termux running in the background. Pull down its notification and tap **Acquire wakelock**, or Android may stop it when the screen turns off.
- The glasses reach the gateway at the phone's hotspot address (usually `http://192.168.43.1:8080` or similar; check with `ifconfig` in Termux).

## Settings (`.env`)

Only `config.example.env` is committed; `.env` is git-ignored. Real environment variables override the file.

| Setting | Meaning |
|---|---|
| `SERVER_URL` | Analysis server address (default `http://127.0.0.1:8000`) |
| `SERVER_API_KEY` | Sent as `X-API-Key` on every server call; must match the server's `FDS_API_KEY` |
| `SERVER_CA_CERT` | PEM file of the CA for an HTTPS server with a self-signed certificate (empty = system CAs) |
| `SERVER_INSECURE_DEV` | `1` = don't verify the server's certificate. **Development only** |
| `DEVICE_TOKEN` | Shared secret with the glasses (`X-Device-Token`). Required; the gateway won't start without it |
| `APP_DIST` | Path to `wearer-app/dist` (relative paths are relative to the `.env` file) |
| `HOST` | `0.0.0.0` (default) so the glasses can reach it |
| `PORT` | Default `8080` |

## Interfaces

### Wearer app (unchanged from the wearer-app brief §2)

| Method | Path | |
|---|---|---|
| `POST` | `/app/session` | `{scenario, caller_number, caller_link}` → `{session_id, scenario, started_at}`. In memory only |
| `GET` | `/app/status` | `{gateway, server_reachable, glasses_connected, last_seen}` |
| `GET` | `/app/history?limit=50` | `{verdicts: [...]}`, newest first, last 50 kept |
| WebSocket | `/app/stream` | `{"type": "verdict" \| "status", "data": ...}` |

`server_reachable` comes from polling `GET {SERVER_URL}/` every 5 s (and from each cycle's result). `glasses_connected` is true if the glasses called within the last 30 s.

### Glasses

Every request needs the `X-Device-Token` header; otherwise the answer is `401`, and the body is not read.

`GET /edge/ping` → `{"ok": true, "scenario": "in_person"}` (`scenario` is the wearer app's current session, or `null`; it is also returned with every `/edge/cycle` verdict). When it is `in_person`, the glasses take the face, light the LED for 3 s while the wearer holds up the ID card, take the ID, and send both in one cycle.

`POST /edge/cycle` (multipart, every part optional, at most 8 MB in total):

| Part | Forwarded to |
|---|---|
| `voice_features`: JSON `{high_frequency_ratio, spectral_centroid_std, energy_variance, rms, device_liveness_score}` | `POST /voice-features` |
| `voice_audio`: WAV (raw test mode) | `POST /voice-check` (field `audio`) |
| `image`: JPEG, with `kind` = `face` (default) or `document`, plus `sharpness`, `brightness` | `POST /face-check` (field `image`) or `POST /document-check` (field `document`) |
| `id_document`: JPEG of the ID card, sent together with `image` | `POST /face-to-id-sync` (fields `live_image`, `id_document`) only. In person, face-to-ID is the required check. The ID is not document-checked: the ELA tamper model flags genuine printed cards, so document tamper detection is future work. When an `id_document` is sent, a `kind=document` image is not document-checked either |

Then `POST /risk-score` with the scores that came back (missing or null ones left out) and the session's `scenario`, `caller_number` and `caller_link`.

Answer: `{"verdict", "risk_level", "recommended_action", "offline", "id"}`.

How the verdict event is built:
- `risk_score` = `fraud_risk_score`; `verdict`, `recommended_action` and `threat_intel` are taken straight from the server.
- For each module, `checked` means a score came back, and `status` is `genuine` (≥ 0.65), `suspicious` (0.35–0.65) or `fake` (< 0.35). `source` is `glasses` for voice scored from `voice_features`, otherwise `server`.
- If `voice_features` and `voice_audio` both arrive, the `voice_features` score wins.
- If no score came back at all (for example, no speech) and no session has been started, the verdict is `INSUFFICIENT_EVIDENCE` without calling `/risk-score`.

**Slow checks:** the glasses wait 20 s for an answer (`firmware/src/gateway.cpp`), so a cycle never takes longer than 17 s. The server checks get 14 s of that; any check still running then is left out as "not checked", and the verdict is built from the ones that finished (3 s are kept for `/risk-score`). A slow check does not mark the server unreachable. Only if *no* check came back in time, or `/risk-score` itself doesn't answer, does the cycle fall back to the offline verdict below.

**Server unreachable:** each call is retried twice (after 1 s, then 2 s), with a 3 s connect timeout. If it is still down and `voice_features` carried a `device_liveness_score`, the gateway emits an offline verdict from that score alone (`offline: true`, voice `source: glasses`). It uses the server's own thresholds for one voice score (`events.offline_verdict`) and ignores the scenario's other required checks. Without a device score, the glasses get `503` and no verdict is emitted.

**Server error** (for example, a wrong API key): the glasses get `502` with the server's message. This is not treated as offline.

## Testing

Unit tests, against a stub server (no backend needed):

```powershell
python -m unittest discover -s tests -v
```

End to end, with the real backend and gateway running as above:

```powershell
python tools/fake_glasses.py --session video_call --count 3 --interval 5
python tools/fake_glasses.py --preset spoof
python tools/fake_glasses.py --image path\to\face.jpg
python tools/fake_glasses.py --image path\to\face.jpg --id-document path\to\mock_id.jpg --session in_person
```

Each verdict should appear live in the wearer app. Presets: `genuine`, `spoof`, `borderline`, `silent` (no speech, so voice is not scored). Stop the backend to see the offline path: `genuine`/`spoof` carry a device score, so you get an offline verdict once the retries run out: about 3 s plus connection time (about 10 s on Windows, where each refused connection itself takes about 2 s). Use only photos and recordings of people who agreed to it.

## Files

```
gateway/
├── main.py              entry point (reads .env, starts uvicorn)
├── app.py               routes: /app/*, /edge/*, the built app
├── server_client.py     calls to the analysis server, retry + back-off
├── events.py            verdict events, offline verdict
├── config.py            .env loading
├── config.example.env   settings template (copy to .env)
├── tools/fake_glasses.py
└── tests/test_gateway.py
```

## Known limits

- The `/app/*` interface has no authentication (as in the brief). With `HOST=0.0.0.0`, anyone on the phone's hotspot can see verdicts or start a session. Only the glasses should be on that hotspot.
- History and the session are lost when the gateway restarts. That is intended (nothing is stored), but the app's history then starts empty.
- Tested in Termux on an Android phone (OnePlus Nord 3, 3 Dec 2026) and with the real glasses over the phone's hotspot (4 Dec 2026). The wearer app is a web page, so a verdict pushed while Chrome is in the background only shows when the app is brought back to the screen.
