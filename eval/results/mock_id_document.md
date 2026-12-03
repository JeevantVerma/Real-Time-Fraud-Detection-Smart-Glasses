# Document check on SPECIMEN mock staff IDs (own media, digital cards)

18 genuine cards (2 consenting members x 3 portraits x 3 fictional designs, saved once as JPEG) vs 36 tampered (each card edited twice: photo_swap, text_edit; re-saved as JPEG). Digital files, not photographed by a camera: this tests the forgery signal itself; a camera photo of a printed or on-screen card adds its own compression and blur. Cards are correlated (same layouts and people), so CIs are optimistic.

Reading: the learned-weight model ranks tampered cards lower on average (right direction, AUC above 0.5) but every clean digital card, genuine or not, falls below the SIDTD-frozen threshold: flat computer-drawn cards have far lower compression error than SIDTD's photographed ID templates. The two global ELA statistics also cannot localise a small pasted patch (text_edit at chance). Finding: needs localised forgery maps and training on camera-captured cards.

| Method | Test set | Bona fide / attack | EER [95% CI] | AUC | Frozen thr. | APCER | BPCER |
|---|---|---|---|---|---|---|---|
| Document heuristic (ELA) | mock_id | 18 / 36 | 50.00% [50.00%, 50.00%] | 0.5000 | 0.8490 | 100.00% | 0.00% |
| Document heuristic, learned weights | mock_id | 18 / 36 | 44.44% [27.78%, 56.94%] | 0.6420 | -0.3780 | 0.00% | 100.00% |

EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen from that method's dev set (docs/EVALUATION_PLAN.md §3). CIs: bootstrap, resampled by speaker where IDs exist.

**Document heuristic (ELA) — mock_id, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| photo_swap | 18 | 50.00% |
| text_edit | 18 | 50.00% |

**Document heuristic, learned weights — mock_id, EER by attack_type** (each vs. all bona fide)

| attack_type | n | EER |
|---|---|---|
| photo_swap | 18 | 38.89% |
| text_edit | 18 | 50.00% |
