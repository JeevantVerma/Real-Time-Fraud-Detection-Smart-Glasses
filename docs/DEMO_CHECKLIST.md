# Demo checklist

Startup order for a live run (phone gateway + wearer app + dashboard + glasses), and what to do when something fails. Do the steps in order; each one depends on the one before.

**Never write real IPs, device tokens, API keys or `.env` / `.env.local` contents into this file or any commit.** Use placeholders like `<laptop-ip>`.

## Before you start

- Phone hotspot name and password known; the hotspot **band is 2.4 GHz** (Settings → Hotspot → AP band). The ESP32-S3 cannot see 5 GHz networks at all.
- Termux installed from F-Droid (not the Play Store), gateway set up in `~/Real-Time-Fraud-Detection-Smart-Glasses/gateway` with a `.env`.
- Battery optimisation off for **Termux** and **Chrome** (Settings → Battery → Battery optimization → Don't optimize).
- Phone and laptop charged or on a charger; phone screen timeout set long.

## Startup order

1. **Hotspot on** (2.4 GHz).
2. **Laptop joins the hotspot. Cloudflare WARP (or any VPN) off.** A VPN client has caused real "random" connection failures in this project.
3. **Find the laptop's IP:** `ipconfig`, the IPv4 under the Wi-Fi adapter that is on the hotspot. It can change whenever the laptop reconnects, so check it every session.
4. **Start the backend on all interfaces**, from `backend/`:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app:app --host 0.0.0.0 --port 8000
   ```
   Wait for both `[startup] face model ready` and `[startup] face-to-ID model ready` lines (a missing face model file shows up here). Then **confirm it bound to every interface**:
   ```powershell
   netstat -an | findstr ":8000.*LISTENING"
   ```
   It must show `0.0.0.0:8000`, not `127.0.0.1:8000`. If the hotspot network is "Public", the Windows firewall needs an inbound rule for port 8000 (run it as administrator yourself, once):
   ```powershell
   New-NetFirewallRule -DisplayName "FraudDetection Backend 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
   ```
5. **Update the phone's gateway `.env`:** `SERVER_URL=http://<laptop-ip>:8000` (and `SERVER_API_KEY` only if the backend was started with `FDS_API_KEY`). From the phone, check the backend answers: `curl http://<laptop-ip>:8000/` should print the "Engine Running" JSON.
6. **Start the gateway** in Termux:
   ```sh
   cd ~/Real-Time-Fraud-Detection-Smart-Glasses/gateway
   python main.py
   ```
   Pull down the Termux notification and tap **Acquire wakelock** (or run `termux-wake-lock`).
7. **Open the wearer app** in Chrome at `http://localhost:8080`, pick the scenario on **Session**, tap **Start**, then stay on the **Live** tab. The status bar should show Gateway and Server green.
8. **Dashboard on the laptop:** set `VITE_API_URL=http://<laptop-ip>:8000` in `frontend/.env.local` (leave `VITE_API_KEY` empty unless the backend uses a key), then from `frontend/`:
   ```powershell
   npm run dev
   ```
   Open the **Security** page; the audit chain should read Intact.
9. **Glasses on.** The glasses need the phone's hotspot IP and the device token (`GATEWAY_URL`, `DEVICE_TOKEN` in `firmware/include/config.h`, flashed with the `glasses_gateway` build). Wait for the Wi-Fi join to finish.
10. **First cycle.** The **Glasses** light in the status bar turns green and a verdict appears in the app.

## During the demo

- Keep Chrome open on the **Live** tab. With the app update that refetches on return this recovers by itself, but staying on screen is the safe way.
- Send test traffic from a laptop, not from Termux on the phone, so the phone never leaves the app:
  ```powershell
  python tools/fake_glasses.py --gateway http://<phone-ip>:8080 --token <device-token> --preset genuine
  ```
- Scam-number scenes use only the fictional seed numbers in `backend/data/threat_indicators.json`. Only photos of people who agreed.

## Fallbacks

| What fails | Do this |
|---|---|
| Glasses don't connect to the gateway | Send the cycle from the laptop with `fake_glasses.py` (above). If the glasses still matter for the scene, fall back to the already-verified glasses → laptop build, `glasses_camera`. |
| Backend unreachable from the phone | Check the laptop IP again (step 3), `netstat` (step 4), WARP, firewall rule. The gateway will still answer the glasses with an **offline** voice verdict. |
| Verdict doesn't show in the app | Reload the page or open **History**; the verdict is stored by the gateway either way. |
| Network fails altogether | Play the recorded demo video. |
| Gateway dies in Termux | Make sure the wakelock is held and battery optimisation is off; restart with `python main.py`. History starts empty after a restart (nothing is stored on purpose). |

## After the demo

- Ctrl-C the gateway, backend and dashboard.
- Restore `frontend/.env.local` to the localhost value if it was changed for the demo.
- Delete any test tokens or scratch copies of `.env` files.
