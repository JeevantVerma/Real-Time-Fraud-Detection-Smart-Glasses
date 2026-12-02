# Own-device fusion (T3): verdicts on recorded interactions

Each recording cycle (voice clip + the photo taken right after it) is one interaction, fused with the deployed rules (utils/scoring.py). Attacks should rarely reach Trusted.

## Video call

| Interactions | n | TRUSTED | NEEDS_SECONDARY_VERIFICATION | HIGH_RISK_IMPERSONATION | INSUFFICIENT_EVIDENCE |
|---|---|---|---|---|---|
| genuine video calls | 20 | 14 | 5 | 1 | 0 |
| deepfake + AI voice | 20 | 5 | 15 | 0 | 0 |
