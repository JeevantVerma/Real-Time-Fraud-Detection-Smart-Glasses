# Face-to-ID on SPECIMEN mock staff IDs (own media)

Live photo = a frame from the member's own video (later part, segment >= 40, 6 per member); presented ID = a digital mock card (portrait taken from an earlier segment of the same video). Matched exactly as deployed (Facenet + MTCNN, raw similarity threshold 0.312 from LFW). Pairs where no face was found: 0. Only two people, and live/card faces come from the same recording session, so this is a functional check, not a population estimate.

| Pairs | n | Accepted as same person | Rejected | Mean similarity |
|---|---|---|---|---|
| same person | 108 | 108 (100.00%) | 0 | 0.908 |
| other person's genuine card | 108 | 45 (41.67%) | 63 | 0.304 |
| photo-swapped card, named holder presents it | 108 | 51 (47.22%) | 57 | 0.301 |

At the deployed threshold: false match rate 44.44%, false non-match rate 0.00%. EER 0.00%, AUC 1.0000 (threshold-free).
Genuine pairs: lowest similarity 0.831; impostor pairs: mean 0.302, highest 0.450.

Why impostors pass: on LFW (where the threshold was chosen) impostor pairs average 0.024; these two members' impostor pairs average 0.302, i.e. the model finds two people of similar age and appearance far more alike than LFW's mostly unrelated celebrity pairs (a known demographic effect of face recognisers trained on web celebrity data). The ranking is perfect; the LFW-chosen operating point does not transfer.

Post-hoc comparison only (not deployed, not chosen on this data): DeepFace's own default Facenet cutoff (cosine distance 0.40 = similarity 0.50) gives LFW FMR 0.03% / FNMR 32.00%, and here FMR 0.00% / FNMR 0.00%.
