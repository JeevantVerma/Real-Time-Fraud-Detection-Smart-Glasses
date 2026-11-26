# Final Product Scope (for review — freeze after approval)

**Status: draft for Jeevant's review, 2026-11-26.** Once approved, the report, PPT, poster, video and demo describe exactly this, and the mentor freezes those documents before 30 Nov. Builds finish by **4 Dec**.

**Rules that make this safe to freeze**
1. **Documents describe methods, not hoped-for winners.** Every detection module follows the same approach ladder (hand-set heuristic → learned weights → pretrained model → fine-tuned model) and deploys whichever wins on real-world / own-device data. The report says exactly that and reports every rung, so it stays true whatever the outcome.
2. **Every model attempt is time-boxed.** If a model rung isn't working inside its box, the module ships with its heuristic or learned-weights version and the attempt is reported as tried. No repeat of the voice deep-dive.
3. **No step depends on a bigger GPU or on a dataset we don't have yet.** GPU access only speeds up optional rungs.

Legend: ✅ built and verified · 🔨 P1 must build · 🔨 P2 stretch (first to cut) · 📄 described only

---

## 1. The product in one paragraph

Smart glasses worn by a government / critical-infrastructure employee. During an interaction the glasses capture the other party's voice and image, extract features and run a tiny voice classifier on the device, and send the results through a gateway on the wearer's phone to the analysis service. One verdict with a recommended action comes back to the wearer (phone notification + vibration, LED on the glasses) and to the security team (dashboard). Nothing biometric is stored.

| Approved objective | Met by |
|---|---|
| 1. Wearable Edge–Gateway–Cloud framework | Glasses (E) → phone gateway (G) → analysis service (S) |
| 2. On-device feature extraction, audio + visual | E5, E6, E9 (+ E7 stretch) |
| 3. Unified multi-modal verification | S2–S7 |
| 4. Real-time risk assessment + analytics | S7, G3, D1, EV7 |

**Scenarios (each demonstrated live):** video call from an "official" (voice + face) · voice call (voice) · in-person visitor with an ID (document + face-to-ID).

---

## 2. Every functional step, in the order data flows

### Edge — the glasses (Seeed XIAO ESP32-S3 Sense)

| # | Step | What | How | Where | Why | Status |
|---|---|---|---|---|---|---|
| E1 | Enclosure + power | Board, camera, battery in a frame compartment | 3D-printed housing (outsourced); LiPo on the XIAO battery pads + switch; openings for camera, mic, LED | Glasses frame | Wearable, untethered | 🔨 P1 (external) |
| E2 | Connect | Join the wearer's phone hotspot | Wi-Fi 2.4 GHz, credentials in `config.h`; disconnect reason logged | Firmware | Link to the gateway | ✅ |
| E3 | Mode | Normal capture vs. document capture | BOOT button held = document mode | Firmware | In-person scenario | ✅ |
| E4 | Audio capture | 5 s of audio at 16 kHz | PDM microphone driver | Firmware | Voice evidence | ✅ |
| E5 | **On-device audio features** | The voice model's 3 features: high-frequency energy ratio, spectral-centroid variation, energy variance | FFT on the ESP32, same maths as the server; checked against server values on the same clips | Firmware | Objective 2; the voice never leaves the glasses in normal use | 🔨 P1 |
| E6 | **TinyML: on-device voice classifier** | Voice-liveness score on the glasses | The deployed learned-weights model (4 numbers, trained on ASVspoof) exported to C | Firmware | Objective 2 (on-device inference); offline voice verdict on the LED if the network drops | 🔨 P1 |
| E7 | TinyML: neural speech detector | Skip clips with no speech | ~1–2k-parameter network on log-mel features, trained in Python, exported as C weights | Firmware | A true on-device neural network; avoids analysing silence | 🔨 P2 |
| E8 | Image capture | One 640×480 JPEG per cycle (face mode) or on button (document mode) | OV3660 camera driver, vertical-flip fix | Firmware | Face / document evidence | ✅ |
| E9 | **On-device image quality check** | Sharpness (Laplacian variance) + brightness on a small greyscale copy; skip unusable frames | Computed on the ESP32 before upload | Firmware | Objective 2 (visual); fewer wasted uploads | 🔨 P1 |
| E10 | Face-to-ID capture | ID photo (document mode), then the person's face, sent together | ID kept in RAM for that interaction only, then discarded | Firmware | In-person scenario on the glasses | 🔨 P2 (dashboard upload covers it otherwise) |
| E11 | Send | Features + score (+ JPEG) to the gateway | HTTP on the local hotspot network, with a device token | Firmware | Edge → gateway | 🔨 P1 (today it posts to the server directly) |
| E12 | Feedback | Verdict on the glasses | LED blink pattern per verdict | Firmware | Wearer sees it without the phone | ✅ |

### Gateway (service) + wearer app (separate web app) — on the wearer's phone

