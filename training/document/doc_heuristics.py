"""Document ladder rungs 1–2 on SIDTD templates (split: training/document/sidtd.py).

Rung 1 — the deployed ELA heuristic (analyze_document_authenticity), image as provided.
Rung 2 — the same features (ELA std, ELA mean, portrait found) with weights learned on
the train split: class-balanced logistic regression on standardised log-ELA features
(same recipe as the voice and face ablations). Score files for val (thresholds frozen
on it), test (same document types) and unseen (two held-out document types).

Runs in the backend venv, CPU:
  backend\\.venv\\Scripts\\python.exe training/document/doc_heuristics.py --root C:/.../datasets/SIDTD
"""

import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "eval"))
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT / "training" / "voice"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scorefile  # noqa: E402
import sidtd  # noqa: E402
from heuristic_logreg import fit_logreg  # noqa: E402
from utils.anti_spoofing import analyze_document_authenticity  # noqa: E402


def per_image(path):
    r = analyze_document_authenticity(path)
    d = r["details"]
    return r["doc_authenticity_score"], (d["ela_std"], d["ela_mean"], float(d["faces_found"] > 0))


def score_rows(rows, scores, split):
    return [dict(id=Path(r["path"]).name, label=r["label"], score=f"{float(s):.6f}", subset=f"sidtd_{split}",
                 attack_type=r["ctype"], device="", speaker_id=r["src"]) for r, s in zip(rows, scores)]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True, help="SIDTD root (contains templates/)")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--out-dir", default=str(REPO_ROOT / "eval" / "scores" / "document"))
    args = p.parse_args()
    rows = sidtd.build(args.root)
    with Pool(args.workers) as pool:
        res = pool.map(per_image, [r["path"] for r in rows], chunksize=8)

    heuristic = np.array([h for h, _ in res])
    F = np.array([f for _, f in res], dtype=float)
    X = np.c_[np.log(np.maximum(F[:, :2], 1e-6)), F[:, 2]]
    split = np.array([r["split"] for r in rows])
    y = np.array([r["label"] == "bonafide" for r in rows], dtype=float)
    tr = split == "train"
    mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-12
    w = fit_logreg((X[tr] - mu) / sd, y[tr])
    learned = np.c_[np.ones(len(X)), (X - mu) / sd] @ w
    print("document learned weights (bias, log ela_std, log ela_mean, portrait):", np.round(w, 3))

    out = Path(args.out_dir)
    for s in ("val", "test", "unseen"):
        sel = split == s
        sub = [r for r, k in zip(rows, sel) if k]
        for tag, method, scores, extra in (
                ("heuristic", "Document heuristic (ELA)", heuristic, {}),
                ("heuristic-lr", "Document heuristic, learned weights", learned,
                 dict(trained_on="sidtd_train", weights=[round(float(v), 6) for v in w],
                      mu=[round(float(v), 6) for v in mu], sd=[round(float(v), 6) for v in sd]))):
            scorefile.write(out / f"doc_{tag}__sidtd_{s}.csv", score_rows(sub, scores[sel], s),
                            dict(module="document", method=method, dataset=f"sidtd_{s}",
                                 input_policy="SIDTD template image as provided", **extra))
            print(f"wrote doc_{tag}__sidtd_{s}.csv")


if __name__ == "__main__":
    main()
