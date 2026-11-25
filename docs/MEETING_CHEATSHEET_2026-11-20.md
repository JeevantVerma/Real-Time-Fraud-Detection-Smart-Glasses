# Meeting cheat sheet — 20 Nov 2026, 14:30

**One-line pitch:** Smart glasses that check, in real time, whether the voice, face and documents of someone claiming authority are genuine — protecting government / critical-infrastructure staff from impersonation attacks (and citizens from "digital arrest" scams).

**Final evaluation:** 5 Dec (15 days).

---

## 1. Done since last time (lead with this)

- **Problem statement re-framed** to government employees + critical infrastructure, your suggested title → `docs/PROBLEM_STATEMENT.md`
- **Threat model** written: what counts as an attack per module, attacker model, success targets → `docs/THREAT_MODEL.md`
- **Evaluation framework built**: one protocol for all modules, 3 test levels (lab / real-world / our own glasses), ISO/IEC 30107-3 metrics, thresholds fixed in advance, never train on test data
- **3 datasets** set up: ASVspoof 2019 (121k clips), In-the-Wild (32k real-world deepfakes), LFW (6,000 face pairs)
- **Voice: 5 approaches compared**, ~16 h of GPU training on 2 laptops:
  - heuristic 50.5% · learned weights **32.0%** · pretrained 44.5% · fine-tuned 43.8% · from scratch 40.1% (real-world EER)
  - training reproduced on a second GPU (3.37% vs 2.94% on simulated glasses audio)
- **Face-to-ID evaluated on LFW** — found a real problem: rejects 64.5% of genuine matches at our threshold
- **Camera working on the glasses** (hung since August): voice + photo → one fused verdict, verified today
- **First own-device recordings** through the glasses mic + labelled recording pipeline
- **Patent draft** rebuilt: methodology section per module, real results, corrected diagram, placeholders for pending results
- **Security layer** started (teammate): threat-intel lookup + tamper-evident audit log
- **Repo cleaned**, docs brought up to date

## 2. Key numbers to remember

| | Lab (ASVspoof) | Real-world (In-the-Wild) | Our glasses: real voice rejected |
|---|---|---|---|
| Old heuristic | 46.8% | 50.5% | 12/12 |
| Learned weights | 33.4% | **32.0%** | **5/12** |
| Pretrained AASIST-L | **0.99%** | 44.5% | 8/12 |
| Fine-tuned | 1.9% | 43.8% | 12/12 |
| From scratch | 3.1% | 40.1% | 9/12 |

- **Story:** lab 0.99% → real world 44.5%. Lab numbers don't transfer; that's why we test on real-world data and our own device.
- **Simulated glasses audio:** 17.4% → 5.4% (fine-tuned) → 2.9% (from scratch).
- **Face-to-ID (LFW):** EER 16.0%; impostors accepted 0.13%; genuine rejected 64.5% at threshold 0.65. Suspect: the basic face detector.

---

## 3. Every layer — done / left / how

| # | Layer | Done | Left | How |
|---|---|---|---|---|
| 0 | Problem statement | ✅ Adopted | Your sign-off | — |
| 1 | Threat model & targets | ✅ Draft | Sign-off on 2 rules (§5) | — |
| 2 | Evaluation protocol | ✅ Built, used for voice + face-to-ID | Apply to face, document, fusion | Same scripts (`eval/`) |
| 3a | Voice model | 🟡 5 approaches, first glasses test | XLS-R front-end; full glasses test (real vs AI through same speaker); Hindi test sets | Pretrained speech encoder + AASIST on teammate's GPU; record matched batches |
| 3b | Face deepfake | ⬜ Heuristic exists | Pretrained detector baseline → fine-tune | FaceForensics++ (access pending), Celeb-DF, own video calls through glasses camera |
| 3c | Document tampering | ⬜ ELA heuristic exists | Baseline → fine-tune | SIDTD + team-made mock Indian-style SPECIMEN IDs |
| 3d | Face-to-ID | 🟡 Evaluated, problem found | Fix detector, re-test | Stronger detector (RetinaFace/MTCNN), re-run LFW, own-device test |
| 4 | Fusion & decision | 🟡 Escalation floor works | New verdicts: Trusted / Needs secondary verification / High-risk / Insufficient evidence + recommended actions; calibration | Calibrate scores on dev, learn weights, set "rarely Trusted" operating point |
| 5 | Backend integration | ⬜ | Put winning models behind the existing endpoints | Same API, swap heuristic for model, CPU inference |
| 6 | Security layer | 🟡 Started | Threat-intel lookup, audit log, security-team alert, login + HTTPS | Teammate's branch; curated indicator list; hash-chained log |
| 7 | Hardware | ✅ Voice + camera on glasses | Feedback device, gateway (see §4) | — |
| 8 | End-to-end evaluation | ⬜ | Scenario tests (video call, voice call, in-person ID), latency | Scripted scenarios on the glasses |
| 9 | Write-up | 🟡 Patent draft, mid-sem report | Final report, paper (Mannat), patent filing | Results feed straight from `eval/results/` |