| # | Step | What | How | Where | Why | Status |
|---|---|---|---|---|---|---|
| G1 | Receive | Accept data from the paired glasses | Small Python web service; rejects requests without the device token | Phone (Termux); laptop fallback, same code | Objective 1 | 🔨 P1 |
| G2 | Forward | Relay to the analysis service | HTTPS + API key held only by the gateway; short retry queue if the link drops | Phone | Glasses never hold server credentials | 🔨 P1 |
| G3 | Gateway app interface | Scenario/session, live verdict stream, history, status for the wearer app | `POST /app/session`, `GET /app/status`, `GET /app/history`, WebSocket `/app/stream` (contract in the app teammate's brief, 26 Nov) | Phone | Fixed contract lets the app be built in parallel | 🔨 P1 |
| G4 | **Wearer app** | Choose the scenario (video call / voice call / in person), optionally enter the caller's number or link, see each verdict + recommended action + module status + history | Separate React + Vite + Tailwind web app (PWA, add to home screen) in `wearer-app/`, served by the gateway at `localhost:8080`; verdicts arrive over the WebSocket and are shown as **phone notification + vibration** | Phone | Discreet feedback (replaces bone conduction); scenario tells fusion which checks are required | 🔨 P1 (app teammate) |

### Analysis service (FastAPI) — laptop as the prototype server

| # | Step | What | How | Where | Why | Status |
|---|---|---|---|---|---|---|
| S1 | Accept request | Authenticate, take features / images | API key check; uploads deleted after each request | Server | Security layer; no stored biometrics | ✅ deletion · 🔨 P1 auth |
| S2 | **Voice module** | Real vs. synthetic voice | **Learned-weights model** (ladder winner: 32.0% real-world EER vs. 40–50% for the rest; best on our glasses); takes on-device features or raw audio | Server (+ same model on device, E6) | Evidence-based choice | ✅ evaluated · 🔨 P1 deploy |
| S3 | **Face module** | Live face vs. deepfake / photo / screen | Ladder per §3.2 | Server | Video-call scenario | ✅ heuristic · 🔨 P1 evaluate + deploy winner |
| S4 | **Document module** | Genuine vs. tampered ID | Ladder per §3.3 | Server | In-person scenario | ✅ heuristic · 🔨 P1 evaluate + deploy winner |
| S5 | **Face-to-ID module** | Does the face match the ID photo? | FaceNet embeddings; fix per §3.4 | Server | Stolen / borrowed credential | ✅ evaluated · 🔨 P1 fix |
| S6 | Threat-intel lookup | Is the caller's number / link a known-bad indicator? | Curated list (fictional seed data); phone numbers normalised, subdomains matched; document-file hash match for files uploaded via the dashboard (camera photos can't be hash-matched) | Server | Security layer: correlates repeat impersonators | 🔨 P1 |
| S7 | **Fusion + verdict** | One verdict + recommended action | Scores calibrated on development data; weights renormalised over evaluated checks; escalation floor; scenario-aware: **Trusted / Needs secondary verification / High-risk impersonation / Insufficient evidence** (a required check missing); threat-intel match raises the verdict; operating point set so attacks rarely reach Trusted | Server | Objective 3; decision support | ✅ floor · 🔨 P1 verdicts, calibration |
| S8 | Audit + session log | Tamper-evident record of each verdict (scores only) | SQLite; each record hash-chained to the previous; verify endpoint | Server | Security layer; analytics source | ✅ log · 🔨 P1 chain |
| S9 | Return | Verdict back to gateway → app + glasses | Response of the same request | Server | Real-time loop | ✅ |

### Security-team dashboard (React, served by the analysis service)

| # | Step | What | How | Where | Why | Status |
|---|---|---|---|---|---|---|
| D1 | **Security-team view** | Recent verdicts, high-risk alerts, threat-intel matches, audit-chain status, counts over time | New page reading the session log and audit endpoints | Browser | Objective 4 (analytics); second audience | 🔨 P1 |
| D2 | Manual check | Upload voice / face / ID / document and see each module + fused verdict | Existing cards, updated to the new verdicts | Browser | Testing and demo backup | ✅ · 🔨 P1 update |

---

## 3. How each detection module gets its final approach (time-boxed)

