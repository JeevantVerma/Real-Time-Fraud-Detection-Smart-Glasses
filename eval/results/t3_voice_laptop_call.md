# Own-device voice (T3): genuine call vs AI voice, same laptop speaker

Scored: 20 genuine / 20 AI clips. Gated as no speech (not scored, as deployed): 0 genuine / 0 AI.
AASIST rungs: run eval/voice/score_aasist.py on the frozen set (commands printed by this script).

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Heuristic | t3_laptop_call | 20 / 20 | 52.50% [40.00%, 65.00%] | 0.4562 | 0.4000 | 5.00% | 100.00% |
| Heuristic, learned weights | t3_laptop_call | 20 / 20 | 20.00% [7.50%, 35.00%] | 0.8800 | 0.1210 | 100.00% | 0.00% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.
