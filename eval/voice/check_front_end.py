"""Does the glasses' mic front end (firmware conditionAudio) hurt genuine-vs-AI discrimination?

    backend\\.venv\\Scripts\\python.exe eval/voice/check_front_end.py --limit 3000

The firmware applies a one-pole DC/rumble high-pass (a = 0.97, ~76 Hz at 16 kHz), then a
fixed gain with int16 saturation. This script applies the identical filter to benchmark
clips (ASVspoof 2019 LA eval, In-the-Wild) and compares the deployed voice model's EER
with and without it on the same clips, plus how many decisions flip. Gain is checked
separately: the model's features are level-invariant, so only clipping could matter.
Test sets are only scored here, never trained or tuned on.
"""

import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # eval/
import metrics  # noqa: E402
from voice import datasets  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
from utils import voice_model  # noqa: E402
from utils.anti_spoofing import voice_features  # noqa: E402

ROOTS = {"asvspoof2019": REPO.parent / "datasets" / "ASVspoof2019" / "LA",
         "in_the_wild": REPO.parent / "datasets" / "InTheWild" / "release_in_the_wild"}


def front_end(x, gain=1.0, a=0.97):
    """Exactly the firmware's conditionAudio (on float samples): one-pole high-pass, gain, saturation."""
    y = np.empty_like(x)
    px, py = x[0], 0.0
    for i in range(len(x)):
        py = a * (py + x[i] - px)
        px = x[i]
        y[i] = py
    return np.clip(y * gain, -1.0, 1.0)


def score_pair(path):
    x, sr = sf.read(path, dtype="float64")
    if x.ndim > 1:
        x = x.mean(axis=1)
    raw = voice_model.model_score(*voice_features(x, sr))
    fe = voice_model.model_score(*voice_features(front_end(x), sr))
    return raw, fe


def response_db(f, a=0.97, fs=16000):
    w = 2 * np.pi * f / fs
    z = np.exp(1j * w)
    return 20 * np.log10(abs(a * (1 - 1 / z) / (1 - a / z)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=3000)
    args = p.parse_args()

    print("Filter response (dB):", {f: round(response_db(f), 2) for f in (50, 85, 100, 150, 200, 300, 1000, 3400, 7000)})

    # gain invariance on a real clip
    x, sr = sf.read(str(next(iter(sorted((REPO / "backend" / "debug_recordings" / "hwtest6").glob("*.wav"))))), dtype="float64")
    f1 = voice_features(front_end(x, 1.0), sr)
    f10 = voice_features(np.round(front_end(x, 10.0) * 32767) / 32767, sr)  # gain + int16 rounding, as on the board
    print("Gain x10 + int16 rounding, relative change in each feature:",
          [f"{abs(b - a) / abs(a):.1e}" for a, b in zip(f1, f10)])

    for name, split in (("asvspoof2019", "eval"), ("in_the_wild", None)):
        items = datasets.load(name, ROOTS[name], split)
        items = items[:: max(1, len(items) // args.limit)][: args.limit]
        with Pool(8) as pool:
            res = pool.map(score_pair, [it["path"] for it in items], chunksize=32)
        raw = np.array([r[0] for r in res])
        fe = np.array([r[1] for r in res])
        b = np.array([it["label"] == "bonafide" for it in items])
        e_raw, t_raw = metrics.eer(raw[b], raw[~b])
        e_fe, t_fe = metrics.eer(fe[b], fe[~b])
        thr = voice_model.MODEL["threshold"]
        flips = np.mean((raw > thr) != (fe > thr))
        corr = np.corrcoef(raw, fe)[0, 1]
        print(f"{name}: {len(items)} clips ({b.sum()} genuine / {(~b).sum()} AI) | EER raw {100 * e_raw:.2f}% -> "
              f"with front end {100 * e_fe:.2f}% | AUC {metrics.auc(raw[b], raw[~b]):.3f} -> {metrics.auc(fe[b], fe[~b]):.3f} "
              f"| decisions flipped at the deployed threshold: {100 * flips:.1f}% | score correlation {corr:.3f}")


if __name__ == "__main__":
    main()
