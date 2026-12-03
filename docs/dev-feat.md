# Dev-only verdict tools (testing UI states)

## Quick start: one laptop

Everything on one Windows laptop. For testing with phones over a hotspot, see
[Phone testing](#phone-testing-over-a-hotspot) below.

Each step is marked **(first time only)** or **(always)**. After the first time, do only the
**(always)** steps.

Follow the steps in order. Every command block starts from the **repo folder**, so you can copy it
as it is. Replace `C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses` with where you cloned the repo.

Commands are for a Windows laptop (PowerShell). On the phone (Termux) use `cd ~/Real-Time-Fraud-Detection-Smart-Glasses`
instead, `python` instead of `.venv\Scripts\python.exe`, `cp` instead of `copy`, and `nano` instead of `notepad`.

You'll use up to **3 terminals**: backend, gateway, dashboard. Keep each one open while it runs.

### Step 0: Get the code

**(first time only)** After that, run `git pull` on this branch to get updates.

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
git fetch
git checkout dev-feats
git pull
```

### Step 1: Set up the backend

**(first time only)**

*Skip Steps 1 and 2 if you're using a teammate's backend, or only testing the verdict injector.*

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step 2: Start the backend (terminal 1)

**(always)**

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd backend
.venv\Scripts\activate
uvicorn app:app --host 0.0.0.0 --port 8000
```

Check it: open http://localhost:8000 in a browser. You should see a short JSON message.
Leave this terminal open.

### Step 3: Set up the gateway

**(first time only)**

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

### Step 4: Build the wearer app

**(first time only)**, and again after every change to `wearer-app/` (yours or from `git pull`).

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd wearer-app
npm install
npm run build
```

### Step 5: Start the gateway (terminal 2)

**(always)**

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd gateway
.venv\Scripts\python.exe main.py
```

It prints `gateway on http://0.0.0.0:8080 -> server ...`. Leave this terminal open.

### Step 6: Open the wearer app

**(always)**

- On the same machine: open http://localhost:8080
- On another device on the same network/hotspot: open `http://<gateway-ip>:8080`, then in the app
  tap **Settings** and set the gateway address to `http://<gateway-ip>:8080`

Find `<gateway-ip>` with `ipconfig` on Windows or `ifconfig` in Termux.

Tap the **Live** tab. The top bar shows Gateway (green), Server (green if the backend is up) and
Glasses (red until glasses connect, which is fine).

### Step 7: Turn on the dev feature (verdict injector)

**(first time only)** `DEV_FEAT=1` stays in `.env` until you change it.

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

**(always)**

1. On any phone or laptop on the same network, open `http://<gateway-ip>:8080/dev`
   (or http://localhost:8080/dev on the gateway machine).
2. Under **Video call**, **Voice call** or **In person**, press a preset (for example
   **High risk: deepfake**). It's sent straight away with new random values each time, and the line
   under the presets shows what was sent. See [The presets](#the-presets) for the full list.
3. Or fill in **Custom verdict** (verdict, scenario, scores, threat match, offline, action text) and
   press **Send to app**.
4. Look at the wearer app: the verdict appears like any other verdict (nothing marks it as injected).
5. When finished, press **Remove all simulated verdicts from history**. This removes only the verdicts
   made on the `/dev` page.

### Step 9: Override what the dashboard shows (optional, terminal 3)

**(optional)** Part 1 is **first time only**; parts 2 to 5 are **always**.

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

**(always)** when you finish.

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

---

## Phone testing over a hotspot

Three devices, all joined to **the same hotspot**:

| Device | Who | What runs on it |
|---|---|---|
| **Gateway phone** | you | Termux running the gateway; the wearer app in Chrome (if you want to watch it) |
| **Backend laptop** | Jeevant | the backend (analysis server) |
| **Injector phone** | a teammate | Chrome open on the gateway's `/dev` page, to push verdicts |
| Dashboard laptop (optional) | anyone | the dashboard, to see the verdicts on the Security page |

The injector doesn't need the backend at all; the backend is there so the app's Server light is green
and so real glasses cycles and the dashboard work.

Each step is marked **(first time only)** or **(always)**.

### P1: Hotspot

**(always)**

1. Turn on a phone's hotspot (any one of the phones; the gateway phone works well). If the glasses
   will join too, set the band to **2.4 GHz** (the ESP32 can't see 5 GHz).
2. Connect every device to it: the gateway phone (unless it *is* the hotspot), Jeevant's laptop, the
   teammate's phone, and the dashboard laptop if used.
3. On laptops, turn off any VPN (e.g. Cloudflare WARP).

### P2: Backend on Jeevant's laptop

**(always)** Jeevant runs:

```powershell
cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
cd backend
.venv\Scripts\activate
uvicorn app:app --host 0.0.0.0 --port 8000
```

Then he:

1. Checks it listens on all addresses: `netstat -an | findstr ":8000"` should show `0.0.0.0:8000`.
2. Finds his laptop's IP on the hotspot with `ipconfig` (the Wi-Fi adapter's IPv4 address). This is
   `<backend-ip>`.
3. **(first time only)** If the network is "Public", allows port 8000 through the Windows Firewall
   (an admin PowerShell, run by the laptop's owner):
   ```powershell
   New-NetFirewallRule -DisplayName "FraudDetection Backend 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
   ```

Check from another device on the hotspot: open `http://<backend-ip>:8000` in a browser. You should see
a short JSON message.

### P3: Set up the gateway phone (Termux)

**(first time only)**

1. Install **Termux from F-Droid** (not the Play Store build).
2. In Termux:
   ```bash
   pkg upgrade -y
   pkg install -y python git nodejs rust binutils
   ```
   Keep the default answer if `pkg upgrade` asks about config files.
3. Get the code (the repo is private: use your GitHub username and a **personal access token** with
   `repo` scope as the password, not your account password):
   ```bash
   cd ~
   git clone https://github.com/YuvanshPathak/Real-Time-Fraud-Detection-Smart-Glasses.git
   cd ~/Real-Time-Fraud-Detection-Smart-Glasses
   git checkout dev-feats
   ```
   **Already have Jeevant's repo cloned on the phone?** Add this fork instead of cloning again:
   ```bash
   cd ~/Real-Time-Fraud-Detection-Smart-Glasses
   git remote add yuvansh https://github.com/YuvanshPathak/Real-Time-Fraud-Detection-Smart-Glasses.git
   git fetch yuvansh
   git checkout -b dev-feats yuvansh/dev-feats
   ```
4. Install the gateway's packages (building `pydantic-core` takes a while on a phone):
   ```bash
   cd ~/Real-Time-Fraud-Detection-Smart-Glasses/gateway
   export ANDROID_API_LEVEL=$(getprop ro.build.version.sdk)
   pip install -r requirements.txt
   ```
5. Build the wearer app:
   ```bash
   cd ~/Real-Time-Fraud-Detection-Smart-Glasses/wearer-app
   npm install
   npm run build
   ```
6. Create the gateway settings:
   ```bash
   cd ~/Real-Time-Fraud-Detection-Smart-Glasses/gateway
   cp config.example.env .env
   python -c "import secrets; print(secrets.token_urlsafe(24))"
   nano .env
   ```
   Set these, then save (**Ctrl+O**, **Enter**) and exit (**Ctrl+X**):
   - `SERVER_URL=http://<backend-ip>:8000` (Jeevant's laptop, from P2)
   - `DEVICE_TOKEN=` the random string the previous command printed
   - `HOST=0.0.0.0` and `PORT=8080` (already the defaults)
   - `DEV_FEAT=1`

### P4: Start the gateway on the phone

**(always)**

```bash
cd ~/Real-Time-Fraud-Detection-Smart-Glasses
git pull
cd gateway
python main.py
```

- If `git pull` brought changes to `wearer-app/`, rebuild first: `cd ../wearer-app && npm run build && cd ../gateway`.
- If Jeevant's IP changed since last time, update `SERVER_URL` in `.env` (`nano .env`) before starting.
- Pull down the Termux notification and tap **Acquire wakelock**, so Android doesn't stop the gateway
  when the screen turns off.
- Find the phone's IP on the hotspot: open a second Termux session (swipe from the left edge, **New
  session**) and run `ifconfig`. Use the `inet` address of `wlan0`, or of `ap0` if this phone is the
  hotspot. This is `<gateway-ip>`.

### P5: Open the wearer app

**(always)**

- On the gateway phone itself: open **http://localhost:8080** in Chrome.
- On any other device: open `http://<gateway-ip>:8080`, then in the app tap **Settings** and set the
  gateway address to `http://<gateway-ip>:8080`.

Go to the **Live** tab. Gateway and Server should be green (Server needs Jeevant's backend from P2).
Glasses stays red unless the glasses are on, which is fine.

### P6: Inject from the teammate's phone

**(always)**

1. On the teammate's phone (on the same hotspot), open **`http://<gateway-ip>:8080/dev`** in Chrome.
2. Press presets under **Video call**, **Voice call** or **In person**, or use **Custom verdict**.
3. Watch the verdicts arrive on the wearer app (P5).
4. When finished, press **Remove all simulated verdicts from history**.

### P7: Dashboard (optional, any laptop on the hotspot)

1. **(first time only)** Set up the dashboard as in Step 9, part 1, with
   `VITE_API_URL=http://<backend-ip>:8000` in `frontend/.env.local`.
2. **(always)** Start it, pointing at Jeevant's backend and your phone's gateway:
   ```powershell
   cd C:\path\to\Real-Time-Fraud-Detection-Smart-Glasses
   cd frontend
   $env:VITE_DEV_OVERRIDES = '1'; $env:VITE_DEV_GATEWAY_URL = 'http://<gateway-ip>:8080'; npm run dev
   ```
3. Open http://localhost:5173/#security. Injected verdicts show up on the next refresh (15 seconds,
   or press **Refresh**).

### P8: Turn it off

**(always)** when you finish.

1. Teammate: close the `/dev` page.
2. Gateway phone: press **Ctrl+C** in Termux (on the Termux keyboard row: **CTRL**, then **c**), then
   release the wakelock from the Termux notification. Before a demo, also set `DEV_FEAT=0` in
   `gateway/.env` (`nano .env`).
3. Jeevant: press **Ctrl+C** in the backend terminal.
4. Dashboard laptop: **Ctrl+C**, then close that terminal.

### Phone troubleshooting

| Problem | Fix |
|---|---|
| `/dev` doesn't open on the teammate's phone | Both phones on the same hotspot? Right `<gateway-ip>` (it changes between sessions)? Gateway still running in Termux? |
| App shows **Server** red | `SERVER_URL` in the phone's `.env` must be Jeevant's current IP; his backend must run with `--host 0.0.0.0`; firewall rule (P2); VPN off on his laptop |
| Verdicts stop arriving after the phone screen turns off | Acquire the Termux wakelock; keep Chrome's battery setting unrestricted |
| App on the phone stops updating after switching apps | Come back to the tab and reload it |
| `git clone` asks for a password and fails | Use a GitHub personal access token as the password |
| `pip install` fails building `pydantic-core` | `pkg install rust binutils`, run the `export ANDROID_API_LEVEL=...` line, and try again |
| Node says `CANNOT LINK EXECUTABLE` | Run `pkg upgrade -y` |

---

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

Branch: `dev-feats` (not for `main`, the demo video or the report).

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
git fetch && git checkout dev-feats && git pull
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
   - press a preset under **Video call**, **Voice call** or **In person** (see the list below),
     which sends immediately with new random values, or
   - fill in **Custom verdict**: verdict, scenario, tick and slide the scores you want (overall risk,
     voice, face, document, face-to-ID), optional known-bad match (type, severity, note), offline
     flag, and your own action text, then press **Send to app**.
4. The verdict appears in the app straight away, with a notification and vibration if those are on.
5. **Remove all simulated verdicts from history** takes them out of the gateway's history and off the
   app screen. Verdicts from the real glasses are kept.

### The presets

Each scenario has its own presets, using the checks that scenario needs (the backend's
`SCENARIO_REQUIREMENTS`). Every press draws new random values inside the range for that result.

| Video call (voice + face) | Voice call (voice) | In person (ID document + face-to-ID) |
|---|---|---|
| Trusted: both genuine | Trusted: voice genuine | Trusted: both genuine |
| Secondary check: one of the two suspicious | Secondary check: voice suspicious | Secondary check: one of the two suspicious |
| High risk: deepfake (both fake) | High risk: synthetic voice | High risk: forged ID (document fake) |
| High risk: fake face only | High risk: known-bad number (voice genuine) | High risk: face doesn't match ID |
| High risk: known-bad link (both genuine) | Insufficient: no speech (no scores) | High risk: known-bad document (both genuine) |
| Insufficient: no face (voice only) | Offline (glasses only) | Insufficient: no face match (document only) |
| Offline (glasses only) | | |

**Ranges** (the backend's thresholds in `backend/utils/scoring.py`):

| | Range used |
|---|---|
| Check score: genuine / suspicious / fake | 72–97% / 40–60% / 4–30% |
| Overall risk: Trusted / Secondary / High risk | 3–21% / 30–60% / 70–96% |
| Insufficient | no overall risk |

- The overall risk follows the scores (about 100% minus their average). When that lands outside the
  verdict's range (for example one failing check is enough for High risk), a random value inside the
  range is used instead.
- Values stay at least 3 points away from the cut-offs (35% and 65% for checks, 25% and 65% for risk),
  so a preset never lands on an ambiguous result.
- **Offline** picks Trusted, Secondary or High risk at random, and sets the risk to 100% minus the
  voice score, like the gateway's real offline rule.
- **Known-bad** presets show the fictional seed indicator for that type (phone `ti-001`,
  domain `ti-003`) with high severity.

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
