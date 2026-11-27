"""Export a fine-tuned EfficientNet-B0 (face or document) to TorchScript for the CPU backend.

The backend then needs only `torch` (no torchvision), and loads the file with
torch.jit.load. Writes <out> plus a .json sidecar with the input size and the
logit threshold frozen on validation, which the backend aligns to fusion's 0.65 line.
Runs in the training venv (torch + torchvision):
  python training/export_torchscript.py --weights runs/face_effb0/best.pth --size 224 224 \
      --threshold-from eval/scores/face/face_cnn-effb0__ffpp_c23_val.csv --out backend/models/face_effb0.ts.pt
"""

import argparse
import json
import sys
from pathlib import Path

import torch
from torch import nn
from torchvision import models

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "eval"))
import metrics  # noqa: E402
import scorefile  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--weights", required=True)
    p.add_argument("--size", type=int, nargs=2, required=True, metavar=("H", "W"))
    p.add_argument("--threshold-from", required=True, help="validation score file (threshold frozen at its EER)")
    p.add_argument("--out", required=True)
    args = p.parse_args()

    m = models.efficientnet_b0()
    m.classifier[1] = nn.Linear(m.classifier[1].in_features, 1)
    m.load_state_dict(torch.load(args.weights, map_location="cpu", weights_only=True))
    m.eval()
    example = torch.zeros(1, 3, *args.size)
    with torch.no_grad():
        traced = torch.jit.trace(m, example)
        assert torch.allclose(traced(example), m(example), atol=1e-5)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    traced.save(str(out))

    d = scorefile.read(args.threshold_from)
    thr = metrics.eer(d["scores"][d["is_bona"]], d["scores"][~d["is_bona"]])[1]
    meta = dict(input_size=args.size, mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225],
                threshold=thr, method=d["meta"].get("method"), weights=str(args.weights),
                threshold_from=str(args.threshold_from))
    out.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB), threshold {thr:.4f}")


if __name__ == "__main__":
    main()
