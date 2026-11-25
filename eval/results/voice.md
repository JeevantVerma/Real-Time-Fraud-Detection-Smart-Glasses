| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Heuristic | asvspoof2019_la_eval | 7355 / 63882 | 46.81% [44.95%, 48.61%] | 0.5240 | 0.4000 | 25.32% | 68.31% |
| Heuristic, learned weights | asvspoof2019_la_eval | 7355 / 63882 | 33.43% [31.03%, 35.42%] | 0.7262 | 0.1210 | 22.04% | 48.51% |
| AASIST-L pretrained | asvspoof2019_la_eval | 7355 / 63882 | 0.99% [0.74%, 1.31%] | 0.9992 | -0.9485 | 11.17% | 0.10% |
| AASIST-L fine-tuned (RawBoost+channel) | asvspoof2019_la_eval | 7355 / 63882 | 1.92% [1.50%, 2.36%] | 0.9979 | 0.6238 | 4.75% | 0.52% |
| AASIST-L from scratch (RawBoost+channel) | asvspoof2019_la_eval | 7355 / 63882 | 3.10% [2.36%, 3.82%] | 0.9956 | 0.2108 | 5.47% | 1.36% |
| Fusion: heuristic-LR + AASIST-L fine-tuned (RawBoost+channel) | asvspoof2019_la_eval | 7355 / 63882 | 1.85% [1.40%, 2.24%] | 0.9981 | -0.2020 | 4.45% | 0.49% |
| Heuristic | in_the_wild | 19963 / 11816 | 50.50% [39.54%, 54.64%] | 0.5515 | 0.4000 | 19.66% | 81.33% |
| Heuristic, learned weights | in_the_wild | 19963 / 11816 | 31.96% [27.57%, 37.96%] | 0.7397 | 0.1210 | 28.86% | 35.42% |
| AASIST-L pretrained | in_the_wild | 19963 / 11816 | 44.45% [35.98%, 53.75%] | 0.5896 | -0.9485 | 36.58% | 50.59% |
| AASIST-L fine-tuned (RawBoost+channel) | in_the_wild | 19963 / 11816 | 43.83% [37.95%, 48.71%] | 0.6159 | 0.6238 | 3.96% | 80.40% |
| AASIST-L from scratch (RawBoost+channel) | in_the_wild | 19963 / 11816 | 40.13% [35.87%, 44.16%] | 0.6434 | 0.2108 | 15.39% | 65.60% |
| Fusion: heuristic-LR + AASIST-L fine-tuned (RawBoost+channel) | in_the_wild | 19963 / 11816 | 39.27% [34.20%, 43.32%] | 0.6777 | -0.2020 | 2.73% | 76.84% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.

**Heuristic — asvspoof2019_la_eval, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| A07 | 4914 | 44.67% |
| A08 | 4914 | 37.84% |
| A09 | 4914 | 34.73% |
| A10 | 4914 | 42.24% |
| A11 | 4914 | 38.48% |
| A12 | 4914 | 55.15% |
| A13 | 4914 | 63.28% |
| A14 | 4914 | 39.28% |
| A15 | 4914 | 45.65% |
| A16 | 4914 | 47.31% |
| A17 | 4914 | 50.86% |
| A18 | 4914 | 54.04% |
| A19 | 4914 | 55.04% |

**Heuristic, learned weights — asvspoof2019_la_eval, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| A07 | 4914 | 27.57% |
| A08 | 4914 | 15.83% |
| A09 | 4914 | 7.04% |
| A10 | 4914 | 25.64% |
| A11 | 4914 | 20.17% |
| A12 | 4914 | 38.40% |
| A13 | 4914 | 44.26% |
| A14 | 4914 | 27.07% |
| A15 | 4914 | 26.82% |
| A16 | 4914 | 36.67% |
| A17 | 4914 | 43.44% |
| A18 | 4914 | 45.99% |
| A19 | 4914 | 57.73% |

**AASIST-L pretrained — asvspoof2019_la_eval, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| A07 | 4914 | 0.55% |
| A08 | 4914 | 0.20% |
| A09 | 4914 | 0.00% |
| A10 | 4914 | 1.00% |
| A11 | 4914 | 0.14% |
| A12 | 4914 | 0.69% |
| A13 | 4914 | 0.20% |
| A14 | 4914 | 0.06% |
| A15 | 4914 | 0.57% |
| A16 | 4914 | 0.63% |
| A17 | 4914 | 1.91% |
| A18 | 4914 | 3.05% |
| A19 | 4914 | 0.71% |

**AASIST-L fine-tuned (RawBoost+channel) — asvspoof2019_la_eval, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| A07 | 4914 | 0.29% |
| A08 | 4914 | 0.55% |
| A09 | 4914 | 0.00% |
| A10 | 4914 | 1.00% |
| A11 | 4914 | 0.22% |
| A12 | 4914 | 0.94% |
| A13 | 4914 | 0.14% |
| A14 | 4914 | 0.12% |
| A15 | 4914 | 0.51% |
| A16 | 4914 | 1.10% |
| A17 | 4914 | 5.45% |
| A18 | 4914 | 4.05% |
| A19 | 4914 | 1.08% |

**AASIST-L from scratch (RawBoost+channel) — asvspoof2019_la_eval, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| A07 | 4914 | 0.45% |
| A08 | 4914 | 0.45% |
| A09 | 4914 | 0.04% |
| A10 | 4914 | 0.75% |
| A11 | 4914 | 0.26% |
| A12 | 4914 | 1.28% |
| A13 | 4914 | 0.16% |
| A14 | 4914 | 0.15% |
| A15 | 4914 | 0.81% |
| A16 | 4914 | 2.67% |
| A17 | 4914 | 10.20% |
| A18 | 4914 | 3.81% |
| A19 | 4914 | 1.67% |

**Fusion: heuristic-LR + AASIST-L fine-tuned (RawBoost+channel) — asvspoof2019_la_eval, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| A07 | 4914 | 0.26% |
| A08 | 4914 | 0.42% |
| A09 | 4914 | 0.00% |
| A10 | 4914 | 0.86% |
| A11 | 4914 | 0.20% |
| A12 | 4914 | 0.86% |
| A13 | 4914 | 0.12% |
| A14 | 4914 | 0.12% |
| A15 | 4914 | 0.41% |
| A16 | 4914 | 1.02% |
| A17 | 4914 | 5.21% |
| A18 | 4914 | 3.81% |
| A19 | 4914 | 1.08% |

**Heuristic — in_the_wild, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| (none) | 11816 | 50.50% |

**Heuristic, learned weights — in_the_wild, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| (none) | 11816 | 31.96% |

**AASIST-L pretrained — in_the_wild, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| (none) | 11816 | 44.45% |

**AASIST-L fine-tuned (RawBoost+channel) — in_the_wild, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| (none) | 11816 | 43.83% |

**AASIST-L from scratch (RawBoost+channel) — in_the_wild, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| (none) | 11816 | 40.13% |

**Fusion: heuristic-LR + AASIST-L fine-tuned (RawBoost+channel) — in_the_wild, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| (none) | 11816 | 39.27% |
