# Adapting to modern AI avatars: old models vs models retrained on new videos

Training videos (none of them in any test set): 8 real + 9 AI-avatar for training, 2 real + 1 AI-avatar held out (by video) to pick the CNN epoch and freeze every adapted threshold; 7 of the training videos (watermarked avatar videos and one public clip) are used for training only, never dev (face frames capped). Test sets: the original 4 videos, the glasses recordings, and a screen-recorded real call of a test-set person (never in training), all untouched. Old rows use thresholds frozen on their original dev sets (ASVspoof / FF++), adapted rows on the adaptation dev set. Segments of one video are correlated, so CIs are optimistic.

## Voice, original media (real people vs AI avatars)

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Heuristic, learned weights | media | 127 / 90 | 18.89% [13.36%, 23.48%] | 0.8999 | 0.1210 | 80.00% | 2.36% |
| AASIST-L fine-tuned (RawBoost+channel) | voice | 127 / 90 | 47.51% [38.74%, 54.00%] | 0.5381 | 0.6238 | 18.89% | 95.28% |
| AASIST-L from scratch (RawBoost+channel) | voice | 127 / 90 | 36.84% [29.96%, 42.93%] | 0.6482 | 0.2108 | 22.22% | 61.42% |
| Voice learned weights, adapted | media | 127 / 90 | 3.24% [0.00%, 7.43%] | 0.9840 | 1.2339 | 3.33% | 33.07% |

## Face, original media (real people vs AI avatars)

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Face heuristic, learned weights | media | 171 / 108 | 49.10% [41.89%, 55.27%] | 0.6480 | -0.0161 | 4.63% | 94.15% |
| Face CNN fine-tuned (EfficientNet-B0, FF++) | media | 171 / 106 | 72.58% [67.58%, 79.10%] | 0.1933 | 0.5010 | 99.06% | 2.92% |
| Face learned weights, adapted | media | 171 / 108 | 48.34% [41.89%, 55.56%] | 0.6923 | -0.7582 | 37.04% | 49.12% |
| Face CNN, adapted (FF++ model fine-tuned on new avatar/real videos) | media | 171 / 106 | 18.79% [13.33%, 23.79%] | 0.8816 | -0.8885 | 13.21% | 28.07% |

## Voice, glasses (genuine call vs AI voice)

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Heuristic, learned weights | t3_laptop_call | 20 / 20 | 20.00% [7.50%, 35.00%] | 0.8800 | 0.1210 | 100.00% | 0.00% |
| Voice learned weights, adapted | t3_laptop_call | 20 / 20 | 15.00% [5.00%, 27.50%] | 0.8875 | 1.2339 | 20.00% | 10.00% |

## Face, glasses (genuine video call vs avatar on screen)

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Face heuristic, learned weights | t3_video_call | 20 / 20 | 20.00% [7.50%, 35.00%] | 0.8550 | -0.0161 | 0.00% | 100.00% |
| Face CNN fine-tuned (EfficientNet-B0, FF++) | t3_video_call | 20 / 20 | 40.00% [22.50%, 55.00%] | 0.6500 | 0.5010 | 45.00% | 30.00% |
| Face learned weights, adapted | t3_video_call | 20 / 20 | 15.00% [5.00%, 32.50%] | 0.9075 | -0.7582 | 0.00% | 95.00% |
| Face CNN, adapted (FF++ model fine-tuned on new avatar/real videos) | t3_video_call | 20 / 20 | 45.00% [29.94%, 65.00%] | 0.5050 | -0.8885 | 100.00% | 15.00% |

## Voice, original media + screen-recorded real call (call person never in training)

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Heuristic, learned weights | media, media_call | 145 / 90 | 24.29% [19.10%, 30.04%] | 0.7882 | 0.1210 | 80.00% | 14.48% |
| Voice learned weights, adapted | media, media_call | 145 / 90 | 3.39% [0.00%, 7.68%] | 0.9860 | 1.2339 | 3.33% | 28.97% |

## Face, original media + screen-recorded real call (call person never in training)

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Face heuristic, learned weights | media, media_call | 189 / 108 | 45.44% [39.02%, 52.05%] | 0.6580 | -0.0161 | 4.63% | 94.71% |
| Face CNN fine-tuned (EfficientNet-B0, FF++) | media, media_call | 189 / 106 | 74.57% [69.35%, 81.04%] | 0.1790 | 0.5010 | 99.06% | 2.65% |
| Face learned weights, adapted | media, media_call | 189 / 108 | 44.44% [38.29%, 50.86%] | 0.7182 | -0.7582 | 37.04% | 44.44% |
| Face CNN, adapted (FF++ model fine-tuned on new avatar/real videos) | media, media_call | 189 / 106 | 17.96% [13.22%, 23.43%] | 0.8896 | -0.8885 | 13.21% | 25.93% |

Adaptation dev, Voice learned weights, adapted: EER 0.00%
Adaptation dev, Face learned weights, adapted: EER 0.00%
Adaptation dev, Face CNN, adapted (FF++ model fine-tuned on new avatar/real videos): EER 2.96%

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen on that method's dev set.

## Fusion on original media with adapted models (voice learned weights + face_lr-adapt, chosen on dev)

| Segments | n | TRUSTED | NEEDS_SECONDARY_VERIFICATION | HIGH_RISK_IMPERSONATION | INSUFFICIENT_EVIDENCE |
|---|---|---|---|---|---|
| real people | 171 | 43 | 71 | 20 | 37 |
| AI avatars | 108 | 0 | 1 | 101 | 6 |

## Fusion on the screen-recorded real call (extra test; every segment should be Trusted)

| Models | n | TRUSTED | NEEDS_SECONDARY_VERIFICATION | HIGH_RISK_IMPERSONATION | INSUFFICIENT_EVIDENCE |
|---|---|---|---|---|---|
| deployed (old) | 18 | 0 | 0 | 18 | 0 |
| adapted | 18 | 18 | 0 | 0 | 0 |
