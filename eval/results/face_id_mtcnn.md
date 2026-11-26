# Face-to-ID matching — LFW verification protocol — mtcnn detector

Pipeline: DeepFace Facenet + mtcnn detector (same scoring as `routes/face.py`). 6000 pairs (3000 genuine / 3000 impostor), 10 folds. FMR = impostor pair accepted (APCER); FNMR = genuine pair rejected (BPCER).

| Measure | Value |
|---|---|
| EER [95% CI] | 8.20% [7.43%, 9.00%] |
| AUC | 0.9568 |
| DeepFace `verified` (distance 0.40 → similarity 0.50): FMR / FNMR | 0.03% / 32.00% |
| Fusion flag threshold (similarity 0.65): FMR / FNMR | 0.00% / 59.63% |
| Target FMR ≤ 1% (threshold set on 9 folds, tested on the 10th): FMR / FNMR | 1.03% / 14.53% (threshold ≈ 0.312) |

Images where no face is detected still get an embedding of the whole frame (`enforce_detection=False`, as deployed).
