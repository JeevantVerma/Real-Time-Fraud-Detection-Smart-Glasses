# Reproducibility: AASIST-L from scratch, two identical runs (In-the-Wild, test only)

Run 1: ../aasist/runs/aasist-l_scratch_both (original). Run 2: ../aasist/runs/aasist-l_scratch_both_tm (same pipeline and settings, trained on a teammate's RTX 4050). Development EER reproduced (channel-simulated dev 2.94% vs 3.37%); on In-the-Wild the two runs differ by about 5 points, so seed-to-seed variation on unseen real-world data is of the same size as several differences between approaches in the ladder.

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| AASIST-L from scratch (RawBoost+channel) | in_the_wild | 19963 / 11816 | 40.13% [35.87%, 44.16%] | 0.6434 | 0.2108 | 15.39% | 65.60% |
| AASIST-L from scratch, run 2 (RawBoost+channel) | in_the_wild | 19963 / 11816 | 45.30% [40.13%, 49.32%] | 0.5911 | -0.1379 | 13.94% | 74.17% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.
