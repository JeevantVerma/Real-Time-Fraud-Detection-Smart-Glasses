# Wearer App

The app the person wearing the glasses sees on their phone. It shows each verdict the moment it arrives, as a big coloured card plus a notification and vibration. It also lets the wearer say which kind of interaction is happening (video call, voice call or in person).

It is a mobile web app (React + Vite + Tailwind, the same stack as `frontend/`) that installs to the Android home screen as a PWA. The phone gateway serves the built app at `http://localhost:8080`.

**Privacy:** the app only ever receives scores and verdicts. It never receives or stores audio, images or ID photos. The only things it saves on the phone are its settings and the current session's ID and scenario.

## Screens

| Screen | What it does |
|---|---|
| **Session** | Three big buttons (Video call / Voice call / In person), plus an optional caller phone number and link / email domain. **Start** sends `POST /app/session`. |
| **Live** (main) | The latest verdict as one big card in the verdict colour, with the recommended action, time and scenario. Under it are a chip per module (checked or not, and its status), a "⚠ Offline verdict from glasses" badge, and a red "Known-bad indicator" banner when there is a threat-intel match. Tap the card for scores. |
| **History** | Past verdicts, newest first (`GET /app/history` plus anything received live), with a filter by verdict. Tap one for details. |
| **Settings** | Gateway address (default `http://localhost:8080`) with a connection test, notifications on/off, vibration on/off, and a test alert. |
| **Status bar** (every screen) | Gateway / server / glasses health and the stream state (Live / Reconnecting…). |

| Verdict | Colour | Vibration (ms) |
|---|---|---|
| Trusted | green | `[100]` |
| Needs secondary verification | amber | `[200, 100, 200]` |
| High-risk impersonation | red | `[300, 100, 300, 100, 300]` |
| Insufficient evidence | grey | `[100, 100, 100]` |

## Run it (development)

Two terminals, both in `wearer-app/`:

```powershell
python mock/mock_gateway.py
```
```powershell
npm install
npm run dev
```

Open http://localhost:5173. The mock pushes a new verdict every 10 s and cycles through all four verdicts, some offline and some with a threat-intel match. Add `--interval 5` to make it faster. It needs `fastapi` and `uvicorn[standard]` (`pip install -r mock/requirements.txt`).

## Build (what the gateway serves)

```powershell
npm run build
```

The output goes to `dist/`. The real gateway serves that folder. The mock also serves `dist/` at http://localhost:8080 when it exists, so you can try the built PWA exactly as the gateway will serve it.

## Test on an Android phone

Notifications and the service worker need a secure origin. `localhost` counts; `http://192.168.x.x` does not.

1. Run the mock on all interfaces: `python mock/mock_gateway.py --host 0.0.0.0`. Windows may ask to allow Python through the firewall.
2. On the phone (same Wi-Fi), in Chrome, open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`. Add `http://<laptop-ip>:8080`, enable it and relaunch Chrome. **Use this for testing only**, and turn it off afterwards.
3. Open `http://<laptop-ip>:8080`. Tap **Allow** on the "Turn on alerts" card, then go to Settings → **Send a test alert**.
4. Chrome menu → **Add to Home screen** installs it.

Vibration works only after you have tapped the page once.

With the real gateway (from 1 Dec) none of this is needed: it serves the app at `http://localhost:8080` on the phone itself. If it runs somewhere else, change the address in Settings.

## Interface with the gateway

Fixed by the brief (section 2). All bodies are JSON.

| Method | Path | Used for |
|---|---|---|
| `POST` | `/app/session` | Start a session: `{scenario, caller_number, caller_link}` |
| `GET` | `/app/status` | Status bar, polled every 5 s |
| `GET` | `/app/history?limit=50` | History screen; also seeds the Live screen on start |
| WebSocket | `/app/stream` | `{"type": "verdict" \| "status", "data": …}`; reconnects every 3 s if it drops |

## Files

```
wearer-app/
├── mock/mock_gateway.py      mock of the gateway's app interface (FastAPI, port 8080)
├── public/                   manifest, service worker (sw.js), icons
└── src/
    ├── App.jsx               tabs, settings, session, alert wiring
    ├── hooks/useGateway.js   WebSocket + auto-reconnect, status poll, latest verdict
    ├── lib/                  api client, verdict colours/vibration, notifications, storage
    ├── components/           status bar, verdict card, module chips, threat banner, nav
    └── screens/              Live, Session, History, Settings, verdict detail
```

## Known limits

- Notifications use the service worker (`registration.showNotification`), because Android Chrome does not allow `new Notification()` from a page. Embedded or in-app browsers that block service workers fall back to the page-level API, which desktop browsers accept.
- No dark mode yet (a nice-to-have in the brief).
