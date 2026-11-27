| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Document heuristic (ELA) | sidtd_test | 80 / 99 | 50.00% [50.00%, 50.00%] | 0.5000 | 0.8490 | 100.00% | 0.00% |
| Document heuristic, learned weights | sidtd_test | 80 / 99 | 32.41% [23.49%, 40.33%] | 0.8029 | -0.3780 | 37.37% | 28.75% |
| Document CNN fine-tuned (EfficientNet-B0, SIDTD) | sidtd_test | 80 / 99 | 13.95% [8.92%, 20.10%] | 0.9395 | 0.5469 | 13.13% | 20.00% |
| Document heuristic (ELA) | sidtd_unseen | 200 / 242 | 50.00% [50.00%, 50.00%] | 0.5000 | 0.8490 | 100.00% | 0.00% |
| Document heuristic, learned weights | sidtd_unseen | 200 / 242 | 18.09% [13.15%, 23.07%] | 0.9031 | -0.3780 | 67.77% | 0.50% |
| Document CNN fine-tuned (EfficientNet-B0, SIDTD) | sidtd_unseen | 200 / 242 | 47.72% [43.23%, 50.60%] | 0.5779 | 0.5469 | 0.00% | 100.00% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.

**Document heuristic (ELA) — sidtd_test, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Crop_and_Replace | 7 | 50.00% |
| Inpaint_and_Rewrite | 92 | 50.00% |

**Document heuristic, learned weights — sidtd_test, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Crop_and_Replace | 7 | 28.66% |
| Inpaint_and_Rewrite | 92 | 32.55% |

**Document CNN fine-tuned (EfficientNet-B0, SIDTD) — sidtd_test, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Crop_and_Replace | 7 | 26.79% |
| Inpaint_and_Rewrite | 92 | 12.77% |

**Document heuristic (ELA) — sidtd_unseen, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Crop_and_Replace | 24 | 50.00% |
| Inpaint_and_Rewrite | 218 | 50.00% |

**Document heuristic, learned weights — sidtd_unseen, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Crop_and_Replace | 24 | 20.92% |
| Inpaint_and_Rewrite | 218 | 17.94% |

**Document CNN fine-tuned (EfficientNet-B0, SIDTD) — sidtd_unseen, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Crop_and_Replace | 24 | 50.00% |
| Inpaint_and_Rewrite | 218 | 47.60% |
