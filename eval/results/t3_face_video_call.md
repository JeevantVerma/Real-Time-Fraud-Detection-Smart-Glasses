# Own-device face (T3): genuine video call vs deepfake on screen

No face found by MTCNN (CNN not evaluated, as deployed): 0 genuine / 0 attack photos. Single frames, scored with thresholds frozen on FF++ validation.

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Face heuristic | t3_video_call | 20 / 20 | 77.50% [65.00%, 90.00%] | 0.2250 | 0.9350 | 0.00% | 100.00% |
| Face heuristic, learned weights | t3_video_call | 20 / 20 | 20.00% [7.50%, 35.00%] | 0.8550 | -0.0161 | 0.00% | 100.00% |
| Face CNN fine-tuned (EfficientNet-B0, FF++) | t3_video_call | 20 / 20 | 40.00% [22.50%, 55.00%] | 0.6500 | 0.5010 | 45.00% | 30.00% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.
