"""Face ladder rungs 1–2 on FaceForensics++ (c23, official split), scored per video.

Rung 1 — the deployed hand-set heuristic (analyze_facial_liveness) on the full frame.
Rung 2 — the same three features (Laplacian variance, FFT ratio, chroma variance) with
weights learned on the FF++ train split: class-balanced logistic regression on
log-scaled, standardised features (same recipe as the voice ablation).

Frame scores are averaged per video. Frames where the Haar gate finds no face keep the
deployed behaviour (heuristic 0.05; learned rung: lowest training score), so missing
faces count against the video, as they would live. Writes standard score files for
val (thresholds are frozen on it) and test.

Runs in the backend venv, CPU:
  backend\\.venv\\Scripts\\python.exe training/face/face_heuristics.py --frames C:/.../datasets/FaceForensics/frames
"""

import argparse
import csv
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "eval"))
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT / "training" / "voice"))
import scorefile  # noqa: E402
from heuristic_logreg import fit_logreg  # noqa: E402
from utils.anti_spoofing import analyze_facial_liveness, face_features  # noqa: E402

FRAMES_ROOT = None


def _init(root):
    global FRAMES_ROOT
    FRAMES_ROOT = Path(root)


def per_frame(row):
    path = FRAMES_ROOT / row["frame_path"]
    feats = face_features(cv2.imread(str(path)))
    heuristic = analyze_facial_liveness(str(path))["face_liveness_score"]
    return heuristic, (None if feats is None else feats[:3])


def video_rows(rows, frame_scores, method, split):
    """Average frame scores per video -> score-file rows."""
    by_video = defaultdict(list)
    for r, s in zip(rows, frame_scores):
        by_video[(r["label"], r["method"], r["video"])].append(s)
    out = []
    for (label, m, video), scores in sorted(by_video.items()):
        out.append(dict(id=f"{m}/{video}", label="bonafide" if label == "real" else "attack",
                        score=f"{float(np.mean(scores)):.6f}", subset=f"ffpp_c23_{split}",
                        attack_type="" if label == "real" else m, device="",
                        speaker_id=video.split("_")[0]))  # target identity -> cluster bootstrap
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--frames", required=True, help="FaceForensics/frames (contains index.csv)")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--out-dir", default=str(REPO_ROOT / "eval" / "scores" / "face"))
    args = p.parse_args()
    root, out = Path(args.frames), Path(args.out_dir)
    with open(root / "index.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    with Pool(args.workers, initializer=_init, initargs=(str(root),)) as pool:
        results = pool.map(per_frame, rows, chunksize=64)

    # Rung 2: learned weights, trained on train frames with a detected face only.
    split = np.array([r["split"] for r in rows])
    is_real = np.array([r["label"] == "real" for r in rows])
    has = np.array([res[1] is not None for res in results])
    F = np.array([res[1] if res[1] is not None else (1.0, 1.0, 1.0) for res in results], dtype=float)
    Z = np.log(np.maximum(F, 1e-12))
    tr = (split == "train") & has
    mu, sd = Z[tr].mean(0), Z[tr].std(0) + 1e-12
    w = fit_logreg((Z[tr] - mu) / sd, is_real[tr].astype(float))
    learned = np.c_[np.ones(len(Z)), (Z - mu) / sd] @ w
    learned[~has] = learned[tr].min()
    print("face learned weights (bias, log laplacian_var, log freq_ratio, log chroma_var):", np.round(w, 3))
    print(f"frames with a Haar face: {has.mean():.1%} (train {has[split == 'train'].mean():.1%})")

    heuristic = np.array([res[0] for res in results])
    for s in ("val", "test"):
        sel = split == s
        sub_rows = [r for r, k in zip(rows, sel) if k]
        for tag, method, scores, model in (
                ("heuristic", "Face heuristic", heuristic, "hand-set rules on 3 features (deployed)"),
                ("heuristic-lr", "Face heuristic, learned weights", learned,
                 "logistic regression on the 3 face features, trained on FF++ train")):
            scorefile.write(out / f"face_{tag}__ffpp_c23_{s}.csv", video_rows(sub_rows, scores[sel], method, s),
                            dict(module="face", method=method, model=model, dataset=f"ffpp_c23_{s}",
                                 trained_on="ffpp_c23_train" if tag == "heuristic-lr" else None,
                                 weights=[round(float(v), 6) for v in w] if tag == "heuristic-lr" else None,
                                 mu=[round(float(v), 6) for v in mu] if tag == "heuristic-lr" else None,
                                 sd=[round(float(v), 6) for v in sd] if tag == "heuristic-lr" else None,
                                 input_policy="full frame (<=640 px wide), Haar face gate, mean over frames per video"))
            print(f"wrote face_{tag}__ffpp_c23_{s}.csv")


if __name__ == "__main__":
    main()
