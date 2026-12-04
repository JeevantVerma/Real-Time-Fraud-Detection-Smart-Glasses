# Known limitations: what does not work well, why, and why it was not fixed

Real-Time Fraud Detection Smart Glasses — status as of 4 December 2026.

This document lists every weak result and open problem in the project. For each one it gives the measured number,
the cause, why it could not be fixed within this project, and what would fix it. Every number comes from
`eval/results/*.md`. Test sets were never used for training or for setting thresholds.

**How to read the numbers.**
- **EER** (equal error rate) is the error rate at the threshold where false accepts equal false rejects. Lower is
  better; 50% means chance.
- **"Accepted"** means a module score above the 0.65 pass line used by fusion.
- **Verdicts:** T = Trusted, S = Needs secondary verification, H = High-risk impersonation.

---

## 1. Constraints that apply to everything

| Constraint | What it means in practice |
|---|---|
| **Time** | One semester. The redesigned system (gateway, retrained models, enclosure) came together in the last two weeks, so several problems were found only days before the evaluation. |
| **Data from our own device** | Only consenting team members and volunteers could be recorded. All own-device results come from a handful of people and a few hundred clips, so confidence intervals are wide. |
| **No real identity documents** | Real ID cards cannot be collected, and forged ones must not be made, for legal and ethical reasons. The document module could only be trained on SIDTD, a synthetic public dataset, and tested on SPECIMEN mock cards. |
| **Hardware** | XIAO ESP32-S3 Sense: a 240 MHz microcontroller, a narrow-band PDM microphone and a 640×480 camera (OV3660) in a small 3D-printed pod. These are the right size and cost for glasses (about Rs. 3,100), but they limit what any model can see or hear. |
| **Compute** | Training ran on a 6 GB laptop GPU, plus limited time on a borrowed RTX A4500 server. Large self-supervised models could be tested but not fine-tuned seriously. |
| **No stored biometrics (by design)** | Every check compares only against what is presented in the same interaction. This protects privacy (DPDP Act 2023), but rules out enrolling known people, which would make matching much easier. |
| **Test-set discipline** | In-the-Wild, the glasses recordings, the original four media videos and the screen-recorded test call are test-only. A problem seen on them cannot be "fixed" by tuning on them; doing so would make the reported numbers meaningless. |

---

## 2. Voice

### 2.1 Benchmark accuracy does not transfer to real-world audio
- **Measured.** Pretrained AASIST-L: 0.99% EER on ASVspoof 2019 LA, but 44.45% on In-the-Wild (real-world deepfakes).
  - Fine-tuned: 43.8%.
  - Trained from scratch: 40.1%.
  - A small learned-weight model on three signal features: 31.96%, the best of six approaches.
- **Why.** ASVspoof attacks are produced by a fixed set of older systems recorded in clean conditions. Real-world
  deepfakes use other generators, compression and recording chains. Large models learn the benchmark's artefacts,
  not "synthetic speech" in general.
- **Why not fixed.** It would need large, varied real-world training data, and In-the-Wild may only be used for
  testing. Newer pretrained detectors from Hugging Face did not solve it either (§2.5).
- **What would fix it.** Training on many current generators (e.g. MLAAD) together with audio recorded through the
  wearable, with a real-world development set for model selection.

### 2.2 The glasses microphone is narrow-band and quiet
- **Measured.**
  - The hand-set heuristic rejected 12 of 12 genuine clips recorded through the glasses.
  - Inside the pod, speech was only 0.3–1% of full scale under a DC offset and sub-100 Hz rumble, so genuine speech
    fell below the speech gate and was not scored at all.
- **Why.** The board's PDM microphone has little energy above a few kHz. Published detectors and our first heuristic
  rely on high-frequency cues.
- **What was done.** The firmware now applies a ~76 Hz high-pass filter and a gain (×20). After that, 10 of 12
  five-second segments were scored.
