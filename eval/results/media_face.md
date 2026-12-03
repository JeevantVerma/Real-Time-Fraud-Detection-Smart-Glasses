# Face on original media: real people vs AI avatars (no capture chain)

Videos: [('real1', 'VN20261201_212315.mp4'), ('real2', 'WIN_20261201_23_08_21_Pro.mp4'), ('fake1', 'screen-capture (1).mp4'), ('fake2', 'screen-capture.mp4')]. One frame per 5-s segment: 171 real / 108 AI. No face found (CNN not evaluated): 0 real / 2 AI.
Frames of one video are correlated, so CIs are optimistic; real and AI videos may also differ in recording/encoding.

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Face heuristic | media | 171 / 108 | 43.08% [37.06%, 48.91%] | 0.6587 | 0.9350 | 37.04% | 49.12% |
| Face heuristic, learned weights | media | 171 / 108 | 49.10% [41.89%, 55.27%] | 0.6480 | -0.0161 | 4.63% | 94.15% |
| Face CNN fine-tuned (EfficientNet-B0, FF++) | media | 171 / 106 | 72.58% [67.58%, 79.10%] | 0.1933 | 0.5010 | 99.06% | 2.92% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.
