# 🕶️ Real-Time Fraud Detection Smart Glasses

> **Capstone project (CPG 2026-311), Thapar Institute of Engineering & Technology.** Smart glasses that tell a government or critical-infrastructure employee, within about three seconds, whether the "official" on their call or at their desk is genuine.

The glasses listen and look during the interaction, a phone relays what they capture, and an analysis server checks for AI-generated voices, deepfaked faces and mismatched IDs. The result comes back as one of four verdicts, with a recommended action, on the glasses' LED, on the wearer's phone and on a security dashboard. The system only advises: it never blocks, approves or acts on anything.

---

## 📖 The problem

Attackers increasingly breach critical information infrastructure through people. They pose as a senior official, officer, vendor or contractor, fake the voice or face with generative AI, and pressure an employee into a quick, harmful decision. In 2024 an employee in Hong Kong paid out about US$25 million after a video call in which every colleague was a deepfake. Network and endpoint security never see this step, because it happens inside the conversation.

The glasses cover three situations:

| Scenario | What is checked | Question answered |
|---|---|---|
| 🎥 **Video call** | voice + face | Is the voice or the face AI-generated? |
| 📞 **Voice call** | voice | Is the voice cloned or synthetic? |
| 🪪 **In person** | face + the ID card presented | Does the visitor's face match the photo on the ID they are holding? |

Full problem statement, scope and threat model: [docs/PROBLEM_STATEMENT.md](docs/PROBLEM_STATEMENT.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).

---

## 🏗️ How it works

```
┌────────────────────────────┐   Wi-Fi hotspot    ┌──────────────────────────┐   HTTP(S) + API key   ┌────────────────────────────────┐
│  SMART GLASSES (edge)      │   device token     │  PHONE GATEWAY (Termux)  │ ────────────────────▶ │  ANALYSIS SERVER (FastAPI)     │
│  XIAO ESP32-S3 Sense       │ ─────────────────▶ │  relays each cycle       │                       │  voice check · face check      │
│  5-s voice clip + photo    │                    │  17-s cycle budget       │ ◀──────────────────── │  face-to-ID match (in person)  │
│  voice features on chip    │ ◀───────────────── │  serves the wearer app   │        verdict        │  scenario-aware fusion         │
│  on-device voice classifier│      verdict       │  notification + vibration│                       │  threat-intel check            │
│  photo quality check       │                    └─────────────┬────────────┘                       │  hash-chained audit log        │
│  LED verdict / offline     │                                  │                                    └───────────────┬────────────────┘
└────────────────────────────┘                                  ▼                                                    ▼
                                                     WEARER APP (phone)                                  SECURITY DASHBOARD (React)
                                                     verdict card, history                               verdict log, alerts, audit check
```

Every cycle the glasses record five seconds of audio and take one photo, compute the three voice features on the chip and run the voice classifier there (TinyML). The gateway forwards the cycle to the server, which runs only the checks the chosen scenario needs, fuses them into one verdict and logs it. If the server cannot be reached, the glasses fall back to their own on-device voice verdict.

### The four verdicts

| Verdict | Meaning | LED on the glasses | Recommended action (video / voice call) |
|---|---|---|---|
| 🟢 **Trusted** | every required check passed | 1 slow blink | Proceed, following normal procedure |
| 🟡 **Needs secondary verification** | uncertain, or close to a threshold | 3 blinks | End the call and call back on a number from the official directory |
| 🔴 **High-risk impersonation** | a clear failure, or a threat-intel match | 5 fast blinks | Do not share information, approve requests or make payments; report to security |
| ⚪ **Insufficient evidence** | a required check could not run (e.g. no speech) | 2 long blinks | Capture again, or verify another way |

In person, the actions change to "do not grant access yet" and "keep the visitor at the desk and contact security".

### Fusion

- Each check gives a score where its frozen pass mark sits at 0.65.
- Weights are **voice 0.35, face 0.35, face-to-ID 0.15**, set by design, and renormalised over the checks that actually ran: a video call is fused 50:50, a voice call uses the voice alone, an in-person check 70:30 between face and face-to-ID.
- An **escalation floor** stops one clearly failed check from being averaged away: any score below 0.35, or two below 0.65, means High-risk.
- A Trusted verdict within 0.03 of the boundary goes to secondary verification, and a caller number or link on the threat-intel list escalates the verdict.
- A missing required check gives **Insufficient evidence**, never an assumed pass.
- Moving the voice share anywhere from 30% to 70% changes at most 1.7% of verdicts on held-out data ([eval/results/fusion_weights.md](eval/results/fusion_weights.md)).

---

## 🔒 Privacy and security by design

