| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| AASIST-L fine-tuned (RawBoost+channel) | voice | 20 / 20 | 20.00% [7.50%, 40.00%] | 0.8175 | 0.6238 | 0.00% | 100.00% |
| AASIST-L pretrained | voice | 20 / 20 | 75.00% [60.00%, 90.00%] | 0.1375 | -0.9485 | 10.00% | 100.00% |
| AASIST-L from scratch (RawBoost+channel) | voice | 20 / 20 | 20.00% [10.00%, 35.00%] | 0.8675 | 0.2108 | 0.00% | 75.00% |
| Heuristic, learned weights | t3_laptop_call | 20 / 20 | 20.00% [7.50%, 35.00%] | 0.8800 | 0.1210 | 100.00% | 0.00% |
| Heuristic | t3_laptop_call | 20 / 20 | 52.50% [40.00%, 65.00%] | 0.4562 | 0.4000 | 5.00% | 100.00% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.
