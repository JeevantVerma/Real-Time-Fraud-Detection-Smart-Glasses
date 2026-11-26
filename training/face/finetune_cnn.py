"""Face ladder rung 4: fine-tune an ImageNet-pretrained EfficientNet-B0 on FaceForensics++ face crops.

Real vs. manipulated (all five FF++ methods), official split, MTCNN crops from
extract_ffpp.py. Augmentation simulates the wearable path — JPEG re-compression,
blur, colour/brightness shifts, small crops — applied to both classes. Model
selection on val video-level EER; the test split is scored once at the end.
Scores are video-level (mean frame logit, higher = more likely real).

GPU recommended (runs on CPU, slowly). Needs torch + torchvision + Pillow:
  python training/face/finetune_cnn.py --frames C:/.../datasets/FaceForensics/frames --out runs/face_effb0
Outputs in --out: best.pth, log.jsonl, args.json, and score files for val + test
(in --score-dir, default eval/scores/face/).
"""

import argparse
import csv
import io
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageFilter
from torch import nn
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import models, transforms

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "eval"))
import metrics  # noqa: E402
import scorefile  # noqa: E402

METHOD = "Face CNN fine-tuned (EfficientNet-B0, FF++)"
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


class WearablePath:
    """Random degradations a frame may suffer between a screen and the glasses' camera."""

    def __call__(self, img):
        if random.random() < 0.5:
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=random.randint(30, 90))
            img = Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
        if random.random() < 0.3:
            img = img.filter(ImageFilter.GaussianBlur(radius=random.uniform(0.3, 1.5)))
        if random.random() < 0.3:
            small = random.randint(80, 160)
            img = img.resize((small, small), Image.BILINEAR).resize((224, 224), Image.BILINEAR)
        return img


TRAIN_TF = transforms.Compose([
    WearablePath(),
    transforms.RandomResizedCrop(224, scale=(0.8, 1.0), ratio=(0.9, 1.1)),
    transforms.RandomHorizontalFlip(),
    transforms.ColorJitter(0.3, 0.3, 0.2, 0.03),
    transforms.ToTensor(),
    transforms.Normalize(MEAN, STD),
])
EVAL_TF = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


class Crops(Dataset):
    def __init__(self, rows, root, tf):
        self.rows, self.root, self.tf = rows, root, tf

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        img = Image.open(self.root / r["crop_path"]).convert("RGB")
        return self.tf(img), float(r["label"] == "real")


def build_model():
    m = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.IMAGENET1K_V1)
    m.classifier[1] = nn.Linear(m.classifier[1].in_features, 1)
    return m


@torch.no_grad()
def frame_logits(model, rows, root, device, batch):
    model.eval()
    dl = DataLoader(Crops(rows, root, EVAL_TF), batch_size=batch, shuffle=False, num_workers=2)
    out = []
    for x, _ in dl:
        with torch.autocast(device_type=device, enabled=device == "cuda"):
            out.append(model(x.to(device)).float().squeeze(1).cpu())
    return torch.cat(out).numpy()


def video_scores(rows, logits):
    by = defaultdict(list)
    for r, s in zip(rows, logits):
        by[(r["label"], r["method"], r["video"])].append(float(s))
    return {k: float(np.mean(v)) for k, v in by.items()}


def video_eer(vs):
    bona = np.array([s for (lab, _, _), s in vs.items() if lab == "real"])
    att = np.array([s for (lab, _, _), s in vs.items() if lab != "real"])
    return metrics.eer(bona, att)[0]


def write_scores(path, vs, split, meta):
    rows = [dict(id=f"{m}/{v}", label="bonafide" if lab == "real" else "attack", score=f"{s:.6f}",
                 subset=f"ffpp_c23_{split}", attack_type="" if lab == "real" else m, device="",
                 speaker_id=v.split("_")[0]) for (lab, m, v), s in sorted(vs.items())]
    scorefile.write(path, rows, meta)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--frames", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--score-dir", default=str(REPO_ROOT / "eval" / "scores" / "face"))
    p.add_argument("--epochs", type=int, default=6)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--seed", type=int, default=1234)
    args = p.parse_args()
    random.seed(args.seed), np.random.seed(args.seed), torch.manual_seed(args.seed)
    root, out = Path(args.frames), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "args.json").write_text(json.dumps(vars(args), indent=2))
    device = "cuda" if torch.cuda.is_available() else "cpu"

    with open(root / "index.csv", newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["has_crop"] == "1"]
    split = {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test")}
    tr = split["train"]
    n_real = sum(r["label"] == "real" for r in tr)
    weights = [0.5 / n_real if r["label"] == "real" else 0.5 / (len(tr) - n_real) for r in tr]
    sampler = WeightedRandomSampler(weights, num_samples=len(tr), replacement=True)
    dl = DataLoader(Crops(tr, root, TRAIN_TF), batch_size=args.batch, sampler=sampler,
                    num_workers=args.workers, drop_last=True, persistent_workers=args.workers > 0)
    print(f"device={device} train={len(tr)} (real {n_real}) val={len(split['val'])} test={len(split['test'])}")

    model = build_model().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs * len(dl))
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    loss_fn = nn.BCEWithLogitsLoss()
    best = float("inf")
    for epoch in range(1, args.epochs + 1):
        model.train()
        t0, total = time.time(), 0.0
        for x, y in dl:
            x, y = x.to(device, non_blocking=True), y.to(device)
            with torch.autocast(device_type=device, enabled=device == "cuda"):
                loss = loss_fn(model(x).squeeze(1), y)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            total += loss.item()
        val_eer = video_eer(video_scores(split["val"], frame_logits(model, split["val"], root, device, 64)))
        improved = val_eer < best
        if improved:
            best = val_eer
            torch.save(model.state_dict(), out / "best.pth")
        rec = dict(epoch=epoch, loss=total / len(dl), val_video_eer=val_eer, improved=improved,
                   minutes=(time.time() - t0) / 60)
        with open(out / "log.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"epoch {epoch}: loss {rec['loss']:.4f}  val video EER {val_eer:.2%}{'  * best' if improved else ''}"
              f"  ({rec['minutes']:.1f} min)", flush=True)

    model.load_state_dict(torch.load(out / "best.pth", map_location=device, weights_only=True))
    meta = dict(module="face", method=METHOD, model="torchvision efficientnet_b0 (ImageNet) fine-tuned, 1 logit",
                trained_on="ffpp_c23_train", weights_file=str(out / "best.pth"),
                input_policy="MTCNN crop 224x224, mean frame logit per video")
    for s in ("val", "test"):
        vs = video_scores(split[s], frame_logits(model, split[s], root, device, 64))
        write_scores(Path(args.score_dir) / f"face_cnn-effb0__ffpp_c23_{s}.csv", vs, s, dict(meta, dataset=f"ffpp_c23_{s}"))
        print(f"{s}: video EER {video_eer(vs):.2%}")


if __name__ == "__main__":
    main()