- **Fresh analysis only.** Every identity check compares against the credential presented in that interaction (for example, the ID card in the same request), never against a stored reference. There is **no biometric database** anywhere in the code.
- **Nothing kept.** Uploads are deleted after each request; the gateway keeps images and audio in memory only; the glasses send voice features, not audio, by default.
- **Tamper-evident log.** Each verdict (scores and verdict only, never audio, images or the caller's number) is appended to a SHA-256 hash chain; `GET /sessions/verify` reports the first altered entry.
- **Authentication.** A device token between the glasses and the gateway, an API key between the gateway and the server (`FDS_API_KEY`), and HTTPS support with certificate checking on the gateway.

---

## 📊 Results

Every module was tested on three levels: lab benchmarks, real-world data, and recordings through our own glasses, with thresholds frozen on development data and no training on test sets.

| | Result | Details |
|---|---|---|
| Voice | **5.8× fewer errors** after retraining on our own recordings (18.5% → 3.2% EER on held-out videos) | [adapt_deployed.md](eval/results/adapt_deployed.md) |
| Face deepfake | **12.9% EER** on FaceForensics++ (AUC 0.95), against 49% for the hand-set heuristic; 3.5× fewer errors after retraining (72.9% → 20.6% on held-out videos) | [face.md](eval/results/face.md) |
| Face-to-ID | **8.2% EER** on LFW after switching to the MTCNN detector (was 16%); about 1% false matches at the deployed threshold | [face_id_mtcnn.md](eval/results/face_id_mtcnn.md) |
| AI avatars | after retraining, **0 of 108** AI-avatar segments rated Trusted (was 71); AI voices accepted through the glasses 100% → 20% | [adapt_deployed.md](eval/results/adapt_deployed.md) |
| On the glasses | verdict **1.6–3.1 s** after each clip; **58 of 59** cycles delivered; **0 of 9** live AI-avatar cycles rated Trusted; on-device voice features in 1.30 s | [hardware_e2e_4dec.md](eval/results/hardware_e2e_4dec.md) |
| Tests | 38/38 server security and verdict checks, 18/18 gateway tests | see [Tests](#-tests) |

What does not work well yet, and why, is documented in [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

---

## 🔧 Hardware

| Part | Details / connection |
|---|---|
| Seeed XIAO ESP32-S3 Sense | ESP32-S3R8, 240 MHz dual core, 8 MB PSRAM, 8 MB flash |
| PDM microphone (on board) | GPIO 41 data, GPIO 42 clock; 5-s clips at 16 kHz |
| OV3660 camera | DVP camera interface on the Sense expansion board; 640 × 480 JPEG |
| User LED | GPIO 21 |
| BOOT button | GPIO 0 |
| Power | 3.7 V LiPo with TP4056 charger and power switch, to the battery pads under the board |
| Enclosure | 3D-printed latch-on pod on the glasses frame (Autodesk Fusion), with a heatsink and a microphone opening |
| Network | 2.4 GHz Wi-Fi only (the board does not support 5 GHz) |

---

## 📁 Repository structure

```
Real-Time-Fraud-Detection-Smart-Glasses/
├── backend/        Analysis server (FastAPI): checks, fusion, threat intel, audit log; test_api.py, test_security.py
├── gateway/        Phone gateway (FastAPI, runs in Termux): relays glasses cycles, serves the wearer app
├── wearer-app/     Wearer's phone app (React PWA): scenario choice, live verdict, history
├── frontend/       Security dashboard (React): checks page and security view
├── firmware/       Glasses firmware (PlatformIO, C++): capture, on-device features + classifier, LED
├── eval/           Evaluation harness: one metrics implementation; committed results in eval/results/
├── training/       Training and retraining scripts (voice, face, adaptation)
├── docs/           Problem statement, threat model, evaluation plan, known limitations
└── tools/          Report figures and diagrams, recording helpers
```

---

## 🚀 Run the full system

### Prerequisites

| Tool | Used for |
|---|---|
| Python ≥ 3.10 | server and gateway |
| Node.js ≥ 18 | wearer app and dashboard |
| PlatformIO (CLI or VS Code) | firmware |
| Termux (from F-Droid) on an Android phone | gateway on the phone |

The face model files (`backend/models/*.ts.pt`) are not in the repository because of their size; ask the team for them. Without them, `/face-check` falls back to the hand-set heuristic.

### One-time setup

**1. Server**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
```

**2. Wearer app and gateway** (full guide, including Termux: [gateway/README.md](gateway/README.md))

```powershell
cd wearer-app; npm install; npm run build; cd ..\gateway
pip install -r requirements.txt
copy config.example.env .env        # set DEVICE_TOKEN (and SERVER_URL / SERVER_API_KEY)
```

**3. Glasses firmware**

```powershell
cd firmware
copy include\config.h.example include\config.h
```

Fill in `config.h`: hotspot name and password, `GATEWAY_URL` (the phone's hotspot address, port 8080) and `DEVICE_TOKEN` (same as the gateway's). Never commit this file. Then flash the final build:

```powershell
pio run -e glasses_gateway -t upload -t monitor --upload-port COMx
```

The firmware uses the `pioarduino` fork of `platform-espressif32` (ESP-IDF 5.x, needed for the PDM microphone driver).

**4. Security dashboard** (optional)

```powershell
cd frontend
copy .env.example .env               # VITE_API_URL, VITE_API_KEY
npm install
```

### Start, in this order

1. **Phone:** turn on the hotspot, on the **2.4 GHz** band.
2. **Laptop:** join the hotspot and start the server on all interfaces (`adapted` selects the retrained models):

   ```powershell
   cd backend; $env:FDS_MODEL_SET='adapted'; uvicorn app:app --host 0.0.0.0 --port 8000
   ```

   Check that it listens on all interfaces: `netstat -an | findstr ":8000"` should show `0.0.0.0:8000 LISTENING`.
3. **Phone:** in Termux, start the gateway with `python main.py` from `gateway/`, and tap **Acquire wakelock** in the Termux notification.
4. **Phone:** open `http://localhost:8080` in Chrome (the wearer app) and choose the scenario.
5. **Glasses:** switch on. The first verdict arrives in about 13 s.

Dashboard (optional): `npm run dev` in `frontend/`, then open `http://localhost:5173`.

### Stop

Switch off the glasses, then press `Ctrl+C` in Termux and in the server window.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Glasses never join the Wi-Fi | Set the hotspot to 2.4 GHz. The serial log prints the disconnect reason (202 = wrong password). |
| Uploads fail (`HTTP -1`, `-3`, `-11`) | Weak signal: move closer to the hotspot. Turn off any VPN (e.g. Cloudflare WARP) on the laptop. |
| Board cannot reach the server | The server must listen on `0.0.0.0`, not `127.0.0.1`. Allow inbound TCP 8000 in Windows Firewall if the network is "Public". |
| One long LED blink, then a verdict | The gateway could not reach the server; that verdict is the glasses' own on-device voice verdict. |
| "Insufficient evidence" | A required check was missing, usually no speech in the 5-s window. Speak during the capture. |
| Faces never detected | Check the camera orientation in the pod (`set_vflip` in `firmware/src/camera.cpp`) and that the screen is not overexposed. |
| Gateway stops when the screen turns off | Acquire the Termux wakelock. |

---

## 🧪 Tests

```powershell
python backend/test_api.py                                   # endpoint smoke test
python backend/test_security.py                              # 38 security and verdict checks (temporary database)
cd gateway; python -m unittest discover -s tests             # 18 gateway tests
```

---

## 🔌 API reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Health check |
| `POST` | `/voice-check` | Voice liveness from an audio file |
| `POST` | `/voice-features` | Voice liveness from the three features computed on the glasses |
| `POST` | `/face-check` | Face deepfake / liveness from a photo |
| `POST` | `/face-to-id-sync` | Live face vs. the ID document uploaded in the same request |
| `POST` | `/document-check` | Experimental document check (not used in any verdict; future work) |
| `POST` | `/risk-score` | Scenario-aware fusion into one of the four verdicts |
| `POST` | `/threat-check` | Phone numbers / URLs against the threat-intel list |
| `GET` | `/sessions` | Recent verdicts (metadata only) |
| `GET` | `/sessions/verify` | Recompute the audit hash chain |
| `GET` | `/sessions/head` | Latest audit-chain hash |

When `FDS_API_KEY` is set, every route except `/` and the docs needs the `X-API-Key` header. Interactive docs: `http://<server>:8000/docs`.

### Example: `/risk-score`

```bash
curl -X POST "http://127.0.0.1:8000/risk-score" \
  -H "Content-Type: application/json" \
  -d '{"voice_liveness_score": 0.85, "face_liveness_score": 0.99, "scenario": "video_call"}'
```

```json
{
  "module": "decision_fusion_engine",
  "status": "success",
  "fraud_risk_score": 0.08,
  "verdict": "TRUSTED",
  "recommended_action": "No impersonation indicators found. Proceed, following normal procedure.",
  "scenario": "video_call",
  "evaluated_modalities": ["face_liveness", "voice_liveness"],
  "missing_checks": [],
  "borderline": false,
  "escalated": false,
  "threat_intel": null,
  "risk_level": "SAFE"
}
```

(Abridged. `risk_level` is kept for the LED firmware and the dashboard.)

---

## 🧰 Tech stack

| Layer | Technology |
|---|---|
| Glasses | Seeed XIAO ESP32-S3 Sense, OV3660 camera, PDM microphone; C++ on Arduino over ESP-IDF 5.x (PlatformIO, pioarduino) |
| Gateway | Python, FastAPI, httpx, uvicorn, in Termux on Android |
| Server | Python, FastAPI, NumPy, SciPy, OpenCV, PyTorch (TorchScript), DeepFace (FaceNet + MTCNN), SQLite |
| Apps | React 19, Vite, Tailwind CSS (wearer app as a PWA, security dashboard) |
| Models | Voice: logistic regression on three spectral features (runs on the chip). Face: EfficientNet-B0 fine-tuned on FaceForensics++. Face-to-ID: FaceNet embeddings with MTCNN detection |
| Training | PyTorch with CUDA, AASIST-L, RawBoost, torchvision |
| Enclosure | Autodesk Fusion, 3D printed |

---

## 👥 Team

Jeevant Verma · Aniket Saxena · Lakshita Gupta · Mannat Kaur Miglani · Yuvansh Pathak

Mentor: Dr. Tarunpreet Bhatia, Associate Professor, Computer Science & Engineering Department, Thapar Institute of Engineering & Technology, Patiala.

## 📜 License

Developed as a university capstone project, for academic and research purposes.
