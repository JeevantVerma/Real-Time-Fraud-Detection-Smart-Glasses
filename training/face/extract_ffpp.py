"""Sample frames + face crops from FaceForensics++ (c23) using the official split.

For each video: N evenly spaced frames, saved as (a) the full frame, downscaled to at
most 640 px wide — what the deployed face heuristic sees — and (b) an MTCNN face crop
(largest face, 1.3x margin, square, 224x224) — what the CNN is trained on. Frames with
no detected face keep the full frame and get has_crop=0.

Frames per video: train real 8, train fake 2 (5 methods, so classes stay roughly
balanced), val/test 4 for every video (video-level scores average these).

Runs in the backend venv (OpenCV + mtcnn), CPU only:
  backend\\.venv\\Scripts\\python.exe training/face/extract_ffpp.py --root C:/.../datasets/FaceForensics
Output: <root>/frames/{split}/{real|fake}/… and <root>/frames/index.csv
"""

import argparse
import csv
import json
import os
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

METHODS = ("Deepfakes", "Face2Face", "FaceSwap", "FaceShifter", "NeuralTextures")
FRAMES = {"train": {"real": 8, "fake": 2}, "val": {"real": 4, "fake": 4}, "test": {"real": 4, "fake": 4}}
_detector = None


def videos_for(root: Path, split: str):
    pairs = json.loads((root / "splits" / f"{split}.json").read_text())
    ids = sorted({i for p in pairs for i in p})
    out = [dict(split=split, label="real", method="original", video=i,
                path=root / "original_sequences" / "youtube" / "c23" / "videos" / f"{i}.mp4") for i in ids]
    for m in METHODS:
        for a, b in pairs:
            for v in (f"{a}_{b}", f"{b}_{a}"):
                out.append(dict(split=split, label="fake", method=m, video=v,
                                path=root / "manipulated_sequences" / m / "c23" / "videos" / f"{v}.mp4"))
    return out


def _crop(frame_bgr):
    global _detector
    if _detector is None:
        from mtcnn import MTCNN
        _detector = MTCNN()
    h, w = frame_bgr.shape[:2]
    faces = _detector.detect_faces(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    faces = [f for f in faces if f.get("confidence", 0) >= 0.9]
    if not faces:
        return None
    x, y, bw, bh = max(faces, key=lambda f: f["box"][2] * f["box"][3])["box"]
    cx, cy, side = x + bw / 2, y + bh / 2, max(bw, bh) * 1.3
    x0, y0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
    x1, y1 = int(min(w, cx + side / 2)), int(min(h, cy + side / 2))
    if x1 - x0 < 32 or y1 - y0 < 32:
        return None
    return cv2.resize(frame_bgr[y0:y1, x0:x1], (224, 224), interpolation=cv2.INTER_AREA)


def _rows_from_disk(v, out_root, n):
    """If every expected frame of this video is already on disk, rebuild its rows without decoding."""
    d = out_root / v["split"] / v["label"]
    rows = []
    for k in range(n):
        stem = f"{v['method']}_{v['video']}_{k}"
        frame_path, crop_path = d / "frames" / f"{stem}.jpg", d / "crops" / f"{stem}.jpg"
        if not frame_path.exists():
            return None
        has = crop_path.exists()
        rows.append(dict(split=v["split"], label=v["label"], method=v["method"], video=v["video"], frame=k,
                         frame_path=str(frame_path.relative_to(out_root)),
                         crop_path=str(crop_path.relative_to(out_root)) if has else "", has_crop=int(has)))
    return rows


def process(job):
    v, out_root = job
    n = FRAMES[v["split"]][v["label"]]
    done = _rows_from_disk(v, out_root, n)  # resume: a hung or killed run keeps its finished videos
    if done is not None:
        return done
    cap = cv2.VideoCapture(str(v["path"]))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    rows = []
    if total <= 0:
        return rows
    for k, idx in enumerate(np.linspace(0, total - 1, n + 2)[1:-1].astype(int)):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, frame = cap.read()
        if not ok:
            continue
        if frame.shape[1] > 640:
            frame = cv2.resize(frame, (640, int(frame.shape[0] * 640 / frame.shape[1])), interpolation=cv2.INTER_AREA)
        stem = f"{v['method']}_{v['video']}_{k}"
        d = out_root / v["split"] / v["label"]
        frame_path, crop_path = d / "frames" / f"{stem}.jpg", d / "crops" / f"{stem}.jpg"
        cv2.imwrite(str(frame_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        crop = _crop(frame)
        if crop is not None:
            cv2.imwrite(str(crop_path), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        rows.append(dict(split=v["split"], label=v["label"], method=v["method"], video=v["video"], frame=k,
                         frame_path=str(frame_path.relative_to(out_root)),
                         crop_path=str(crop_path.relative_to(out_root)) if crop is not None else "",
                         has_crop=int(crop is not None)))
    cap.release()
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True, help="FaceForensics++ root (contains splits/, original_sequences/, …)")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--limit", type=int, default=None, help="videos per split (smoke test only)")
    args = p.parse_args()
    root = Path(args.root)
    out_root = root / "frames"
    jobs = []
    for split in ("train", "val", "test"):
        vids = videos_for(root, split)
        if args.limit:
            vids = vids[:: max(1, len(vids) // args.limit)][: args.limit]
        for lab in ("real", "fake"):
            for sub in ("frames", "crops"):
                (out_root / split / lab / sub).mkdir(parents=True, exist_ok=True)
        jobs += [(v, out_root) for v in vids if v["path"].exists()]
    print(f"{len(jobs)} videos")
    t0, rows = time.time(), []
    # maxtasksperchild recycles workers, so one that dies or leaks can't stall the whole pool for hours
    with Pool(args.workers, maxtasksperchild=200) as pool:
        for i, r in enumerate(pool.imap_unordered(process, jobs, chunksize=4), 1):
            rows += r
            if i % 200 == 0:
                print(f"  {i}/{len(jobs)} videos, {(time.time() - t0) / 60:.1f} min", flush=True)
    with open(out_root / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["split"], r["label"], r["method"], r["video"], r["frame"])))
    crops = sum(r["has_crop"] for r in rows)
    print(f"{len(rows)} frames, {crops} with a face crop, {(time.time() - t0) / 60:.1f} min -> {out_root / 'index.csv'}")


if __name__ == "__main__":
    main()
