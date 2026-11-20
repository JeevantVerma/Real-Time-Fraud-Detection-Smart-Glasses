# 🕶️ Real-Time Fraud Detection Smart Glasses

> **Capstone Project** — An end-to-end AI-powered fraud detection system embedded in smart glasses, combining edge computing (ESP32-S3), a cloud AI backend, and a real-time monitoring dashboard.

---

## 📖 Overview

**Problem statement:** attackers increasingly breach critical information infrastructure through people: they impersonate a senior official, officer, vendor or contractor (over a video call, a voice call, or in person with a forged ID) and pressure an employee into a harmful action. These glasses verify the interaction itself, in real time, for the government / critical-infrastructure employee wearing them; the same mechanism protects citizens from "digital arrest" scams. Full statement, scope and scenarios: [docs/PROBLEM_STATEMENT.md](docs/PROBLEM_STATEMENT.md).

The system detects AI-generated and forged credentials (deepfakes, voice clones, forged documents) by fusing four independent verification modalities in real time:

| Modality | Method | Weight |
|---|---|---|
| 🎙️ Voice Anti-Spoofing | Audio liveness analysis | 35% |
| 👤 Facial Liveness | Deepfake / presentation attack detection | 35% |
| 🪪 Face-to-ID Sync | Live face vs. ID document (DeepFace / Facenet) | 15% |
| 📄 Document Authenticity | Error Level Analysis (ELA) forgery check | 15% |

Weights are renormalised over only the modalities actually evaluated (a voice-only call is scored on voice alone; a missing modality is never assumed genuine), and an **escalation floor** stops one clearly failed modality from being averaged back to safe. The fused **Fraud Risk Score** (0.0 – 1.0) is classified into three levels, with scores within 0.03 of a boundary flagged `borderline`:

- ✅ **SAFE** (`< 0.25`) — Genuine interaction. Emit a confirmation beep.
- ⚠️ **SUSPICIOUS** (`0.25 – 0.65`) — Anomalies detected. Emit a warning chime.
- 🚨 **FRAUD** (`≥ 0.65`) — High spoofing probability. Trigger critical alarm.

These become *Trusted / Needs secondary verification / High-risk impersonation / Insufficient evidence* in the next fusion upgrade (see [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md)).

---

## 🔒 Design Principle: Always Fresh, Never Stored