- **Why not fully fixed.** The microphone is part of the board; a better microphone means new hardware and a new
  enclosure.

### 2.3 Thresholds frozen on benchmark data are wrong on our device
- **Measured.** Through the glasses, the default voice model accepted 20 of 20 AI-avatar calls, while still separating
  genuine from AI (20% EER). The problem is where the pass line sits, not whether the model ranks clips correctly.
- **Why.** The pass line was frozen on ASVspoof development data, which has a different microphone and channel.
- **Why not fixed.** Moving the threshold needs a separate own-device development set. Moving it on the test
  recordings would be tuning on the test set (§1).
- **What would fix it.** A few hundred own-device clips set aside only for calibration.

### 2.4 The retrained (adapted) voice model is specific to the video-call channel
This is the model used for the demo (`FDS_MODEL_SET=adapted`).
- **Measured (gains).**
  - Media voice EER 18.5% → 3.2%.
  - AI voices accepted through the glasses 100% → 20%.
  - On the glasses on 4 Dec, no AI-avatar cycle was rated Trusted (0 of 9).
- **Measured (costs).**
  - A teammate speaking **live, in person** to the glasses got 1 T / 2 S / 5 H in 8 cycles; the default model
    accepted these clips.
  - Real-people media segments sent to secondary verification rose from 7 to 56.
  - One genuine video-call cycle in five flipped to High-risk after a noise burst.
- **Why.**
  - The model's largest weight is on the high-frequency energy ratio.
  - All its genuine training clips were calls and phone videos, whose top end is cut by codecs and speakers. Its AI
    clips were clean screen captures. It partly learned "full-bandwidth audio = AI".
  - Live speech has a full top end, so it reads as AI.
  - A click, tap or rustle adds high-frequency energy. A pause makes room noise a larger share of the clip.
  - Each verdict uses a single 5-s window, so one bad window shows directly.
- **Why not fixed.**
  - It was found on the hardware the night before the evaluation.
  - A fix needs new consented in-person recordings, retraining and re-validation, and swapping models without
    testing them would risk the demo.
  - The retraining set is small: about 20 videos and 431 voice clips.
- **What would fix it.**
  - Compute the features on speech frames only.
  - Add live in-person speech to training.
  - Combine several windows before giving a verdict.
- **Mitigation in the system.** In-person mode does not send voice (§6).

### 2.5 Newer pretrained detectors did not help
- **Measured.** The best Hugging Face model (wav2vec 2.0 XLS-R) reached 14.3% EER on our media but accepted every AI
  voice through the glasses. Another separated our media perfectly but in reverse (AUC 0.00), i.e. it keys on the
  recording channel. The face ViTs were at chance.
- **Why not pursued.** Fine-tuning XLS-R on MLAAD (12 modern TTS systems) was possible on the server, but MLAAD has no
  wearable-channel audio, so it would not address the glasses problem, and the time was better spent on our own
  recordings.

### 2.6 Real-world results vary between identical training runs
- **Measured.** Two identical AASIST-L trainings reached the same development EER (2.94% vs 3.37%), but 40.1% vs 45.3%
  on In-the-Wild.
- **Meaning.** Real-world differences of a few points between deep models are within run-to-run noise. Conclusions
  were drawn only from larger gaps.

---

## 3. Face (deepfake / liveness)

### 3.1 The FaceForensics++ model is inverted on 2026 commercial avatars
- **Measured.** EfficientNet-B0 scores 12.9% EER on FaceForensics++. On our media it scored 72.9% EER (AUC 0.19): it
  ranked the commercial AI avatars as *more* genuine than real people.
- **Why.** FaceForensics++ contains 2019-era face swaps and reenactments with blending artefacts. Current avatar
  generators (e.g. D-ID, Vidnoz) synthesise the whole face cleanly, so those artefacts are missing, and their
  smooth, well-lit faces look "cleaner" than real webcam video.
- **What was done.** Retraining on new avatar and real videos brought media EER to 20.6%.

