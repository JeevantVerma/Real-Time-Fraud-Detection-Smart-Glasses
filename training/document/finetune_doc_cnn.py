"""Document ladder rung 3: fine-tune an ImageNet-pretrained EfficientNet-B0 on SIDTD templates.

Genuine vs. forged (inpaint-and-rewrite, crop-and-replace), split from sidtd.py — the
same approach as the SIDTD authors' EfficientNet baseline. Input 320x512 (ID-card
shape). Augmentation simulates a wearable photographing a card — slight perspective
and rotation, blur, JPEG re-compression, down-scaling, brightness/contrast — applied
to both classes. Model selection on val EER; test and unseen-type splits scored once.

GPU recommended. Needs torch + torchvision + Pillow:
  python training/document/finetune_doc_cnn.py --root C:/.../datasets/SIDTD --out runs/doc_effb0
"""

import argparse
import io
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageFilter
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "eval"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics  # noqa: E402
import scorefile  # noqa: E402
import sidtd  # noqa: E402

METHOD = "Document CNN fine-tuned (EfficientNet-B0, SIDTD)"
SIZE = (320, 512)
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


class CameraPath:
    """Random degradations of a card photographed by the glasses' camera."""

    def __call__(self, img):
        if random.random() < 0.3:
            img = img.filter(ImageFilter.GaussianBlur(radius=random.uniform(0.3, 1.2)))
        if random.random() < 0.3:
            w, h = img.size
            f = random.uniform(0.35, 0.7)
            img = img.resize((int(w * f), int(h * f)), Image.BILINEAR).resize((w, h), Image.BILINEAR)
        if random.random() < 0.5:
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=random.randint(40, 92))
            img = Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
        return img


TRAIN_TF = transforms.Compose([
    transforms.Resize(SIZE),
    CameraPath(),
    transforms.RandomPerspective(distortion_scale=0.15, p=0.4),
    transforms.RandomRotation(4),
    transforms.ColorJitter(0.3, 0.3, 0.15, 0.02),
    transforms.ToTensor(),
    transforms.Normalize(MEAN, STD),
])
EVAL_TF = transforms.Compose([transforms.Resize(SIZE), transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


class Docs(Dataset):
    def __init__(self, rows, tf):
        self.rows, self.tf = rows, tf

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        return self.tf(Image.open(r["path"]).convert("RGB")), float(r["label"] == "bonafide")


@torch.no_grad()
def logits(model, rows, device):
    model.eval()
    out = []
    for x, _ in DataLoader(Docs(rows, EVAL_TF), batch_size=16, shuffle=False, num_workers=2):
        with torch.autocast(device_type=device, enabled=device == "cuda"):
            out.append(model(x.to(device)).float().squeeze(1).cpu())
    return torch.cat(out).numpy()


def eer_of(rows, s):
    is_b = np.array([r["label"] == "bonafide" for r in rows])
    return metrics.eer(s[is_b], s[~is_b])[0]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--score-dir", default=str(REPO_ROOT / "eval" / "scores" / "document"))
    p.add_argument("--epochs", type=int, default=15)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--seed", type=int, default=1234)
    args = p.parse_args()
    random.seed(args.seed), np.random.seed(args.seed), torch.manual_seed(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "args.json").write_text(json.dumps(vars(args), indent=2))
    device = "cuda" if torch.cuda.is_available() else "cpu"

    rows = sidtd.build(args.root)
    split = {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test", "unseen")}
    print(f"device={device} " + " ".join(f"{k}={len(v)}" for k, v in split.items()), flush=True)
    dl = DataLoader(Docs(split["train"], TRAIN_TF), batch_size=args.batch, shuffle=True, drop_last=True,
                    num_workers=args.workers, persistent_workers=args.workers > 0)

    model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.IMAGENET1K_V1)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, 1)
    model = model.to(device)
    n_b = sum(r["label"] == "bonafide" for r in split["train"])
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(split["train"]) - n_b) / n_b, device=device))
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs * len(dl))
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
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
        val_eer = eer_of(split["val"], logits(model, split["val"], device))
        improved = val_eer < best
        if improved:
            best = val_eer
            torch.save(model.state_dict(), out / "best.pth")
        rec = dict(epoch=epoch, loss=total / len(dl), val_eer=val_eer, improved=improved, minutes=(time.time() - t0) / 60)
        with open(out / "log.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"epoch {epoch}: loss {rec['loss']:.4f}  val EER {val_eer:.2%}{'  * best' if improved else ''}"
              f"  ({rec['minutes']:.1f} min)", flush=True)

    model.load_state_dict(torch.load(out / "best.pth", map_location=device, weights_only=True))
    for s in ("val", "test", "unseen"):
        sc = logits(model, split[s], device)
        rows_out = [dict(id=Path(r["path"]).name, label=r["label"], score=f"{float(v):.6f}", subset=f"sidtd_{s}",
                         attack_type=r["ctype"], device="", speaker_id=r["src"]) for r, v in zip(split[s], sc)]
        scorefile.write(Path(args.score_dir) / f"doc_cnn-effb0__sidtd_{s}.csv", rows_out,
                        dict(module="document", method=METHOD, dataset=f"sidtd_{s}", trained_on="sidtd_train",
                             model="torchvision efficientnet_b0 (ImageNet) fine-tuned, 1 logit, 320x512",
                             weights_file=str(out / "best.pth")))
        print(f"{s}: EER {eer_of(split[s], sc):.2%}")


if __name__ == "__main__":
    main()
