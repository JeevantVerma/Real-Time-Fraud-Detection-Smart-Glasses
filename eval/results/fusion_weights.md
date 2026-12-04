# Fusion weight sensitivity (video call)

Held-out 5-s segments (original media videos and the screen-recorded real call), adapted models, fused as the server does, with the voice share of the voice + face weight varied. The deployed split is 50:50 (0.35 / 0.35). Verdict counts: Trusted / Needs secondary / High-risk / Insufficient evidence. A sensitivity check only: the deployed weights were not changed or chosen from it.

Segments: 297 (both checks scored: 235).

| Voice share | Verdicts changed vs 50:50 | Genuine T/S/H/I | AI avatar T/S/H/I |
|---|---|---|---|
| 30% | 5/297 | 77/57/12/43 | 0/0/93/15 |
| 40% | 1/297 | 77/57/12/43 | 0/0/93/15 |
| 50% | 0/297 | 78/56/12/43 | 0/0/93/15 |
| 60% | 2/297 | 76/58/12/43 | 0/0/93/15 |
| 70% | 5/297 | 73/61/12/43 | 0/0/93/15 |

Segments where both checks pass (the only ones the weights can affect; the escalation floor decides the rest): 90/297.
