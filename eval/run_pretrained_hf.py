"""Test pretrained deepfake detectors on our data (run on the GPU server).

    python run_pretrained.py --models C:\\Users\\navdeep\\fds\\models

For each model: score its dev set (ASVspoof dev for voice, FaceForensics++ val crops for face),
freeze the pass mark at the dev EER point, then test on your videos and the glasses recordings.
Which output class means "real" is read from the model's labels; if the labels don't say,
it is decided on the dev set only (never on the tests).
Writes results/RESULTS.md and results/scores/*.csv (bring the whole results folder back).
"""
import argparse, csv, sys, time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import metrics  # noqa: E402  (same EER/APCER code as the project's eval/metrics.py)

VOICE = ["voice_xlsr_gustking", "voice_melodymachine", "voice_obito_asvspoof"]
FACE = ["face_vit_dima806", "face_vit_prithiv_v2"]
DEV = "cuda" if torch.cuda.is_available() else "cpu"
REAL_WORDS, FAKE_WORDS = ("real", "bona", "genuine", "human", "live"), ("fake", "spoof", "synth", "deepfake", "ai")


def load_set(folder):
    rows = list(csv.DictReader(open(folder / "labels.csv", encoding="utf-8")))
    return [(folder / r["path"], r["label"] == "bonafide", r["subset"], r["path"]) for r in rows]


def real_index(id2label):
    labs = {int(k): str(v).lower() for k, v in id2label.items()}
    for i, l in labs.items():
        if any(w in l for w in REAL_WORDS):
            return i, f"'{labs[i]}' (from model labels)"
    for i, l in labs.items():
        if any(w in l for w in FAKE_WORDS) and len(labs) == 2:
            j = 1 - i
            return j, f"'{labs[j]}' (other class of '{l}')"
    return None, "unknown"


def score_voice(model_dir, items):
    import soundfile as sf, librosa
    from transformers import AutoFeatureExtractor, AutoModelForAudioClassification, Wav2Vec2FeatureExtractor
    try:
        fe = AutoFeatureExtractor.from_pretrained(model_dir)
    except Exception:
        fe = Wav2Vec2FeatureExtractor(feature_size=1, sampling_rate=16000, padding_value=0.0, do_normalize=True)
    model = AutoModelForAudioClassification.from_pretrained(model_dir).to(DEV).eval()
    sr_want = getattr(fe, "sampling_rate", 16000)
    out = {}
    for split, data in items.items():
        logits = []
        for path, *_ in data:
            x, sr = sf.read(str(path), dtype="float32", always_2d=True)
            x = x.mean(1)
            if sr != sr_want:
                x = librosa.resample(x, orig_sr=sr, target_sr=sr_want)
            x = x[: sr_want * 8]
            inp = fe(x, sampling_rate=sr_want, return_tensors="pt")
            with torch.no_grad():
                lg = model(**{k: v.to(DEV) for k, v in inp.items()}).logits[0].float().cpu().numpy()
            logits.append(lg)
        out[split] = np.array(logits)
    return model.config.id2label, out


def score_face(model_dir, items):
    from PIL import Image
    from transformers import AutoImageProcessor, AutoModelForImageClassification
    proc = AutoImageProcessor.from_pretrained(model_dir)
    model = AutoModelForImageClassification.from_pretrained(model_dir).to(DEV).eval()
    out = {}
    for split, data in items.items():
        logits = []
        for i in range(0, len(data), 64):
            imgs = [Image.open(p).convert("RGB") for p, *_ in data[i:i + 64]]
            inp = proc(images=imgs, return_tensors="pt")
            with torch.no_grad():
                logits.append(model(**{k: v.to(DEV) for k, v in inp.items()}).logits.float().cpu().numpy())
        out[split] = np.concatenate(logits)
    return model.config.id2label, out


def to_score(logits, ri):
    """P(real) via softmax."""
    z = logits - logits.max(1, keepdims=True)
    p = np.exp(z) / np.exp(z).sum(1, keepdims=True)
    return p[:, ri]


def pct(x):
    return f"{100 * x:.2f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    a = ap.parse_args()
    mdir = Path(a.models)
    data = HERE / "data"
    res = HERE / "results"; (res / "scores").mkdir(parents=True, exist_ok=True)
    print("device:", DEV, torch.cuda.get_device_name(0) if DEV == "cuda" else "")
    sets = {"voice": {"dev": load_set(data / "voice_dev"), "your videos": load_set(data / "voice_media"),
                      "glasses": load_set(data / "voice_glasses")},
            "face": {"dev": load_set(data / "face_dev"), "your videos": load_set(data / "face_media"),
                     "glasses call": [r for r in load_set(data / "face_glasses") if r[2] == "call"],
                     "glasses screen (C vs B)": [r for r in load_set(data / "face_glasses")
                                                 if r[2] == "screen" or (r[2] == "call" and not r[1])]}}
    md = ["# Pretrained detectors on our data", "",
          "Pass mark frozen at each model's EER point on its dev set (voice: 3000 ASVspoof 2019 LA dev clips; "
          "face: 560 real + 560 fake FaceForensics++ val crops). EER is threshold-free; APCER = AI accepted as real, "
          "BPCER = real rejected, both at the frozen pass mark.", "",
          "| Module | Model | Real class | Test | Real / AI | EER | AUC | AI let through (APCER) | Real rejected (BPCER) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for module, names in (("voice", VOICE), ("face", FACE)):
        for name in names:
            path = mdir / name
            if not path.exists():
                print("missing", path); continue
            t0 = time.time()
            try:
                id2label, logits = (score_voice if module == "voice" else score_face)(str(path), sets[module])
            except Exception as e:
                print(f"{name} FAILED: {type(e).__name__}: {e}")
                md.append(f"| {module} | {name} | — | failed: {type(e).__name__} | | | | | |")
                continue
            ri, how = real_index(id2label)
            dev_bona = np.array([b for _, b, *_ in sets[module]["dev"]])
            if ri is None:  # decide on dev only
                ri = max(range(logits["dev"].shape[1]),
                         key=lambda i: metrics.auc(to_score(logits["dev"], i)[dev_bona], to_score(logits["dev"], i)[~dev_bona]))
                how = f"class {ri} (labels unclear: chosen on dev)"
            sd = to_score(logits["dev"], ri)
            _, thr = metrics.eer(sd[dev_bona], sd[~dev_bona])
            for split, items in sets[module].items():
                bona = np.array([b for _, b, *_ in items])
                s = to_score(logits[split], ri)
                e, _ = metrics.eer(s[bona], s[~bona])
                ap_, bp_ = metrics.rates_at(s[bona], s[~bona], thr)
                md.append(f"| {module} | {name} | {how} | {split} | {bona.sum()} / {(~bona).sum()} | {pct(e)} | "
                          f"{metrics.auc(s[bona], s[~bona]):.3f} | {pct(ap_)} | {pct(bp_)} |")
                with open(res / "scores" / f"{name}__{split.replace(' ', '_').replace('(', '').replace(')', '')}.csv",
                          "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f); w.writerow(["id", "label", "score", "subset"])
                    for (p, b, sub, rel), v in zip(items, s):
                        w.writerow([rel, "bonafide" if b else "attack", f"{v:.6f}", sub])
            print(f"{name}: done in {time.time() - t0:.0f}s (real class {how}, frozen pass mark {thr:.4f})")
    (res / "RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print("\nwrote", res / "RESULTS.md")


if __name__ == "__main__":
    main()