### 3.2 No face-model gain through the glasses camera
- **Measured.**
  - The face CNN through the glasses: 40% EER (default) and 50% (retrained), i.e. near chance.
  - The simpler face features with learned weights did better (20% on video calls).
- **Why.**
  - At 640×480, a face on a laptop screen at arm's length is small and soft.
  - The camera's auto-exposure burned the bright screen to white until it was fixed on 30 Nov.
  - The screen adds moiré and glare.
  - The CNN never saw images from this camera.
- **Why not fixed.** It needs a higher-resolution capture, or a better camera module and optics, plus training images
  taken through the glasses. Neither fit the time left, and changing the camera settings risked the working pipeline.

### 3.3 No defence against printed photos or screen replays of a real person
- The face model is trained for deepfakes, not presentation attacks (holding up a photo or a phone). This needs a
  separate presentation-attack detector and data. It is listed as future work.

---

## 4. Document check (removed from the in-person verdict; future work)

Since 4 Dec the in-person scenario requires only face-to-ID matching, and the gateway no longer sends the ID card to
`/document-check`. The endpoint remains in the backend but is not used by the demo or the final report. A forged ID
that carries the presenter's own photograph is therefore not detected. The findings below are why.

### 4.1 The method cannot see forgery through a camera
- **Measured.**
  - On SIDTD: 18.1% EER on unseen document types, but at its frozen threshold 67.8% of forgeries were accepted.
  - On our SPECIMEN mock cards: 44.4% EER, and every clean digital card was flagged as forged.
  - In the demo dry run, a matching card still gave High-risk because the document score was 0.09 (the reason it was
    removed; a matching card is now Trusted).
- **Why.**
  - Error level analysis detects *digital* edits: pasted regions re-compress differently from the rest of the JPEG.
  - When a card is printed and then photographed by the glasses, that trace is erased; the new photo has one uniform
    compression history.
  - Detecting a printed or screen-displayed fake is a different problem (presentation-attack detection), which needs
    texture, moiré, reflection and hologram cues.
  - The model has only two features and was trained on synthetic SIDTD images with their own compression history. Our
    flat, sharp-edged mock graphics happen to look like edits to it.
- **Why not fixed.**
  - There is no dataset of genuine and forged *physical* cards photographed through our camera, and we cannot legally
    create one with real IDs.
  - The deep CNN tried instead (14.0% on known types) collapsed on unseen types (47.7%).
- **What would fix it.** A presentation-attack detector trained on camera-captured cards, and localised forgery
  detection, built with a partner who can supply lawful specimen documents.

### 4.2 The document path on the hardware is new and untested
- Until 4 Dec the glasses could only send an ID photo with the BOOT button held, and could not send the face and the ID
  together.
- The new in-person mode (face → LED cue → ID card, in one cycle) compiles and passes the gateway tests, but **has not
  been run on the glasses yet**, and a physical card through the glasses camera has never been tested.

---

## 5. Face-to-ID matching

- **Measured.** On our mock cards, same-person and other-person pairs were perfectly separated (0% EER). But at the
  threshold set on LFW, 44% of other-person pairs between two team members were accepted.
- **Why.**
  - The pass line was set on LFW celebrity photos, not on our capture conditions.
  - Two team members of similar appearance and a small test make this especially visible.
  - Through the glasses, an ID portrait held at arm's length fills only a small part of the 640×480 frame. The detector may
    not find a face at all (the result is then "not evaluated"), and when it does, the image is too blurry to compare
    well.
- **Why not fixed.**
  - Re-setting the threshold needs a separate calibration set (§2.3).
  - Higher-resolution ID capture (the OV3660 supports 2048×1536) needs camera re-configuration between shots, which
    was not safe to attempt before the demo.
- **What would fix it.**
  - Per-deployment calibration.
  - Higher-resolution ID capture.
  - Checking thresholds across demographic groups.

---

## 6. Scenarios, fusion and the in-person case

