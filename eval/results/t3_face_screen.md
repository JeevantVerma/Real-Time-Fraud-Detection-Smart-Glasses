# Own-device face (T3): real vs deepfake videos on the same laptop screen (matched)

No face found by MTCNN (CNN not evaluated, as deployed): 1 genuine / 0 attack photos. Single frames, scored with thresholds frozen on FF++ validation.

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Face heuristic | t3_screen | 15 / 20 | 59.17% [42.50%, 73.33%] | 0.4317 | 0.9350 | 0.00% | 93.33% |
| Face heuristic, learned weights | t3_screen | 14 / 20 | 43.93% [20.71%, 67.14%] | 0.5893 | -0.0161 | 0.00% | 100.00% |
| Face CNN fine-tuned (EfficientNet-B0, FF++) | t3_screen | 14 / 20 | 64.64% [43.93%, 80.39%] | 0.3393 | 0.5010 | 45.00% | 78.57% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.
