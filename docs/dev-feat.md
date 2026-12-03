# Dev-only verdict tools (testing UI states)

## Quick start

Follow the steps in order. Every command block starts from the **repo folder**, so you can copy it
as it is. Replace `C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses` with where you cloned the repo.

Commands are for a Windows laptop (PowerShell). On the phone (Termux) use `cd ~/Real-Time-Fraud-Detection-Smart-Glasses`
instead, `python` instead of `.venv\Scripts\python.exe`, `cp` instead of `copy`, and `nano` instead of `notepad`.

You'll use up to **3 terminals**: backend, gateway, dashboard. Keep each one open while it runs.

### Step 0: Get the code (once)

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
git fetch
git checkout dev-verdict-overrides
git pull
```

### Step 1: Set up the backend (once)

*Skip Steps 1 and 2 if you're using a teammate's backend, or only testing the verdict injector.*

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step 2: Start the backend (terminal 1)

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd backend
.venv\Scripts\activate
uvicorn app:app --host 0.0.0.0 --port 8000
```

Check it: open http://localhost:8000 in a browser. You should see a short JSON message.
Leave this terminal open.

### Step 3: Set up the gateway (once)

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd gateway
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy config.example.env .env
python -c "import secrets; print(secrets.token_urlsafe(24))"
notepad .env
```

In the `.env` that opens, set these and save:

- `DEVICE_TOKEN=` paste the random string the previous command printed
- `SERVER_URL=` the backend's address: `http://127.0.0.1:8000` if it runs on this laptop, otherwise
  `http://<backend-laptop-ip>:8000`
- `SERVER_API_KEY=` the backend's `FDS_API_KEY`, or leave it empty if the backend has none

### Step 4: Build the wearer app (once, and after every change to it)

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd wearer-app
npm install
npm run build
```

### Step 5: Start the gateway (terminal 2)

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd gateway
.venv\Scripts\python.exe main.py
```

It prints `gateway on http://0.0.0.0:8080 -> server ...`. Leave this terminal open.

### Step 6: Open the wearer app

- On the same machine: open http://localhost:8080
- On another device on the same network/hotspot: open `http://<gateway-ip>:8080`, then in the app
  tap **Settings** and set the gateway address to `http://<gateway-ip>:8080`

Find `<gateway-ip>` with `ipconfig` on Windows or `ifconfig` in Termux.

Tap the **Live** tab. The top bar shows Gateway (green), Server (green if the backend is up) and
Glasses (red until glasses connect, which is fine).

### Step 7: Turn on the dev feature (verdict injector)

1. In terminal 2, press **Ctrl+C** to stop the gateway.
2. Open the gateway settings:
   ```powershell
   cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
   cd gateway
   notepad .env
   ```
3. Add this line at the end, then save and close:
   ```
   DEV_FEAT=1
   ```
4. Start the gateway again (same terminal 2):
   ```powershell
   .venv\Scripts\python.exe main.py
   ```
5. Open http://localhost:8080/dev to check: if the page loads, the feature is on.

### Step 8: Push your own verdicts to the app

