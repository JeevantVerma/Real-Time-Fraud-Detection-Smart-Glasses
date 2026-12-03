# End-to-end run on the glasses (`glasses_gateway` build), 4 Dec 2026, 00:00–00:19

Setup: XIAO ESP32-S3 Sense in the printed pod, firmware env `glasses_gateway` (on-device voice features + default
voice classifier + image-quality check), phone gateway on a OnePlus Nord 3 (Termux) over its own 2.4 GHz hotspot
(glasses RSSI −41 dBm), analysis server on a laptop on the same hotspot with `FDS_MODEL_SET=adapted`. Logs reset
before the run (gateway restarted, audit database moved to `archive/`). Sources: the glasses' serial log
(timestamped), the gateway's `/app/history`, the server's audit chain (`/sessions/verify`: 48 records, chain intact).
Scenario set to `video_call` in the wearer app from 00:05:58. Every cycle = 5 s recording, then processing, then
a 12 s pause (one verdict about every 19 s).

## Timing (P-08, P-09)

| Step | Measured on the board |
|---|---|
| Voice features on device (80,000 samples) | 1.30 s every cycle (target was under 1 s — missed) |
| On-device voice classifier | under 1 ms (included in the line above) |
| Image-quality check (1/4-scale decode) | 0.22–0.24 s |
| End of 5-s clip → verdict on the glasses and in the app (voice + face, server up) | 1.6–3.1 s, typically 2.1–2.3 s |
| Start of speech → verdict | about 7–8 s (target about 10 s — met) |
| Power-on → first verdict | 13 s (Wi-Fi 5 s, camera ready at 6 s) |
| First cycle after a server restart | 15.7 s (models still loading); next cycle 2.2 s |

The on-device classifier matched the server's default voice model on the same features to 3 decimals on 7
hardware clips (e.g. 0.8199 vs 0.820, 0.9482 vs 0.948).

## Reliability (P-10)

59 cycles in 19 minutes. 58 verdicts reached the wearer app. The one that did not was during the deliberate
server outage (below). No unplanned upload failure or Wi-Fi drop (verdicts arrived every 18–19 s throughout).

## Offline fallback (P-11)

Server stopped at about 00:17:
- Cycle with speech: the gateway waited for the server, then returned the glasses' own voice verdict, marked offline
  (Trusted, on-device liveness 0.979), 13.8 s after the clip.
- Cycle with no speech: nothing to fall back on; the gateway answered HTTP 503 twice and the glasses showed their own
  (empty) result after 26.9 s.
- Server restarted: the next cycle went through online (15.7 s, models loading), the one after in 2.2 s, with no
  action on the glasses or the phone.

The on-device model is the default one: it accepted 9 of 9 AI-avatar cycles below, so an offline verdict cannot
catch an AI voice.

## Image-quality check on the board (TC09)

Frames that were dark or blurred were not sent (e.g. brightness 8.6–23.9 with sharpness 96–232 → skipped);
frames at brightness 31–88 → sent.

## Verdicts (retrained models on the server)

| Condition (window) | Speech cycles | Trusted | Secondary | High-risk | Voice accepted (≥ 0.65) | Face accepted |
|---|---|---|---|---|---|---|
| Live teammate talking to the glasses, in person (00:01:04–00:03:12) | 8 | 1 | 2 | 5 | 2 / 8 | 8 / 8 |
| Genuine video call on the laptop (00:05:58–00:07:09) | 5 | 4 | 0 | 1 | 4 / 5 | 5 / 5 |
| AI-avatar video on the laptop (00:12:47–00:15:51) | 9 | 0 | 5 | 4 | 4 / 9 | 4 / 9 |

Cycles with no speech gave Insufficient evidence; cycles where the camera found no face during the video-call
scenario (face required) also gave Insufficient evidence, as designed.

- **AI avatar:** no cycle reached Trusted. Voice and face failed in different cycles — in 3 of the 4 cycles where the
  voice passed, the face check failed — so both modules were needed.
- **Genuine video call:** the one High-risk cycle had a high-frequency energy ratio of 0.0035 against 0.00001–0.00003
  in the four Trusted cycles: a noise burst (tap, click or interruption) in that window.
- **Live in-person speech is outside the retrained voice model's channel.** Its largest weight is on the high-frequency
  energy ratio; its genuine training clips were all calls or phone videos (top end lost to codecs and speakers),
  while its AI clips were clean screen captures. A person speaking live has a full top end and is read as AI. The
  default model on the glasses accepted 7 of 7 of the in-person clips checked. Abrupt silences have the same effect:
  room noise makes up more of the clip, which raises the ratio.

Not changed tonight (the night before the demo). Future work: compute the voice features on speech frames only, add
live in-person speech to the training data, and combine several 5-s windows before giving a verdict.
