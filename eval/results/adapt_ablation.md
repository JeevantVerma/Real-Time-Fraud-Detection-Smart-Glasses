# Which recording sessions mattered? (retraining ablation, 3 Dec 2026)

Each row refits the adapted model without one group of training videos; dev videos, threshold rule and
test sets (original media, glasses calls, screen-recorded real call) are unchanged. Glasses tests are 20 + 20
calls, so one call = 5 points. "acc" = accepted at the threshold frozen on the adaptation dev set.

## Voice (learned weights, `training/adapt/ablate_sessions.py`)

| Training videos | Media EER | Media AI acc | Media genuine acc | Glasses EER | Glasses AI acc | Glasses genuine acc | Real call genuine acc |
|---|---|---|---|---|---|---|---|
| all | 3.2% | 3.3% | 66.9% | 15.0% | 20.0% | 90.0% | 100% |
| without WhatsApp real | 3.2% | 3.3% | 78.7% | 15.0% | 25.0% | 95.0% | 100% |
| without Meet real calls | 3.2% | 3.3% | 70.1% | 15.0% | 25.0% | 95.0% | 100% |
| without actor clip | 4.6% | 2.2% | 43.3% | 20.0% | 10.0% | 65.0% | 100% |
| without screen-captured avatars | 4.6% | 3.3% | 55.1% | 10.0% | 20.0% | 95.0% | 100% |
| without D-ID + Vidnoz | 3.2% | 3.3% | 64.6% | 15.0% | 15.0% | 90.0% | 100% |
| first batch only (WhatsApp + D-ID/Vidnoz) | 4.6% | 2.2% | 48.8% | 10.0% | 15.0% | 90.0% | 100% |
| first batch + screen-captured avatars (no Meet, no actor clip) | 4.6% | 2.2% | 44.9% | 20.0% | 10.0% | 70.0% | 100% |
| *before retraining (deployed default)* | *18.5%* | *80%* | *98%* | *20.0%* | *100%* | *100%* | *0%* |

Separation is the same within noise for every subset: any current avatar + real-speech data gives most of the
gain. The subsets move the threshold (genuine acceptance) more than the separation.

## Face CNN (fine-tuned again without the two Meet calls; eval path, saved crops)

| Training videos | Media EER | Media AI acc | Media genuine acc | Real call genuine acc | Glasses AUC |
|---|---|---|---|---|---|
| all | 18.8% | 13% | 72% | 94% | 0.51 |
| without Meet real calls | 18.8% | 7% | 46% | 94% | 0.45 |
| *before retraining (FF++ model)* | *72.6%* | *99%* | *97%* | *100%* | *0.65* |

The Meet calls did not change separation; they made genuine faces score more genuine (median call logit
-0.8 -> +0.2), raising genuine acceptance on the original media from 46% to 72%.