| Module | Rungs we run | Data | Time-box | If the model rung fails |
|---|---|---|---|---|
| **3.1 Voice** | Done: all 5 rungs evaluated | ASVspoof, In-the-Wild, glasses | **0 — no more training.** Only: record the 2 missing glasses batches (20 min) | — (learned weights deployed) |
| **3.2 Face** | (1) heuristic · (2) learned weights on its 3 features · (3) a published pretrained deepfake detector, used as-is · (4) fine-tune a small ImageNet-pretrained CNN on FaceForensics++ face crops (**access granted and c23 downloaded 26 Nov**: 1,000 originals + 5 × 1,000 manipulated videos) | Own-device set: team members live vs. printed photo vs. phone/laptop screen replay, through the glasses camera (collected by the team, ~1 h) · FaceForensics++ c23 (10.2 GB, on disk; train/val/test split by video) | 1 day | Deploy heuristic or learned weights, whichever wins on the own-device set |
| **3.3 Document** | (1) ELA heuristic · (2) learned weights on ELA features · (3) EfficientNet-B0 (ImageNet-pretrained) fine-tuned on SIDTD — the SIDTD authors' own baseline approach | SIDTD (open download via its Python package; size to confirm before download) · team-made mock Indian-style SPECIMEN IDs, genuine + tampered, photographed through the glasses (~1 h) | 1 day | Deploy heuristic or learned weights |
| **3.4 Face-to-ID** | (a) swap OpenCV for a stronger detector (RetinaFace or MTCNN in DeepFace) · (b) pick the threshold on LFW folds for ≤1% false matches | LFW (have it) · team members vs. their mock IDs | ½ day | Keep FaceNet + OpenCV with the fold-chosen threshold (already measured: 27% genuine rejected at 1% false matches) |
| **3.5 Fusion** | Calibrate each module's score on its development data; learn weights on development data; compare with the hand-set weights | Module development splits; scripted scenarios on the glasses | ½ day | Hand-set weights with the new verdict mapping |

---

## 4. Evaluation reported (same protocol and metrics everywhere)

| # | What | How | Status |
|---|---|---|---|
| EV1 | Voice | ASVspoof / In-the-Wild / glasses with real and AI voice through the same phone speaker | ✅ / ✅ / 🔨 2 batches |
| EV2 | Face | FaceForensics++ test split (T1) + own-device set (T3) | 🔨 |
| EV3 | Document | SIDTD test split + mock IDs through the glasses | 🔨 |
| EV4 | Face-to-ID | LFW + own-device | ✅ baseline · 🔨 after fix |
| EV5 | Fusion | Scripted scenarios on the glasses: each scenario genuine and attacked; share of attacks reaching Trusted | 🔨 |
| EV6 | Edge | Device vs. server features on the same clips; on-device compute time and memory | 🔨 |
| EV7 | System | End-to-end latency per scenario; upload reliability | 🔨 |

---

## 5. Described only — future work

| Item | Why not built |
|---|---|
| Bone-conduction feedback | Phone notification + vibration covers it in this version; next hardware iteration |
| Deep models running on the glasses | Exceed the ESP32-S3's memory/compute without major work; the deployed voice classifier (and stretch speech detector) already run on-device |
| Voice: self-supervised front-end (wav2vec 2.0 / XLS-R) | Evaluation-only gain; time |
| Native phone app over Bluetooth | The phone gateway program already fulfils the architecture |
| Full security-operations console (case management, analyst workflow) | Minimal security-team view built instead |
| Coercion-language detection | Needs speech-to-text in Hindi + English and labelled data |
| Official letters / orders; replay and adversarial attacks | Out of scope (THREAT_MODEL) |

---

## 6. Effort, owners and cut order

| Block | Steps | Estimate | Owner |
|---|---|---|---|
| Edge features + TinyML A + image quality + send to gateway | E5, E6, E9, E11 | 1 day | Claude (code), Jeevant (flash/test) |
| Gateway service + app interface | G1–G3 | ¾ day | App teammate (spec 26 Nov); Claude builds the glasses side (`/edge/cycle` client) |
| Wearer app | G4 | 3–4 days, in parallel | App teammate |
| Server: auth, voice deploy, threat-intel, verdicts, audit chain | S1, S2, S6, S7, S8 | 1 day | Claude |
| Security-team dashboard + manual-check update | D1, D2 | ½ day | App teammate (`frontend/`) |
| Face module + data | S3, EV2 | 1 day (fine-tune run on the GPU server if available) | Team (data, ~1 h), Claude |
| Document module + data | S4, EV3 | 1 day | Team (mock IDs, ~1 h), Claude; GPU run on the bigger server if available |
| Face-to-ID fix, fusion calibration | S5, S7, EV4 | ½ day | Claude |
| Scenario tests, edge + latency measurements | EV1, EV5–EV7 | ½ day | Jeevant + team, Claude |
| Enclosure | E1 | external | Outsourced |
| **Total P1** | | **≈ 6½ days** | |

Available: 27–28 Nov go to the documents; build days are 29 Nov – 3 Dec (5 days) plus whatever fits around the documents. **6½ days of P1 in ~5 days is tight**, so in practice the team must do all data collection in parallel and the following are cut first, in this order: E7 → E10 → face rung (3)/(4) → document rung (3) → fusion weight learning (keep calibration only). Every cut leaves the documents true (rule 1).

## 7. Decisions needed before freezing

1. Approve this scope (or mark changes).
2. ~~FaceForensics++~~ — access granted, c23 downloaded 26 Nov.
3. Mentor's answers from 20 Nov (the "rarely Trusted" rule, the ladder rule, patent filing order) — only wording depends on them.
