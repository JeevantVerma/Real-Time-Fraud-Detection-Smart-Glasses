# Voice — effect of the glasses' microphone front end (30 Nov 2026)

Firmware `conditionAudio()` (firmware/src/microphone.cpp): one-pole DC/rumble high-pass
(a = 0.97, ~76 Hz at 16 kHz), then `MIC_GAIN` = 10 with int16 saturation, applied to every
capture. Reproduce: `backend\.venv\Scripts\python.exe eval/voice/check_front_end.py --limit 3000`.

## Filter response
| Frequency | 50 Hz | 85 Hz | 100 Hz | 150 Hz | 200 Hz | 300 Hz | 1 kHz | 3.4 kHz | 7 kHz |
|---|---|---|---|---|---|---|---|---|---|
| Gain (dB) | −5.5 | −2.8 | −2.2 | −1.2 | −0.7 | −0.4 | −0.2 | −0.1 | −0.1 |

## Discrimination with vs without the filter (deployed learned-weight voice model, same clips)
| Test set (sampled) | Clips (genuine / AI) | EER without → with | AUC without → with | Decisions flipped | Score correlation |
|---|---|---|---|---|---|
| ASVspoof 2019 LA eval | 309 / 2,691 | 33.00% → 33.26% | 0.725 → 0.724 | 1.5% | 0.998 |
| In-the-Wild | 1,904 / 1,096 | 31.74% → 33.13% | 0.736 → 0.723 | 2.0% | 0.995 |

Benchmark clips have no rumble, so here the filter can only cost; the cost is small and within
the confidence intervals of the full-set results (±4–6 points). On the glasses' audio, which
does carry rumble absent from all training data, removing it moved a rumble-polluted genuine
clip from 0.43 to 0.69.

## Why the gain is needed (level, not loudness, of the features)
The three features are level-invariant in theory, but each has a `+1e-9` guard term that
dominates at very low signal levels. Raw glasses audio (RMS ~0.004) is in that region:

| hwtest6 (genuine, normal voice) | gain 1 | 3 | **10** | 30 | 100 |
|---|---|---|---|---|---|
| RMS | 0.004 | 0.013 | **0.042** | 0.125 | 0.370 |
| clipped | 0% | 0% | **0%** | 0% | 4.6% |
| energy-variance feature | 9.8e−8 | 4.7e−4 | **1.96e−2** | 2.14e−2 | 2.17e−2 |
| score | 0.842 | 0.772 | **0.738** | 0.737 | 0.757 |

The features settle from gain ≈10 and stay put until clipping starts (≈100). The same
corruption appears if a benchmark clip is made 30× quieter (energy variance 1.9e−2 → 7.9e−8).
So the gain restores correct feature values; it does not push scores towards "genuine".

## Conclusion
A fixed linear filter + gain applied identically to genuine and AI audio cannot create or
erase a difference between them; only clipping (non-linear) could, and the firmware logs it.
Own-device (T3) recordings are made with the front end, so the T3 results measure the
deployed pipeline exactly.
