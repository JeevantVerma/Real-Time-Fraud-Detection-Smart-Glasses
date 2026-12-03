# Adapted vs default models, through the backend's own code path

Same test material as eval/results/adapt_media.md (original 4 videos, glasses recordings, the screen-recorded real call), scored by utils/voice_model.py and utils/face_model.py exactly as the server runs them, with FDS_MODEL_SET unset (default) or `adapted`. Accept = module score above fusion's 0.65 line. No-speech / no-face items are not scored.

| Module | Test set | Model set | Genuine accepted | AI accepted | EER | AUC |
|---|---|---|---|---|---|---|
| Voice | media | default | 124/127 (98%) | 72/90 (80%) | 18.5% | 0.90 |
| Voice | media | adapted | 85/127 (67%) | 3/90 (3%) | 3.2% | 0.98 |
| Voice | glasses | default | 20/20 (100%) | 20/20 (100%) | 20.0% | 0.88 |
| Voice | glasses | adapted | 18/20 (90%) | 4/20 (20%) | 15.0% | 0.89 |
| Voice | media_call | default | 0/18 (0%) | - | - | - |
| Voice | media_call | adapted | 18/18 (100%) | - | - | - |
| Face | media | default | 166/171 (97%) | 105/106 (99%) | 72.9% | 0.19 |
| Face | media | adapted | 146/171 (85%) | 26/106 (25%) | 20.6% | 0.87 |
| Face | glasses | default | 14/20 (70%) | 9/20 (45%) | 40.0% | 0.65 |
| Face | glasses | adapted | 17/20 (85%) | 20/20 (100%) | 50.0% | 0.52 |
| Face | media_call | default | 18/18 (100%) | - | - | - |
| Face | media_call | adapted | 18/18 (100%) | - | - | - |

## Fused video-call verdicts per 5-s segment (voice + face, as the server fuses them)

| Segments | Model set | n | TRUSTED | NEEDS_SECONDARY_VERIFICATION | HIGH_RISK_IMPERSONATION | INSUFFICIENT_EVIDENCE |
|---|---|---|---|---|---|---|
| real people (original videos) | default | 171 | 118 | 7 | 2 | 44 |
| real people (original videos) | adapted | 171 | 60 | 56 | 12 | 43 |
| AI avatars (original videos) | default | 108 | 71 | 19 | 0 | 18 |
| AI avatars (original videos) | adapted | 108 | 0 | 0 | 93 | 15 |
| screen-recorded real call | default | 18 | 0 | 0 | 18 | 0 |
| screen-recorded real call | adapted | 18 | 18 | 0 | 0 | 0 |

Models: default = Heuristic features, learned weights (logistic regression) + face_effb0.ts.pt; adapted = Heuristic features, learned weights (adapted to modern AI avatars) + face_effb0_adapt.ts.pt.

## Fused verdicts through the glasses (video-call recordings, voice clip + the photo after it)

Same pairing as eval/results/t3_fusion.md: `eval/score_t3.py --rec backend/debug_recordings/_T3_glasses_3dec`, run once with FDS_MODEL_SET unset and once with `adapted` (outputs to a scratch folder).

| Calls | Model set | n | TRUSTED | NEEDS_SECONDARY_VERIFICATION | HIGH_RISK_IMPERSONATION | INSUFFICIENT_EVIDENCE |
|---|---|---|---|---|---|---|
| genuine video calls | default | 20 | 14 | 5 | 1 | 0 |
| genuine video calls | adapted | 20 | 13 | 6 | 1 | 0 |
| AI-avatar calls | default | 20 | 5 | 15 | 0 | 0 |
| AI-avatar calls | adapted | 20 | 3 | 7 | 10 | 0 |