- **The in-person own-device set was never recorded:** a live person vs a photograph, and a physical ID through the
  glasses. There was no time, and the glasses could not send face and ID together until 4 Dec. In-person accuracy
  through the hardware is therefore **unknown**.
- **In person, voice is not sent.** The visitor is physically present, so the threat is a forged ID, not a cloned
  voice. This also avoids §2.4. It is a design choice and can be switched back (`IN_PERSON_SEND_VOICE`).
- **Fusion weights and thresholds are set by hand** (voice 0.35, face 0.35, face-to-ID 0.15; 0.65 pass line). Learning
  them needs labelled own-device sessions from all scenarios, which do not exist yet. Only the ratios matter, and the
  escalation floor decides every case where a check fails: on 297 held-out video-call segments, moving the voice share
  from 30% to 70% changed at most 5 verdicts (`eval/results/fusion_weights.md`).

---

## 7. Edge processing (TinyML) and the offline verdict

- **What TinyML means here.** On-device voice feature extraction plus a learned logistic-regression classifier on the
  ESP32-S3. There is no neural network and no TensorFlow Lite model. Deep models do not fit the time and memory budget
  of this microcontroller.
- **Feature extraction takes 1.30 s per 5-s clip**, missing the 1-s target. The FFTs run in plain C++ on the CPU;
  the ESP32-S3's vector (DSP) instructions were not used. Optimising this was less important than correctness, and
  verdicts still arrive within the 10-s target.
- **The glasses carry the default voice model, not the retrained one.** When the server is unreachable, the glasses'
  own verdict accepted 9 of 9 AI-avatar cycles, so an offline verdict cannot catch an AI voice. The retrained weights
  were not flashed because that model rejects live in-person speech (§2.4).

---

## 8. System and hardware

- **Wi-Fi dependence.** The glasses need a 2.4 GHz network with a good signal. On weak links (down to −94 dBm),
  uploads failed. On the phone hotspot (−41 dBm), 58 of 59 cycles succeeded.
- **The server runs on a laptop** on the same hotspot. A real deployment needs a hosted server with a proper TLS
  certificate; HTTPS is supported by the gateway, but the demonstration certificate is pending.
- **Battery life has not been measured.**
- **The wearer app is a web page.** Verdicts pushed while Chrome is in the background appear only when the app is
  brought back. A native app with system notifications is future work.
- **The gateway has no user login yet.** The glasses authenticate with a device token; the app interface is open on
  the local network.
- **Verdicts can wait up to 13.8 s** when the server is down (the gateway waits for it before falling back), and the
  first cycle after a server restart takes about 16 s while models load.

---

## 9. Out of scope (deliberately not built)

| Item | Reason |
|---|---|
| Bone-conduction audio feedback | Replaced by app notification and vibration. Extra hardware in the pod, and not needed to show detection. |
| Coercion-language detection (Hindi/English speech-to-text) | Needs speech recognition and labelled scam-call data; outside the detection core. |
| Indian-language voice test sets | No time to source and validate them; all voice results are on English or mixed data. |
| Checking official letters and orders | A separate document-understanding problem. |
| Robustness to replay and adversarial inputs | Requires a dedicated attack study. |
| Pilot with a government department | Requires institutional approval beyond a student project. |

---

## 10. One-paragraph summary for the viva

The system works end to end on real hardware: verdicts arrive 2–3 s after each 5-second clip, and 58 of 59 cycles were
delivered. Its detection results are honest but not yet reliable enough for deployment. Models trained on public
benchmarks separate genuine from fake on our data, but their thresholds are wrong for our device. Retraining on a few
hundred of our own clips fixed most of that for video calls, but not for live in-person speech. The face model gains
little through a 640×480 camera. The document check cannot detect forgery after a card is printed and photographed. All
of these trace back to one cause: **too little data from our own microphone and camera**, under the time, legal and
hardware constraints above. Each limitation has a concrete next step, listed in the report's Future Work (Section 6.4).