Every identity check compares the live capture against **the credential presented in that specific interaction** — e.g. the ID document uploaded in the same `/face-to-id-sync` request — and never against a pre-stored personal reference. There is no database, cache, or persisted biometric template anywhere in this codebase; every uploaded file is deleted immediately after the request that used it. This matters because the product exists to verify *arbitrary strangers* against whatever they present in the moment (an employee taking a call from an "official", a gate officer checking a contractor's ID) — a pre-enrolled "known faces" list would turn this into a different product (access control), not a fraud detector.

---

## 🏗️ Architecture

This project has two distinct pipelines — one for the **current prototype** and one for the **end-product** target.

---

### Fig. 1 — Prototype Pipeline _(built & tested)_

Two capture paths reach the same Cloud engine directly — there is no Gateway yet. The **browser** dashboard (webcam + default system mic) exercises every endpoint; the **smart glasses** (XIAO ESP32-S3 Sense) capture voice on-device, verified end-to-end on real hardware, with a camera build pending hardware verification.

```
┌──────────────────────────────────┐
│  BROWSER (webcam + mic)          │
│  or GLASSES (ESP32-S3 mic;       │
│   camera build in bring-up)      │
│  uploads directly, no gateway    │
└────────────┬─────────────────────┘
             │  multipart/form-data
             ▼
┌────────────────────────────────────────────────────────────────┐
│                   CLOUD — Verification Engine                  │
│                                                                │
│  /face-check       Liveness · FFT + Laplacian                  │
│  /voice-check      Spoof · HF ratio + jitter                   │
│  /document-check   Tamper · Error Level Analysis (ELA)         │
│  /face-to-id-sync  Identity match · DeepFace / Facenet         │
│                                                                │
│  /risk-score  →  Weighted Fusion 35 / 35 / 15 / 15             │
│                  → SAFE · SUSPICIOUS · FRAUD verdict           │
└────────────────────────────┬───────────────────────────────────┘
                             │  JSON
                             ▼
                    │  FRONTEND       │
                    │  Risk Card      │
                    │  Verdict pill + │
                    │  per-module     │
                    │  readout        │
                    └─────────────────┘
```

---

### Fig. 2 — End-Product Pipeline _(target architecture)_

```
┌─────────────────┐   BLE/Wi-Fi   ┌─────────────────┐   Wi-Fi   ┌──────────────────────────────────────────────┐
│  ESP32-S3 SENSE │ ─────────────▶│  EDGE           │ ─────────▶│  GATEWAY                                     │
│  Camera + Mic   │               │  TinyML         │           │  Phone — Secure Relay                        │
│  Capture        │               │  Extraction     │           │  (today: browser tab bypasses this hop        │
│  [partial —     │               │  on-device      │           │   entirely, calling Cloud directly)          │
│   mic verified] │               │  feature vectors│           │  [not built]                                 │
│                 │               │  [not built]    │           │                                              │
└─────────────────┘               └─────────────────┘           └──────────────────┬───────────────────────────┘
                                                                                   │  HTTP
                                                                                   ▼
                                         ┌─────────────────────────────────────────────────────────┐
                                         │  CLOUD — Verification Engine  [built & tested]           │
                                         │  same engine as Fig. 1                                   │
                                         │  /face-check · /voice-check · /document-check            │
                                         │  /face-to-id-sync · /risk-score (35/35/15/15)            │
                                         └────────────────────────┬────────────────────────────────┘
                                                                  │
                                         ┌────────────────────────┴────────────────────────────────┐
                                         │                                                          │
                                         ▼                                                          ▼
                              ┌──────────────────────┐                              ┌───────────────────────┐
                              │  FEEDBACK            │                              │  ANALYTICS            │
                              │  Bone Conduction     │                              │  Reports & Logs       │
                              │  Alert               │                              │  verdict metadata in  │
                              │  [not built]         │                              │  SQLite (/sessions)   │
                              └──────────────────────┘                              │  [partial]            │
                                                                                    └───────────────────────┘
```

**Build status legend:**

| Status | Meaning |
|---|---|
| ✅ Built & tested | Cloud Verification Engine (`/face-check`, `/voice-check`, `/document-check`, `/face-to-id-sync`, `/risk-score`, `/sessions`) · Frontend dashboard · Glasses voice capture → verdict on LED (real hardware) · Voice evaluation & fine-tuning pipeline (`eval/`, `training/`) |
| 🟡 Partially built | Glasses camera (`glasses_camera` build compiles, not yet verified on hardware) · Analytics (verdict metadata only) |
| ⬜ Not yet built | TinyML on-device feature extraction · Gateway relay · Bone-conduction feedback · Security layer (in progress) · Trained face / document models |

---

## ⚠️ Known Limitations

Honest gaps identified against the current code, not the proposal — worth reading before treating any verdict as ground truth:

- **Detection logic is still heuristic, not learned.** `/face-check`, `/voice-check` and `/document-check` use hand-tuned signal-processing thresholds (FFT ratios, Laplacian blur bands, ELA std-dev cutoffs). Only `/face-to-id-sync` (DeepFace / Facenet) is a trained model.
- **Voice is the only module evaluated so far, and nothing generalises well yet.** Results in [eval/results/voice.md](eval/results/voice.md): the heuristic is at chance (EER 46.8% on ASVspoof 2019 LA, 50.5% on real-world In-the-Wild audio); pretrained AASIST-L is excellent on the benchmark (0.99%) but collapses on In-the-Wild (44.5%); our fine-tuned AASIST-L fixes the simulated call/speaker/mic channel but not that gap (43.8%); the best real-world result so far is the heuristic's own features with learned weights (32.0%). None of these models is deployed in the backend yet.
- **The voice heuristic fails on the glasses' microphone.** Its main feature measures energy above 7 kHz, which this PDM mic barely captures, so genuine speech from the glasses scores as spoofed.
- **Face and document heuristics are not yet evaluated** on any dataset.

## 📁 Repository Structure

```
Real-Time-Fraud-Detection-Smart-Glasses/
│
├── backend/                        # FastAPI Cloud AI Engine — built & tested
│   ├── app.py                      # Application entry point & router registration
│   ├── routes/                     # face.py · voice.py · document.py · risk.py (fusion + /sessions)
│   ├── utils/
│   │   ├── scoring.py              # Multi-modal fusion: weights, escalation floor, borderline margin
│   │   ├── anti_spoofing.py        # Liveness / deepfake / tamper detection heuristics
│   │   └── session_log.py          # Verdict-metadata log (SQLite, no biometric data)
│   ├── test_api.py                 # End-to-end route smoke test
│   └── requirements.txt
│
├── firmware/                       # XIAO ESP32-S3 Sense — PlatformIO project
│   ├── src/, include/              # mic, camera, Wi-Fi, API client, main loop
│   └── platformio.ini              # envs: seeed_xiao_esp32s3 (voice, default) · glasses_camera (voice + camera)
│
├── frontend/                       # React Dashboard (Vite + Tailwind CSS) — built & tested
│
├── eval/                           # Evaluation harness: one metrics implementation, scorers, results tables
│   └── results/                    # Committed summary tables (voice.md)
├── training/voice/                 # Augmentation, AASIST-L fine-tuning, learned-weight & fusion ablations
├── docs/                           # Problem statement, threat model, evaluation plan
│
├── tools/                          # Mid-sem report & UML diagram generators (own package.json)
├── archive/                        # Superseded drafts & reference docs (mostly local-only)
│
└── README.md                       # ← You are here
```

---

## 🚀 Quick Start

> **Note:** The browser prototype needs only the **Backend** and **Frontend**. The glasses additionally need the firmware and a backend reachable on the local network.

### Prerequisites

| Tool | Version |
|---|---|
| Python | ≥ 3.10 |
| Node.js | ≥ 18 |
| PlatformIO (CLI or VS Code extension) | latest _(firmware only)_ |

---

### 1 — Backend

```bash
cd backend

# Create & activate virtual environment
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the API server (hot-reload, local only)
uvicorn app:app --reload
# …or, for the glasses: listen on all interfaces, then confirm with netstat that it bound to 0.0.0.0:8000
uvicorn app:app --host 0.0.0.0 --port 8000
```

API available at **`http://127.0.0.1:8000`**
Interactive docs at **`http://127.0.0.1:8000/docs`**

Run the smoke test suite with the server stopped (it spins up its own `TestClient`):

```bash
python test_api.py
```

---

### 2 — Frontend

```bash
cd frontend

npm install
npm run dev
```

Dashboard available at **`http://127.0.0.1:5173`**

> ⚠️ Ensure the backend is running before opening the dashboard.

---

### 3 — Firmware (ESP32-S3 Smart Glasses) ✅ _Voice verified on hardware_

The voice pipeline — on-device capture, Wi-Fi upload, cloud analysis, fused verdict, LED display — is confirmed working end-to-end on real hardware. Success depends on Wi-Fi signal: use a phone hotspot, not institutional Wi-Fi. A second build, `glasses_camera`, adds one photo per cycle for the face check (or the document check while BOOT is held); it compiles but is not yet verified on hardware. `CLAUDE.md` holds the detailed status and caveats.

```bash
cd firmware
cp include/config.h.example include/config.h          # fill in real Wi-Fi + backend URL, never commit this file
pio run -t upload -t monitor --upload-port COMx       # voice build (default): flash and watch serial output
pio run -e glasses_camera -t upload -t monitor --upload-port COMx   # voice + camera build
```

Uses the `pioarduino` fork of `platform-espressif32` (see `platformio.ini`), not the official PlatformIO registry — the official one is stuck on an ESP-IDF version too old for the PDM microphone driver.

---

## 🔌 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Health check |
| `POST` | `/face-check` | Face liveness / deepfake detection |
| `POST` | `/face-to-id-sync` | Live face vs. uploaded ID document |
| `POST` | `/voice-check` | Voice liveness / spoof detection |
| `POST` | `/document-check` | ID document authenticity (ELA) |
| `POST` | `/risk-score` | Multi-modal fraud risk fusion |
| `GET` | `/sessions` | Recent fused-verdict history (metadata only, no biometric data) |

### Example — `/risk-score`

Omit any modality that wasn't checked; it is excluded from the weighted average rather than assumed genuine.

```bash
curl -X POST "http://127.0.0.1:8000/risk-score" \
  -H "Content-Type: application/json" \
  -d '{
    "voice_liveness_score": 0.88,
    "face_liveness_score": 0.92,
    "face_id_match_score": 0.90,
    "doc_authenticity_score": 0.95
  }'
```

Response:

```json
{
  "module": "decision_fusion_engine",
  "status": "success",
  "fraud_risk_score": 0.09,
  "liveness_index": 0.91,
  "risk_level": "SAFE",
  "recommendation": "Genuine interaction verified. Safe to proceed.",
  "audio_alert_tone": "CONFIRMATION_BEEP",
  "borderline": false,
  "escalated": false,
  "evaluated_modalities": ["doc_authenticity", "face_id_match", "face_liveness", "voice_liveness"],
  "unchecked_modalities": [],
  "modalities": {
    "voice_liveness": 0.88,
    "face_liveness": 0.92,
    "face_id_match": 0.9,
    "doc_authenticity": 0.95
  }
}
```

---

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| **Edge Hardware** | Seeed XIAO ESP32-S3 Sense: PDM microphone, OV3660 camera |
| **Firmware** | C++ on the Arduino framework (ESP-IDF 5.x via the pioarduino PlatformIO platform) |
| **Backend** | Python · FastAPI · DeepFace · OpenCV · TF-Keras · SoundFile |
| **Frontend** | React 19 · Vite · Tailwind CSS · Axios · react-webcam |
| **AI Models** | Deployed: Facenet (face matching) · hand-tuned anti-spoofing heuristics. Under evaluation: AASIST-L voice anti-spoofing (pretrained and fine-tuned, PyTorch) — see Known Limitations |

---

## 📜 License

This project is developed as a university capstone and is intended for academic and research purposes.
