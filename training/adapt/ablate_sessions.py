"""Run: backend/.venv/Scripts/python.exe training/adapt/ablate_sessions.py  (results: eval/results/adapt_ablation.md)

Which training recordings mattered? Refit the adapted voice model on subsets of the training
videos (same dev videos, same threshold rule) and score the held-out tests. Test sets untouched."""
import csv
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "eval"), str(REPO / "training/voice")]
import metrics
from heuristic_logreg import fit_logreg

W = REPO.parent / "datasets/adapt_2026-12-03"
videos = {r[0]: r[3] for r in csv.reader(open(W / "videos.csv", encoding="utf-8"))}
rows = list(csv.DictReader(open(W / "voice.csv", encoding="utf-8")))
X = lambda rs: np.log(np.maximum(np.array([[float(r[c]) for c in ("hf", "cstd", "ev")] for r in rs]), 1e-12))
y = lambda rs: np.array([r["label"] == "bonafide" for r in rs])
dev = [r for r in rows if r["set"] == "train_videos" and r["split"] == "dev"]
tests = {k: [r for r in rows if r["set"] == k] for k in ("media", "glasses", "media_call")}

kinds = {
    "WhatsApp real": lambda n: n.startswith("WhatsApp"),
    "Meet real calls": lambda n: n.startswith("meet_call"),
    "actor clip": lambda n: n.startswith("Yale"),
    "screen-captured avatars": lambda n: n.startswith("screen-capture") or n.startswith("VN2026"),
    "D-ID + Vidnoz (watermarked)": lambda n: n.startswith("Untitled") or n.startswith("Avatar"),
}


def run(name, keep):
    tr = [r for r in rows if r["set"] == "train_videos" and r["split"] == "train" and keep(videos[r["video"]])]
    if len(set(y(tr))) < 2:
        print(f"{name:45s} skipped (one class)")
        return
    mu, sd = X(tr).mean(0), X(tr).std(0) + 1e-9
    w = fit_logreg((X(tr) - mu) / sd, y(tr).astype(float))
    sc = lambda rs: np.clip((X(rs) - mu) / sd, -5, 5) @ w[1:] + w[0]
    d = sc(dev)
    thr = metrics.eer(d[y(dev)], d[~y(dev)])[1]
    out = [f"{name:45s} n_train={len(tr):3d}"]
    for k in ("media", "glasses"):
        s, t = sc(tests[k]), y(tests[k])
        out.append(f"{k}: EER {metrics.eer(s[t], s[~t])[0]:5.1%} AIacc {np.mean(s[~t] > thr):5.1%} genAcc {np.mean(s[t] > thr):5.1%}")
    s = sc(tests["media_call"])
    out.append(f"call genAcc {np.mean(s > thr):5.1%}")
    print(" | ".join(out))


run("all training videos", lambda n: True)
for k, f in kinds.items():
    run(f"without {k}", lambda n, f=f: not f(n))
run("only WhatsApp real + D-ID/Vidnoz (first batch)", lambda n: kinds["WhatsApp real"](n) or kinds["D-ID + Vidnoz (watermarked)"](n))
run("first batch + screen-captured avatars (no Meet)", lambda n: not kinds["Meet real calls"](n) and not kinds["actor clip"](n))
