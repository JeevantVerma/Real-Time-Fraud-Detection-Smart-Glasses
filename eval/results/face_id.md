# Face-to-ID matching — LFW verification protocol

Deployed pipeline (`routes/face.py`): DeepFace Facenet (deployed). 6000 pairs (3000 genuine / 3000 impostor), 10 folds. FMR = impostor pair accepted (APCER); FNMR = genuine pair rejected (BPCER).

| Measure | Value |
|---|---|
| EER [95% CI] | 16.00% [15.02%, 17.07%] |
| AUC | 0.9022 |
| DeepFace `verified` (distance 0.40 → similarity 0.50): FMR / FNMR | 0.40% / 40.60% |
| Fusion flag threshold (similarity 0.65): FMR / FNMR | 0.13% / 64.50% |
| Target FMR ≤ 1% (threshold set on 9 folds, tested on the 10th): FMR / FNMR | 1.00% / 27.17% (threshold ≈ 0.349) |

Images where no face is detected still get an embedding of the whole frame (`enforce_detection=False`, as deployed).