1. On any phone or laptop on the same network, open `http://<gateway-ip>:8080/dev`
   (or http://localhost:8080/dev on the gateway machine).
2. Press a **Quick preset** (for example **High risk**). It's sent straight away.
3. Or fill in **Custom verdict** (verdict, scenario, scores, threat match, offline, action text) and
   press **Send to app**.
4. Look at the wearer app: the verdict appears like any other verdict (nothing marks it as injected).
5. When finished, press **Remove all simulated verdicts from history**. This removes only the verdicts
   made on the `/dev` page.

### Step 9: Override what the dashboard shows (optional, terminal 3)

This changes only what the dashboard's Security page displays, in your browser only.

1. Set up the dashboard (once):
   ```powershell
   cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
   cd frontend
   npm install
   copy .env.example .env.local
   notepad .env.local
   ```
   Set `VITE_API_URL=` to the backend's address (same as `SERVER_URL` in Step 3) and
   `VITE_API_KEY=` to its key if it has one. Save and close.
2. Start the dashboard with overrides on:
   ```powershell
   cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
   cd frontend
   $env:VITE_DEV_OVERRIDES = '1'; npm run dev
   ```
   With the same switch on, the Security page also lists the verdicts you pushed from the gateway's
   `/dev` page (Step 8), mixed in with the backend's records and without any tag. They have no record
   hash (shown as `—`) because they are not in the audit chain. The gateway is read from
   `http://localhost:8080`; if it runs elsewhere (for example on the phone), start the dashboard with
   `$env:VITE_DEV_GATEWAY_URL = 'http://<gateway-ip>:8080'` as well. The page picks them up on its next
   refresh (every 15 seconds, or press **Refresh**).
3. Open http://localhost:5173/#security, click anywhere on the page, then press **Ctrl+Shift+A**.
4. Pick a verdict or type a percentage for any record. The page updates immediately. The value you
   typed replaces the server's (shown greyed out in the box).
5. Press **Reset all** when finished.

### Step 10: Turn everything off

1. Dashboard: press **Ctrl+C** in terminal 3, then close that terminal (so `VITE_DEV_OVERRIDES`
   is gone).
2. Gateway: press **Ctrl+C** in terminal 2, then turn the injector off:
   ```powershell
   cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
   cd gateway
   notepad .env
   ```
   Change `DEV_FEAT=1` to `DEV_FEAT=0`, save and close.
3. Backend: press **Ctrl+C** in terminal 1.

Always do this before filming the demo or taking official screenshots.

### Seeing your code changes

| You changed | Do this |
|---|---|
| `wearer-app/src/...` | `cd wearer-app`, `npm run build`, then reload the app page |
| `gateway/*.py` | Ctrl+C in terminal 2, then `.venv\Scripts\python.exe main.py` again |
| `gateway/dev_panel.html` | Just reload the `/dev` page |
| `frontend/src/...` | Nothing, the dashboard updates by itself |
| `backend/...` | Ctrl+C in terminal 1, then start it again (Step 2) |
| Any `.env` / `.env.local` | Restart that service |

### localhost:8080 vs localhost:5173 (same app, two ways to serve it)

| Address | Started by | Serves | Your edits show up |
|---|---|---|---|
| `localhost:8080` | the gateway (`main.py`) | the **built** app in `wearer-app/dist/` (what runs on the phone) | only after `npm run build` + reload |
| `localhost:5173` | `npm run dev` in `wearer-app/` | your **source** files in `wearer-app/src/` | immediately on save |

`npm run dev` only serves the UI. Verdicts, the WebSocket and the `/dev` injector still come from the
gateway, so keep the gateway running and in the app on 5173 set **Settings → gateway address** to
`http://localhost:8080`.

- Editing the UI: run both, work on 5173.
- Checking it as it really runs (or on the phone): `npm run build`, use 8080.

If the dashboard (`frontend/`) is already on 5173, the wearer app's `npm run dev` uses 5174 instead.
Use whatever address the terminal prints.

### Troubleshooting

**`[Errno 10048] error while attempting to bind on address ('0.0.0.0', 8080)`**
Another gateway is already running on port 8080, usually one you started in another terminal. Only
one can run at a time. Press **Ctrl+C** in the other terminal, or find and stop it:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen | Select-Object OwningProcess
Stop-Process -Id <the number it printed>
```

Then start `main.py` again. Tip: open http://localhost:8080/dev first. If it loads, a gateway with
the injector is already running and you don't need to start another.

**I changed the wearer app but nothing changed on localhost:8080**
The gateway serves the built copy, not `src/`. Rebuild and reload:

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd wearer-app
npm run build
```

Or use `npm run dev` (see the table above).

**I stopped everything but the app still opens on localhost:8080**
It's not running. The app has a service worker that keeps a copy of its screens in the browser, so it
still opens if the gateway restarts or the connection drops (on purpose: the wearer should never get a
blank page mid-call). The session is remembered in the browser's storage too.

You can tell it's dead from the top bar: **Gateway is red**, Server and Glasses are grey, and it says
**Reconnecting…**. No verdicts can arrive and `/dev` won't load. When you start the gateway again, the
same tab reconnects by itself within a few seconds.

To remove the saved copy: press **F12** → **Application** → **Storage** → **Clear site data**, then
reload.

**The `/dev` page shows "Not Found"**
The gateway was started without `DEV_FEAT=1`. Add it to `gateway/.env` and restart the gateway
(Step 7).

---

The rest of this document explains each tool in detail.

Two tools for testing how the **wearer app** and the **dashboard** look for each verdict, without
needing the glasses, a backend or real captures. Both are **off by default**, are **for development
only**, and **never touch the backend, its session log or the audit hash chain**.

| Tool | Where it shows | Who can use it | How to turn it on |
|---|---|---|---|
| **Verdict injector** (gateway) | Wearer app (live card, detail, history, notification), and the dashboard Security page when its dev switch is on | Any device on the same network/hotspot | `DEV_FEAT=1` in `gateway/.env` |
| **Override panel** (dashboard) | Dashboard → Security page | Only the browser it's opened in | `VITE_DEV_OVERRIDES=1` when running `npm run dev` |

Branch: `dev-verdict-overrides` (not for `main`, the demo video or the report).

---

## 1. Verdict injector (gateway → wearer app)

It's what `gateway/tools/fake_glasses.py` does, but with a web page and any values you like.

### Files

| File | What it is |
|---|---|
| `gateway/dev_feat.py` | The `/dev`, `/dev/inject` and `/dev/clear` routes, and how a verdict is built from your values |
| `gateway/dev_panel.html` | The control page served at `/dev` |
| `gateway/config.py`, `gateway/app.py`, `gateway/main.py` | Read the `DEV_FEAT` setting, add the routes only when it's on |
| `gateway/config.example.env` | Documents `DEV_FEAT=0` |
| `gateway/tests/test_gateway.py` | `DevFeatTests` (4 tests) |
| `wearer-app/src/hooks/useGateway.js` | Removes the injected verdicts from the screen when the `/dev` page clears them |

### Set it up

On whichever machine runs the gateway (the phone in Termux, or a laptop):

```bash
git fetch && git checkout dev-verdict-overrides && git pull
cd wearer-app && npm install && npm run build && cd ..
```

Add this line to `gateway/.env` (keep the rest of your `.env` as it is):

```
DEV_FEAT=1
```

Start the gateway as usual (`cd gateway && python main.py`). You should see:

```
```

### Use it

1. Open the wearer app as usual (`http://<gateway-ip>:8080/`) and go to the **Live** tab.
2. From any phone or laptop on the same network/hotspot, open **`http://<gateway-ip>:8080/dev`**.
   On the gateway device itself, `http://localhost:8080/dev` works too.
3. Either:
   - press a **Quick preset** (Trusted, Secondary check, High risk, Insufficient,
     High risk + known-bad number, Offline), which sends immediately, or
   - fill in **Custom verdict**: verdict, scenario, tick and slide the scores you want (overall risk,
     voice, face, document, face-to-ID), optional known-bad match (type, severity, note), offline
     flag, and your own action text, then press **Send to app**.
4. The verdict appears in the app straight away, with a notification and vibration if those are on.
5. **Remove all simulated verdicts from history** takes them out of the gateway's history and off the
   app screen. Verdicts from the real glasses are kept.

Find `<gateway-ip>` with `ifconfig` in Termux (the hotspot interface, often `ap0` or `wlan0`) or
`ipconfig` on Windows.

### How it works

```
any browser on the network
   │  POST /dev/inject  {verdict, scenario, scores…}
   ▼
gateway (dev_feat.py)
   │  builds a normal VerdictEvent and remembers its id
   │  adds it to the in-memory history, broadcasts it on /app/stream
   ▼
wearer app  ── shows it like any other verdict
```

- **No backend call.** The analysis server is never contacted, so nothing is scored, logged in
  `session_log.db` or added to the audit chain. `/sessions/verify` is unaffected.
- The event has the same shape as a real one (`events.py`), so the app renders it with the same code.
  If you leave the action text empty, it uses the backend's usual wording for that verdict and scenario.
- `risk_level` is derived from the verdict (Trusted → SAFE, Secondary → SUSPICIOUS,
  High risk → FRAUD), and each score's status (genuine / suspicious / fake) uses the backend's
  0.65 / 0.35 thresholds.
- Injected verdicts live only in the gateway's memory and are gone when it restarts.
- With `DEV_FEAT` unset or `0`, the routes don't exist at all (`/dev` returns 404).

You can also call it without the page:

```bash
curl -X POST http://<gateway-ip>:8080/dev/inject -H "Content-Type: application/json" \
  -d '{"verdict":"HIGH_RISK_IMPERSONATION","scenario":"video_call","risk_score":0.84,"voice":0.16,"face":0.22}'
```

Allowed values: `verdict` is one of `TRUSTED`, `NEEDS_SECONDARY_VERIFICATION`,
`HIGH_RISK_IMPERSONATION`, `INSUFFICIENT_EVIDENCE`; `scenario` is `video_call`, `voice_call` or
`in_person`; scores are 0–1. Anything else is rejected with 422.

### Test it

```bash
cd gateway && python -m unittest discover -s tests -v
```

22 tests. `DevFeatTests` checks that it's off by default, that injected verdicts are normal events
that never call the server, that the dashboard feed lists only injected verdicts, that bad values are
rejected, and that clearing removes only injected verdicts.

---

## 2. Override panel (dashboard Security page)

Edits the values the dashboard's Security page *displays*, to see how it renders each verdict state.

### Files

| File | What it is |
|---|---|
| `frontend/src/dev/overrides.js` | The override store (browser localStorage) and the hook that applies it to the records |
| `frontend/src/dev/DevOverridePanel.jsx` | The side panel |
| `frontend/src/components/SecurityView.jsx` | Passes the server's records through the overrides |
| `frontend/src/App.jsx` | Loads the panel only when the flag is on |

### Use it

From `frontend/`, in PowerShell:

```powershell
$env:VITE_DEV_OVERRIDES = '1'; npm run dev
```

Open `http://localhost:5173/#security`, click the page, and press **Ctrl+Shift+A**. For each of the
newest 20 records you can change the verdict, the overall risk and each check's score. The server's
value is shown greyed out. **Clear** (per field or per record) and **Reset all** undo the overrides.

Close that terminal afterwards so the variable doesn't carry into the next `npm run dev`.

### How it works

- Overrides are stored in that browser's localStorage (`fds.devOverrides.v1`) and applied on top of
  the records fetched from `/sessions`. Nothing is sent to the backend.
- Only that browser sees them. Other browsers, and the wearer app, show the real values.
- The **Audit chain** card still comes from the server's `/sessions/verify` and is never overridden.
- Without the flag, or in `npm run build`, the panel is not loaded and no overrides are read.

---

## Rules

- **Turn both off before filming the demo or taking screenshots for anything official**
  (`DEV_FEAT=0`, and no `VITE_DEV_OVERRIDES`). With `DEV_FEAT=1`, *anyone* on the network can
  push verdicts to the app.
- Simulated verdicts are not results. Don't report them as test outcomes.
- Don't merge this branch into `main`.
- Don't commit `.env`, `.env.local`, tokens or IP addresses.