**Timeline:** 21–23 Nov voice XLS-R + glasses test + face-to-ID fix + new verdicts · 22–27 Nov face & document models · 24–28 Nov security layer + backend integration · 27 Nov–1 Dec fusion calibration + end-to-end tests + latency · 1–4 Dec report, paper, patent, demo rehearsal.

---

## 4. The five extended features — status and how

| Feature | What it is | Status | How we'd build it | By 5 Dec? |
|---|---|---|---|---|
| **On-device TinyML feature extraction** | Glasses compute compact features instead of sending raw audio/images (privacy + bandwidth) | ⬜ Not started | ESP32-S3 computes log-mel / MFCC frames with ESP-DSP; send features, not audio. Catch: our voice models read the raw waveform, so this needs a feature-based model variant | Feasibility demo only (compute features on-device, measure time and size); full model on-device = future work |
| **Phone gateway relay** | Glasses → department phone/app → backend, instead of glasses → Wi-Fi directly | ⬜ Not started (today the phone hotspot only relays at network level) | Phone app receives clips over BLE/Wi-Fi, adds HTTPS + device policy, forwards to backend | Described in report; future work |
| **Bone-conduction feedback** | Discreet verdict the wearer feels/hears, instead of the LED | ⬜ Not started (LED blink patterns work today) | Small vibration motor or bone-conduction exciter + amplifier on a GPIO/PWM pin; distinct pattern per verdict | Possible if the part is bought (≈1 day); otherwise future work |
| **Full security-operations dashboard** | Security-team view: incidents, risk, modality results, matched indicators, case status, analyst feedback | ⬜ Building blocks exist: verdict log + `/sessions` API, audit log in progress | Minimal incidents page in the existing React dashboard reading `/sessions` + threat-intel matches | Minimal page possible; full SOC console = future work |
| **Coercion-language detection** | Flags urgency / authority / secrecy / payment pressure in what the caller says | ⬜ Not started | Speech-to-text (Whisper, Hindi + English) → rule-based cues first, then a small classifier → coercion score into fusion. Transcripts never stored | Future work (rule-based prototype only if time allows) |

---

## 5. Questions to ask her

1. **Operating rule:** tune so attacks are almost never called "Trusted"; uncertain cases → "Needs secondary verification". OK?
2. **Choosing approaches:** each module deploys whichever approach wins on real-world / own-device tests, fixed in advance, with all approaches (including failures) reported — even if a learned heuristic wins. OK?
3. **Patent vs. public repo:** the GitHub repo has been public since May. File the IDF before anything else is published?
4. Which of the five extended features does she want built vs. described for 5 Dec?

## 6. Quick answers if asked

- **Why not just tune the heuristic?** We did — learned its weights (32.0%); it's still wrong 1 in 3 and fails on the glasses mic's narrow band.
- **Why not build your own model?** We trained one from scratch with the same pipeline (40.1% real-world) and reproduced it on a second GPU — reported alongside the others.
- **Why did voice take so long?** It built the evaluation framework, datasets and training pipeline that the face and document modules now reuse.
- **Why glasses, not an app?** Works across every call platform, needs no software on locked-down government systems, never touches call data, hands-free, and covers in-person ID checks.
- **Privacy?** Nothing biometric is stored; every check compares only against what's presented in that interaction; uploads deleted after each request (fits DPDP Act data minimisation).
