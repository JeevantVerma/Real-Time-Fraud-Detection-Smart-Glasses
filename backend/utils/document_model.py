"""Deployed document-tamper model: learned weights on the two ELA features.

Chosen by the approach ladder (eval/results/document.md): on SIDTD document types never
seen in training it reaches 18.1% EER (AUC 0.90), vs. 47.7% for the fine-tuned CNN (which
wins on the training document types, 14.0%, but does not transfer) and 50% for the
hand-set ELA rule. Trained by training/document/doc_heuristics.py — class-balanced
logistic regression on standardised log(ELA std), log(ELA mean), each capped at ±5 SD
so unusual photos can't be extrapolated to a confident verdict.

Output for fusion: a 0–1 score aligned so the threshold frozen on SIDTD validation lands
on fusion's 0.65 line. Caveat (reported): the unseen types were forged with the same
tools as the training data, so this measures new templates, not new forgery methods.
"""

import math

MODEL = {
    "name": "ELA features, learned weights (logistic regression)",
    "trained_on": "SIDTD templates, train split",
    "mu": (2.34651, 2.044287),        # mean of log(ela_std), log(ela_mean) on train
    "sd": (0.391265, 0.500548),
    "w": (-0.005011, -4.128795, 3.5375),
    "z_cap": 5.0,
    "threshold": -0.378001,           # EER threshold on SIDTD val (frozen)
}
FLAG_LINE = 0.65
_SHIFT = math.log(FLAG_LINE / (1 - FLAG_LINE)) - MODEL["threshold"]


def model_score(ela_std: float, ela_mean: float) -> float:
    w, cap = MODEL["w"], MODEL["z_cap"]
    z = [min(cap, max(-cap, (math.log(max(v, 1e-6)) - mu) / sd))
         for v, mu, sd in zip((ela_std, ela_mean), MODEL["mu"], MODEL["sd"])]
    return w[0] + w[1] * z[0] + w[2] * z[1]


def assess(ela_std: float, ela_mean: float) -> dict:
    s = model_score(ela_std, ela_mean)
    score = 1.0 / (1.0 + math.exp(-(s + _SHIFT)))
    return {"doc_authenticity_score": round(score, 4), "is_tampered": score < FLAG_LINE,
            "model_score": round(s, 6), "model": MODEL["name"]}
