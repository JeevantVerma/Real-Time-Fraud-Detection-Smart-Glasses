| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Face heuristic | ffpp_c23_test | 140 / 700 | 49.07% [46.93%, 52.07%] | 0.5143 | 0.9350 | 58.29% | 43.57% |
| Face heuristic, learned weights | ffpp_c23_test | 140 / 700 | 44.43% [42.14%, 47.21%] | 0.5563 | -0.0161 | 42.57% | 49.29% |
| Face CNN fine-tuned (EfficientNet-B0, FF++) | ffpp_c23_test | 140 / 700 | 12.86% [9.29%, 15.79%] | 0.9486 | 0.5010 | 11.57% | 14.29% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.

**Face heuristic — ffpp_c23_test, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Deepfakes | 140 | 48.93% |
| Face2Face | 140 | 50.71% |
| FaceShifter | 140 | 46.07% |
| FaceSwap | 140 | 53.93% |
| NeuralTextures | 140 | 47.50% |

**Face heuristic, learned weights — ffpp_c23_test, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Deepfakes | 140 | 45.00% |
| Face2Face | 140 | 47.14% |
| FaceShifter | 140 | 39.29% |
| FaceSwap | 140 | 49.29% |
| NeuralTextures | 140 | 44.29% |

**Face CNN fine-tuned (EfficientNet-B0, FF++) — ffpp_c23_test, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| Deepfakes | 140 | 10.71% |
| Face2Face | 140 | 10.00% |
| FaceShifter | 140 | 10.71% |
| FaceSwap | 140 | 9.29% |
| NeuralTextures | 140 | 20.00% |
