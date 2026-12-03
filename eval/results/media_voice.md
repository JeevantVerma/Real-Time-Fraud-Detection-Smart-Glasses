# Voice on original media: real people vs AI avatars (no capture chain)

Videos: [('real1', 'VN20261201_212315.mp4'), ('real2', 'WIN_20261201_23_08_21_Pro.mp4'), ('fake1', 'screen-capture (1).mp4'), ('fake2', 'screen-capture.mp4')]. 5-s segments with speech: 127 real / 90 AI (no-speech segments not scored: 44 real / 18 AI).
Segments of one video are correlated, so CIs are optimistic; real and AI videos may also differ in recording/encoding.

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Heuristic | media | 127 / 90 | 91.67% [87.78%, 95.56%] | 0.0357 | 0.4000 | 83.33% | 100.00% |
| Heuristic, learned weights | media | 127 / 90 | 18.89% [13.36%, 23.48%] | 0.8999 | 0.1210 | 80.00% | 2.36% |
| AASIST-L pretrained | voice | 127 / 90 | 69.09% [62.61%, 75.57%] | 0.2675 | -0.9485 | 88.89% | 30.71% |
| AASIST-L fine-tuned (RawBoost+channel) | voice | 127 / 90 | 47.51% [38.74%, 54.00%] | 0.5381 | 0.6238 | 18.89% | 95.28% |
| AASIST-L from scratch (RawBoost+channel) | voice | 127 / 90 | 36.84% [29.96%, 42.93%] | 0.6482 | 0.2108 | 22.22% | 61.42% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.
