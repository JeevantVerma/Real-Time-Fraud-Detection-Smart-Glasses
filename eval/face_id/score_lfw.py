"""Face-to-ID matching on the LFW verification protocol (docs/EVALUATION_PLAN.md §4).

Scores the *deployed* pipeline from routes/face.py: DeepFace Facenet embeddings
with the OpenCV detector (enforce_detection=False), cosine distance, and the
route's similarity = clip(1 - distance / 0.8, 0, 1). Embeddings are computed
once per image (same as DeepFace.verify does per pair).

Genuine = same person ("bonafide"), impostor = different people ("attack"), so
APCER here is the false match rate (FMR) and BPCER the false non-match rate (FNMR).

Runs in the backend venv:
  backend\\.venv\\Scripts\\python.exe eval/face_id/score_lfw.py --root C:/.../datasets/LFW
"""

import argparse
import sys
import tarfile
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "eval"))
import metrics  # noqa: E402
import scorefile  # noqa: E402

DETECTOR = "opencv"  # set from --detector in main(); module-level so Pool workers see it


def read_pairs(root: Path):
    """LFW pairs.txt: 10 folds x (300 matched + 300 mismatched) pairs."""
    lines = (root / "pairs.txt").read_text().split("\n")
    n_folds, n = map(int, lines[0].split())
    img = lambda name, k: root / "lfw" / name / f"{name}_{int(k):04d}.jpg"
    pairs, i = [], 1
    for fold in range(n_folds):
        for same in (True, False):
            for _ in range(n):
                f = lines[i].split("\t")
                i += 1
                a, b = (img(f[0], f[1]), img(f[0], f[2])) if same else (img(f[0], f[1]), img(f[2], f[3]))
                pairs.append(dict(fold=fold, same=same, a=a, b=b))
    return pairs


def _init_worker(detector):
    global DETECTOR
    DETECTOR = detector


def embed(path):
    from deepface import DeepFace
    try:
        r = DeepFace.represent(img_path=str(path), model_name="Facenet", detector_backend=DETECTOR,
                               enforce_detection=False)
        return np.asarray(r[0]["embedding"], dtype=np.float64)
    except Exception as exc:  # the route falls back to a fixed score on failure; count these
        print(f"  embed failed {path.name}: {exc}")
        return None


def cosine_distance(u, v):
    return 1.0 - float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True, help="folder holding lfw.tgz (or extracted lfw/) and pairs.txt")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--detector", default="opencv", help="DeepFace detector backend (deployed: opencv)")
    p.add_argument("--out", default=None, help="default: eval/scores/face_id/deepface_facenet_<detector>__lfw.csv")
    p.add_argument("--results", default=None, help="default: eval/results/face_id[_<detector>].md")
    args = p.parse_args()
    method = f"DeepFace Facenet + {args.detector} detector" + (" (deployed)" if args.detector == "opencv" else "")
    args.out = args.out or str(REPO_ROOT / "eval" / "scores" / "face_id" / f"deepface_facenet_{args.detector}__lfw.csv")
    args.results = args.results or str(REPO_ROOT / "eval" / "results" /
                                        ("face_id.md" if args.detector == "opencv" else f"face_id_{args.detector}.md"))
    root = Path(args.root)

    if not (root / "lfw").is_dir():
        print("extracting lfw.tgz ...")
        with tarfile.open(root / "lfw.tgz") as tf:
            tf.extractall(root, filter="data")

    pairs = read_pairs(root)
    images = sorted({x for pr in pairs for x in (pr["a"], pr["b"])})
    print(f"{len(pairs)} pairs, {len(images)} unique images")
    t0 = time.time()
    with Pool(args.workers, initializer=_init_worker, initargs=(args.detector,)) as pool:
        embs = dict(zip(images, pool.map(embed, images, chunksize=16)))
    print(f"embedded in {(time.time() - t0) / 60:.1f} min, {sum(e is None for e in embs.values())} failures")

    rows, sims = [], []
    for k, pr in enumerate(pairs):
        ea, eb = embs[pr["a"]], embs[pr["b"]]
        sim = 0.30 if ea is None or eb is None else max(0.0, min(1.0, 1.0 - cosine_distance(ea, eb) / 0.8))
        sims.append(sim)
        rows.append(dict(id=f"pair{k:04d}", label="bonafide" if pr["same"] else "attack", score=f"{sim:.6f}",
                         subset="lfw", attack_type="" if pr["same"] else "impostor", device="", speaker_id=""))
    scorefile.write(args.out, rows, dict(module="face_id", method=method, model=f"DeepFace Facenet, {args.detector} detector",
                                         dataset="lfw", input_policy="as deployed in routes/face.py"))

    s, same = np.array(sims), np.array([pr["same"] for pr in pairs])
    folds = np.array([pr["fold"] for pr in pairs])
    bona, imp = s[same], s[~same]
    eer, eer_thr = metrics.eer(bona, imp)
    lo, hi = metrics.bootstrap_ci(lambda b, a: metrics.eer(b, a)[0], s, same, n_boot=1000)
    auc = metrics.auc(bona, imp)

    # Operating points. "verified" in the route = DeepFace's own cosine threshold 0.40 -> similarity 0.50;
    # fusion flags a modality below 0.65. Neither is tuned on LFW.
    fixed = [("DeepFace `verified` (distance 0.40 → similarity 0.50)", 0.50),
             ("Fusion flag threshold (similarity 0.65)", 0.65)]
    lines = [f"# Face-to-ID matching — LFW verification protocol — {args.detector} detector", "",
             f"Pipeline: {method} (same scoring as `routes/face.py`). {len(pairs)} pairs "
             f"({same.sum()} genuine / {(~same).sum()} impostor), 10 folds. FMR = impostor pair accepted "
             "(APCER); FNMR = genuine pair rejected (BPCER).", "",
             "| Measure | Value |", "|---|---|",
             f"| EER [95% CI] | {100 * eer:.2f}% [{100 * lo:.2f}%, {100 * hi:.2f}%] |",
             f"| AUC | {auc:.4f} |"]
    for name, thr in fixed:
        fmr, fnmr = metrics.rates_at(bona, imp, thr)
        lines.append(f"| {name}: FMR / FNMR | {100 * fmr:.2f}% / {100 * fnmr:.2f}% |")

    # Target FMR <= 1% (docs/THREAT_MODEL.md §5): threshold chosen on 9 folds, applied to the held-out fold.
    fmr_l, fnmr_l, thr_l = [], [], []
    for f in range(folds.max() + 1):
        tr, te = folds != f, folds == f
        imp_tr = np.sort(s[tr & ~same])
        thr = imp_tr[int(np.ceil(0.99 * imp_tr.size)) - 1]  # at most 1% of training impostors score above
        fmr, fnmr = metrics.rates_at(s[te & same], s[te & ~same], thr)
        fmr_l.append(fmr), fnmr_l.append(fnmr), thr_l.append(thr)
    lines.append(f"| Target FMR ≤ 1% (threshold set on 9 folds, tested on the 10th): FMR / FNMR | "
                 f"{100 * np.mean(fmr_l):.2f}% / {100 * np.mean(fnmr_l):.2f}% (threshold ≈ {np.mean(thr_l):.3f}) |")
    lines += ["", "Images where no face is detected still get an embedding of the whole frame "
              "(`enforce_detection=False`, as deployed)."]
    Path(args.results).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
