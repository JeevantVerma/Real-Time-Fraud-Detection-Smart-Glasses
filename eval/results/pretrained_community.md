# Newer community detectors (Hugging Face) on our data — extra ladder rung, 3 Dec 2026

Run on the GPU server (RTX A4500) with `eval/run_pretrained_hf.py` (copied next to `eval/metrics.py` in a data bundle). Each model's
pass mark is frozen at its EER point on its dev set (voice: 3,000 ASVspoof 2019 LA dev clips; face: 560 + 560
FaceForensics++ val crops); test sets = our original media (speech-gated 5-s segments / MTCNN face crops, as in
`media_*.md`) and the glasses video-call recordings. Which output means "real" was read from each model's labels.
`abhishtagatya/wav2vec2-base-960h-itw-deepfake` was excluded: it was trained on In-the-Wild, our T2 test set.

| Module | Model | Test | Real / AI | EER | AUC | AI accepted (APCER) | Real rejected (BPCER) |
|---|---|---|---|---|---|---|---|
| voice | Gustking/wav2vec2-large-xlsr-deepfake-audio-classification | ASVspoof dev | 300 / 2700 | 1.96% | 0.997 | 1.93% | 2.00% |
| voice | Gustking XLS-R | our videos | 127 / 90 | 14.31% | 0.927 | 10.00% | 14.17% |
| voice | Gustking XLS-R | glasses | 20 / 20 | 25.00% | 0.760 | 100.00% | 5.00% |
| voice | MelodyMachine/Deepfake-audio-detection | ASVspoof dev | 300 / 2700 | 10.69% | 0.957 | 10.70% | 10.67% |
| voice | MelodyMachine | our videos | 127 / 90 | 100.00% | 0.000 | 98.89% | 100.00% |
| voice | MelodyMachine | glasses | 20 / 20 | 65.00% | 0.318 | 0.00% | 100.00% |
| voice | OBITO03/Deepfakewav2vec2 | all sets | | identical to Gustking on every row (same weights) | | | |
| face | dima806/deepfake_vs_real_image_detection | FF++ val | 560 / 560 | 47.68% | 0.535 | 47.68% | 47.68% |
| face | dima806 ViT | our videos | 171 / 106 | 52.73% | 0.516 | 28.30% | 58.48% |
| face | dima806 ViT | glasses call | 20 / 20 | 45.00% | 0.630 | 45.00% | 35.00% |
| face | prithivMLmods/Deep-Fake-Detector-v2-Model | FF++ val | 560 / 560 | 50.89% | 0.504 | 50.89% | 50.89% |
| face | prithiv v2 ViT | our videos | 171 / 106 | 32.88% | 0.708 | 33.02% | 30.99% |
| face | prithiv v2 ViT | glasses call | 20 / 20 | 80.00% | 0.180 | 70.00% | 80.00% |

Findings. The XLS-R model is the strongest pretrained voice detector on our videos (14.3% EER, and its benchmark
threshold transferred reasonably: 10% / 14%), better than our deployed default (18.5%) but well behind the model
retrained on our clips (3.2%, `adapt_deployed.md`); through the glasses it accepts every AI voice, like the
default. MelodyMachine separates our videos perfectly but in the reverse direction (AUC 0.00): it keys on the
recording channel, not on synthesis — reversing it after seeing the test would be tuning on the test set. Both face
ViTs are at chance on FaceForensics++ itself and on our data. Conclusion: no downloaded model beats the models
retrained on our own clips; the glasses channel remains the open problem. Fine-tuning XLS-R on MLAAD (12 modern TTS
systems downloaded to the server) was not run: MLAAD has no wearable-channel audio, so it would not address it.
