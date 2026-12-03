"""Domain adaptation to modern AI avatars: retrain on NEW videos, test on untouched ones.

Three stages (two venvs):
  1. prepare  (backend venv)  cut the new training videos, split them by video into train/dev,
                              compute voice features, face features and MTCNN face crops;
                              do the same (no split) for the test sets: original media
                              (eval/score_media.py output) and the glasses recordings (T3).
       backend\\.venv\\Scripts\\python.exe training/adapt/adapt_media.py prepare --train-real <dir> --train-fake <dir>
  2. face-cnn (GPU venv)      fine-tune the deployed FF++ EfficientNet-B0 on the train crops,
                              pick the epoch on dev, score dev and both test sets per frame.
       ..\\aasist\\.venv\\Scripts\\python.exe training/adapt/adapt_media.py face-cnn
  3. fit      (backend venv)  fit voice and face learned weights on train, freeze every
                              threshold on dev, report old vs adapted on the test sets, fuse.
       backend\\.venv\\Scripts\\python.exe training/adapt/adapt_media.py fit

Rules: the test videos (the original 4) and the glasses recordings are never used for
training, model selection or thresholds. Training videos are split by video, so no
video contributes to both train and dev. Results: eval/results/adapt_*.md.
"""

import argparse
import csv
import json
import os
import random
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "eval"))
WORK = REPO.parent / "datasets" / "adapt_2026-12-03"
MEDIA = REPO.parent / "datasets" / "media_eval_2026-12-03"
T3 = REPO / "backend" / "debug_recordings" / "_T3_glasses_3dec"
SCORES = REPO / "eval" / "scores" / "adapt"
RESULTS = REPO / "eval" / "results"
FF_WEIGHTS = REPO.parent / "runs" / "face_effb0" / "best.pth"
CNN_OUT = REPO.parent / "runs" / "face_effb0_adapt"
if os.environ.get("ADAPT_SMOKE"):  # pipeline smoke test: everything goes to a scratch folder
    _s = Path(os.environ["ADAPT_SMOKE"])
    WORK, SCORES, RESULTS, CNN_OUT = _s / "work", _s / "scores", _s / "results", _s / "cnn"
    RESULTS.mkdir(parents=True, exist_ok=True)
SR, SEG, FRAME_EVERY, MAX_FRAMES, TRAIN_ONLY_FRAMES = 16000, 5, 1.0, 150, 40
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
M_VOICE, M_FACE_LR, M_CNN = ("Voice learned weights, adapted", "Face learned weights, adapted",
                             "Face CNN, adapted (FF++ model fine-tuned on new avatar/real videos)")


# ============================================================ stage 1: prepare (backend venv)
def prepare(args):
    import cv2
    import imageio_ffmpeg
    import soundfile as sf
    sys.path.insert(0, str(REPO / "backend"))
    from utils import face_model, voice_model
    from utils.anti_spoofing import face_features, voice_features
    from mtcnn import MTCNN
    import scorefile
    ffmpeg, detector = imageio_ffmpeg.get_ffmpeg_exe(), MTCNN()
    (WORK / "crops").mkdir(parents=True, exist_ok=True)
    (WORK / "videos.csv").unlink(missing_ok=True)
    voice_rows, face_rows, crop_rows = [], [], []

    def add_voice(x, sr, sid, label, split, video, tset):
        rms = float(np.sqrt(np.mean(x ** 2)))
        f = voice_features(x, sr)
        if voice_model.speech_present(f[1], rms):
            voice_rows.append(dict(id=sid, label=label, split=split, video=video, set=tset,
                                   hf=f[0], cstd=f[1], ev=f[2]))

    def add_frame(img, sid, label, split, video, tset, feats=True):
        if feats:
            ff = face_features(img)
            if ff is not None:
                face_rows.append(dict(id=sid, label=label, split=split, video=video, set=tset,
                                      f0=ff[0], f1=ff[1], f2=ff[2]))
        crop = face_model.face_crop(img, detector)
        if crop is not None:
            rel = f"crops/{tset}/{sid}.jpg"
            (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(WORK / rel), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
            crop_rows.append(dict(id=sid, crop_path=rel, label="real" if label == "bonafide" else "fake",
                                  split=split, video=video, set=tset))

    # ---- training videos, split by video (about 1 in 4 of each class to dev)
    rng = random.Random(2026)
    for folder, label in ((args.train_real, "bonafide"), (args.train_fake, "attack")):
        # videos in a train_only/ subfolder (e.g. watermarked, slide-style avatar videos) are used
        # for training only, never for dev: a watermark is an easy cue, so dev - which picks the
        # epoch and freezes every threshold - must not contain them; their face frames are also
        # capped (TRAIN_ONLY_FRAMES) so they cannot dominate the face training set
        vids = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in VIDEO_EXT)
        rng.shuffle(vids)
        n_dev = max(1, round(len(vids) / 4)) if len(vids) >= 2 else 0
        if args.dev:  # dev videos named by hand (chosen by recording type, before any test result)
            chosen = [v for v in vids if v.name in args.dev]
            vids = chosen + [v for v in vids if v.name not in args.dev]
            n_dev = len(chosen)
        to = Path(folder) / "train_only"
        vids += sorted(p for p in to.iterdir() if p.suffix.lower() in VIDEO_EXT) if to.is_dir() else []
        for k, v in enumerate(vids):
            split = "dev" if k < n_dev else "train"
            tag = f"{'r' if label == 'bonafide' else 'f'}{k:02d}"
            wav = WORK / "audio" / f"{tag}.wav"
            wav.parent.mkdir(parents=True, exist_ok=True)
            r = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(v), "-vn", "-ac", "1", "-ar", str(SR),
                                "-sample_fmt", "s16", str(wav)], capture_output=True)
            if r.returncode == 0 and wav.exists():
                a, _ = sf.read(wav, dtype="float64")
                for s in range(len(a) // (SR * SEG)):
                    add_voice(a[s * SR * SEG:(s + 1) * SR * SEG], SR, f"{tag}_a{s:03d}", label, split, tag, "train_videos")
            cap = cv2.VideoCapture(str(v))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
            times = np.arange(0, n / fps, FRAME_EVERY)
            cap_n = TRAIN_ONLY_FRAMES if v.parent.name == "train_only" else MAX_FRAMES
            if len(times) > cap_n:
                times = np.linspace(0, n / fps - 0.5, cap_n)
            for j, t in enumerate(times):
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
                ok, img = cap.read()
                if ok:
                    add_frame(img, f"{tag}_v{j:03d}", label, split, tag, "train_videos", feats=j % 5 == 0)
            cap.release()
            print(f"{split:5s} {label:8s} {tag} {v.name}{' (train only)' if v.parent.name == 'train_only' else ''}", flush=True)
            with open(WORK / "videos.csv", "a", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerow([tag, label, split, v.name, v.parent.name == "train_only"])

    # ---- test set 1: original media (same segments as eval/score_media.py)
    for label in ("bonafide", "attack"):
        for wav in sorted((MEDIA / "voice" / label).glob("*.wav")):
            a, sr = sf.read(wav, dtype="float64")
            add_voice(a, sr, wav.stem, label, "test", wav.stem.split("_")[0], "media")
        for jpg in sorted((MEDIA / "frames" / label).glob("*.jpg")):
            add_frame(cv2.imread(str(jpg)), jpg.stem, label, "test", jpg.stem.split("_")[0], "media")
    # ---- extra test: screen-recorded real calls (same capture as the avatar videos), never trained on.
    # Cut exactly like eval/score_media.py (5-s segments, one mid-segment frame). The old (deployed)
    # models are scored here too, so old and adapted rows cover the same segments.
    if args.extra_test_real:
        old = {k: [] for k in ("voice_heuristic-lr", "face_heuristic-lr", "face_cnn-effb0")}
        deployed = {}
        lr_meta = scorefile.read(REPO / "eval/scores/face/face_heuristic-lr__ffpp_c23_val.csv")["meta"]
        for i, v in enumerate(sorted(p for p in Path(args.extra_test_real).iterdir() if p.suffix.lower() in VIDEO_EXT)):
            tag = f"call{i + 1}"
            wav = WORK / "audio" / f"{tag}.wav"
            wav.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(v), "-vn", "-ac", "1", "-ar", str(SR),
                            "-sample_fmt", "s16", str(wav)], check=True)
            a, _ = sf.read(wav, dtype="float64")
            cap = cv2.VideoCapture(str(v))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            for k in range(len(a) // (SR * SEG)):
                sid, x = f"{tag}_{k:03d}", a[k * SR * SEG:(k + 1) * SR * SEG]
                base = dict(id=sid, label="bonafide", subset="media_call", attack_type="", device="screen_recorded_call", speaker_id="")
                feats, rms = voice_features(x, SR), float(np.sqrt(np.mean(x ** 2)))
                d = deployed.setdefault(sid, {})
                d["voice"] = voice_model.assess(*feats, rms=rms)["voice_liveness_score"]
                add_voice(x, SR, sid, "bonafide", "test", tag, "media_call")
                if voice_model.speech_present(feats[1], rms):
                    old["voice_heuristic-lr"].append(dict(base, score=f"{voice_model.model_score(*feats):.6f}"))
                cap.set(cv2.CAP_PROP_POS_FRAMES, int((k + 0.5) * SEG * fps))
                ok, img = cap.read()
                if not ok:
                    continue
                add_frame(img, sid, "bonafide", "test", tag, "media_call")
                ff = face_features(img)
                if ff is not None:
                    z = (np.log(np.maximum(np.array(ff[:3], dtype=float), 1e-12)) - lr_meta["mu"]) / np.array(lr_meta["sd"])
                    old["face_heuristic-lr"].append(dict(base, score=f"{float(np.r_[1.0, z] @ np.array(lr_meta['weights'])):.6f}"))
                r = face_model.assess(img)
                d["face"] = r["face_liveness_score"]
                if r["face_found"]:
                    old["face_cnn-effb0"].append(dict(base, score=f"{r['logit']:.6f}"))
            cap.release()
            print(f"test  bonafide {tag} {v.name} (extra test: screen-recorded real call)", flush=True)
        for k, rows in old.items():
            method = scorefile.read(REPO / f"eval/scores/media/{k}__media.csv")["meta"]["method"]
            scorefile.write(SCORES / f"{k}_old__media_call.csv", rows, dict(module=k.split("_")[0], method=method, dataset="media_call"))
        (WORK / "media_call_deployed.json").write_text(json.dumps(deployed), encoding="utf-8")

    # ---- test set 2: glasses recordings, video-call scenario (T3)
    for folder, label in (("bonafide_call", "bonafide"), ("attack_tts", "attack")):
        for wav in sorted((T3 / folder).glob("*.wav")):
            a, sr = sf.read(wav, dtype="float64")
            add_voice(a, sr, f"{folder}/{wav.stem}", label, "test", "glasses", "glasses")
    for folder, label in (("face_call_real", "bonafide"), ("face_call_fake", "attack")):
        for jpg in sorted((T3 / "images" / folder).glob("*.jpg")):
            add_frame(cv2.imread(str(jpg)), f"{folder}_{jpg.stem}", label, "test", "glasses", "glasses")

    for name, rows in (("voice", voice_rows), ("face_feats", face_rows), ("crops", crop_rows)):
        if not rows:
            print(name, "-> nothing extracted")
            continue
        with open(WORK / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(name, Counter((r["set"], r["split"], r["label"]) for r in rows))


# ============================================================ stage 2: face CNN (GPU venv)
def face_cnn(args):
    import torch
    from torch import nn
    from torch.utils.data import DataLoader, WeightedRandomSampler
    sys.path.insert(0, str(REPO / "training" / "face"))
    import finetune_cnn as fc
    import metrics
    import scorefile
    random.seed(1), np.random.seed(1), torch.manual_seed(1)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    with open(WORK / "crops.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["method"] = r["set"]
    tr = [r for r in rows if r["set"] == "train_videos" and r["split"] == "train"]
    dev = [r for r in rows if r["set"] == "train_videos" and r["split"] == "dev"]
    n_real = sum(r["label"] == "real" for r in tr)
    weights = [0.5 / n_real if r["label"] == "real" else 0.5 / (len(tr) - n_real) for r in tr]
    dl = DataLoader(fc.Crops(tr, WORK, fc.TRAIN_TF), batch_size=args.batch, drop_last=True, num_workers=0,
                    sampler=WeightedRandomSampler(weights, num_samples=len(tr), replacement=True))
    print(f"device={device} train={len(tr)} (real {n_real}) dev={len(dev)}", flush=True)

    def logits(model, rs):
        model.eval()
        out = []
        with torch.no_grad():
            for x, _ in DataLoader(fc.Crops(rs, WORK, fc.EVAL_TF), batch_size=64, num_workers=0):
                out.append(model(x.to(device)).float().squeeze(1).cpu())
        return torch.cat(out).numpy()

    def frame_eer(rs, lg):
        y = np.array([r["label"] == "real" for r in rs])
        return metrics.eer(lg[y], lg[~y])[0]

    model = fc.build_model()
    model.load_state_dict(torch.load(FF_WEIGHTS, map_location="cpu", weights_only=True))
    model.to(device)
    print(f"epoch 0 (FF++ model as is): dev frame EER {frame_eer(dev, logits(model, dev)):.2%}", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    loss_fn, best = nn.BCEWithLogitsLoss(), float("inf")
    CNN_OUT.mkdir(parents=True, exist_ok=True)
    for epoch in range(1, args.epochs + 1):
        model.train()
        total = 0.0
        for x, y in dl:
            x, y = x.to(device), y.to(device)
            loss = loss_fn(model(x).squeeze(1), y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            total += loss.item()
        e = frame_eer(dev, logits(model, dev))
        if e < best:
            best = e
            torch.save(model.state_dict(), CNN_OUT / "best.pth")
        print(f"epoch {epoch}: loss {total / len(dl):.4f}  dev frame EER {e:.2%}{'  * best' if e <= best else ''}", flush=True)
    model.load_state_dict(torch.load(CNN_OUT / "best.pth", map_location=device, weights_only=True))
    meta = dict(module="face", method=M_CNN, trained_on="adapt train videos (+ FF++ init)",
                input_policy="MTCNN crop 224x224, single frame (as deployed)")
    for tset, split, ds in (("train_videos", "dev", "adapt_dev"), ("media", "test", "media"), ("glasses", "test", "t3_video_call"),
                            ("media_call", "test", "media_call")):
        rs = [r for r in rows if r["set"] == tset and r["split"] == split]
        if not rs or len({r["label"] for r in rs}) < 1:
            continue
        lg = logits(model, rs)
        scorefile.write(SCORES / f"face_cnn-adapt__{ds}.csv",
                        [dict(id=r["id"], label="bonafide" if r["label"] == "real" else "attack", score=f"{s:.6f}",
                              subset=ds, attack_type="" if r["label"] == "real" else "ai_avatar", device=tset,
                              speaker_id=r["video"] if tset == "train_videos" else "") for r, s in zip(rs, lg)],
                        dict(meta, dataset=ds))
        print(f"{ds}: frame EER {frame_eer(rs, lg):.2%}" if len({r['label'] for r in rs}) == 2 else f"{ds}: {len(rs)} frames scored")
    # TorchScript export for the backend (deploy only if the results justify it)
    model.cpu().eval()
    ts = torch.jit.trace(model, torch.zeros(1, 3, 224, 224))
    ts.save(str(CNN_OUT / "face_effb0_adapt.ts.pt"))
    print("saved", CNN_OUT / "face_effb0_adapt.ts.pt")


# ============================================================ stage 3: fit + report (backend venv)
def fit(args):
    import metrics
    import scorefile
    sys.path.insert(0, str(REPO / "training" / "voice"))
    from heuristic_logreg import fit_logreg
    sys.path.insert(0, str(REPO / "backend"))
    from utils import scoring
    SCORES.mkdir(parents=True, exist_ok=True)
    read = lambda n: list(csv.DictReader(open(WORK / f"{n}.csv", newline="", encoding="utf-8")))
    learned = {}
    for name, cols, method in (("voice", ("hf", "cstd", "ev"), M_VOICE), ("face_feats", ("f0", "f1", "f2"), M_FACE_LR)):
        if not (WORK / f"{name}.csv").exists():
            continue
        rows = read(name)
        X = lambda rs: np.log(np.maximum(np.array([[float(r[c]) for c in cols] for r in rs]), 1e-12))
        tr = [r for r in rows if r["set"] == "train_videos" and r["split"] == "train"]
        if len({r["label"] for r in tr}) < 2:
            print(method, "skipped: training rows lack one class")
            continue
        mu, sd = X(tr).mean(0), X(tr).std(0) + 1e-9
        w = fit_logreg((X(tr) - mu) / sd, np.array([r["label"] == "bonafide" for r in tr], dtype=float))
        score = lambda rs: np.clip((X(rs) - mu) / sd, -5, 5) @ w[1:] + w[0]
        module = "voice" if name == "voice" else "face"
        for tset, split, ds in (("train_videos", "dev", "adapt_dev"), ("media", "test", "media"),
                                ("glasses", "test", "t3_video_call" if module == "face" else "t3_laptop_call"),
                                ("media_call", "test", "media_call")):
            rs = [r for r in rows if r["set"] == tset and r["split"] == split]
            if not rs:
                continue
            s = score(rs)
            scorefile.write(SCORES / f"{module}_lr-adapt__{ds}.csv",
                            [dict(id=r["id"], label=r["label"], score=f"{v:.6f}", subset=ds,
                                  attack_type="" if r["label"] == "bonafide" else "ai_avatar", device=tset,
                                  speaker_id=r["video"] if tset == "train_videos" else "") for r, v in zip(rs, s)],
                            dict(module=module, method=method, dataset=ds, weights=w.round(6).tolist(),
                                 mu=mu.round(6).tolist(), sd=sd.round(6).tolist(), z_cap=5.0))
            learned[(module, ds)] = dict(zip([r["id"] for r in rs], s))
        print(method, "weights", np.round(w, 3))

    # ---- reports: old rungs (frozen on their original dev sets) next to adapted ones (frozen on adapt dev)
    old_voice_dev = [REPO / f"eval/scores/voice/{t}__asvspoof2019_dev.csv" for t in
                     ("heuristic-lr", "aasist-l_ft_both", "aasist-l_scratch_both")]
    old_face_dev = [REPO / f"eval/scores/face/face_{t}__ffpp_c23_val.csv" for t in ("heuristic-lr", "cnn-effb0")]
    new_dev = [SCORES / f"{m}__adapt_dev.csv" for m in ("voice_lr-adapt", "face_lr-adapt", "face_cnn-adapt")]
    tables = [
        ("voice", "media", [REPO / f"eval/scores/media/voice_{t}__media.csv" for t in
                            ("heuristic-lr", "aasist-l_ft_both", "aasist-l_scratch_both")] + [SCORES / "voice_lr-adapt__media.csv"],
         old_voice_dev, "Voice, original media (real people vs AI avatars)"),
        ("face", "media", [REPO / f"eval/scores/media/face_{t}__media.csv" for t in ("heuristic-lr", "cnn-effb0")]
         + [SCORES / "face_lr-adapt__media.csv", SCORES / "face_cnn-adapt__media.csv"],
         old_face_dev, "Face, original media (real people vs AI avatars)"),
        ("voice", "glasses", [REPO / "eval/scores/t3/voice_heuristic-learned-weights__t3_laptop_call.csv",
                              SCORES / "voice_lr-adapt__t3_laptop_call.csv"],
         old_voice_dev, "Voice, glasses (genuine call vs AI voice)"),
        ("face", "glasses", [REPO / "eval/scores/t3/face_face-heuristic-learned-weights__t3_video_call.csv",
                             REPO / "eval/scores/t3/face_face-cnn-fine-tuned-efficientnet-b0-ff__t3_video_call.csv",
                             SCORES / "face_lr-adapt__t3_video_call.csv", SCORES / "face_cnn-adapt__t3_video_call.csv"],
         old_face_dev, "Face, glasses (genuine video call vs avatar on screen)"),
    ]
    # media + screen-recorded real call(s): the original real videos are direct recordings and the
    # avatars are screen captures, so a screen-recorded real call checks that a model is not just
    # flagging "screen capture". Same rungs, same frozen thresholds, the call's segments added as real.
    if (SCORES / "voice_heuristic-lr_old__media_call.csv").exists():
        comb = SCORES / "media_plus_call"

        def combine(media_file, call_file):
            if not (Path(media_file).exists() and Path(call_file).exists()):
                return None
            out = comb / Path(media_file).name.replace("__media.csv", "__media_plus_call.csv")
            rows = [r for f in (media_file, call_file) for r in csv.DictReader(open(f, newline="", encoding="utf-8"))]
            meta = scorefile.read(media_file)["meta"]
            scorefile.write(out, rows, dict(meta, dataset="media_plus_call"))
            return out
        pairs = {
            "voice": [(REPO / "eval/scores/media/voice_heuristic-lr__media.csv", SCORES / "voice_heuristic-lr_old__media_call.csv"),
                      (SCORES / "voice_lr-adapt__media.csv", SCORES / "voice_lr-adapt__media_call.csv")],
            "face": [(REPO / "eval/scores/media/face_heuristic-lr__media.csv", SCORES / "face_heuristic-lr_old__media_call.csv"),
                     (REPO / "eval/scores/media/face_cnn-effb0__media.csv", SCORES / "face_cnn-effb0_old__media_call.csv"),
                     (SCORES / "face_lr-adapt__media.csv", SCORES / "face_lr-adapt__media_call.csv"),
                     (SCORES / "face_cnn-adapt__media.csv", SCORES / "face_cnn-adapt__media_call.csv")]}
        for module, odev in (("voice", old_voice_dev), ("face", old_face_dev)):
            files = [f for f in (combine(a, b) for a, b in pairs[module]) if f]
            if files:
                tables.append((module, "media_plus_call", files, odev,
                               f"{module.capitalize()}, original media + screen-recorded real call (call person never in training)"))
    videos = list(csv.reader(open(WORK / "videos.csv", encoding="utf-8")))
    nv = Counter((v[1], v[2]) for v in videos)
    head = ["# Adapting to modern AI avatars: old models vs models retrained on new videos", "",
            f"Training videos (none of them in any test set): {nv[('bonafide', 'train')]} real + "
            f"{nv[('attack', 'train')]} AI-avatar for training, {nv[('bonafide', 'dev')]} real + {nv[('attack', 'dev')]} "
            f"AI-avatar held out (by video) to pick the CNN epoch and freeze every adapted threshold; "
            f"{sum(len(v) > 4 and v[4] == 'True' for v in videos)} of the training videos (watermarked avatar videos "
            "and one public clip) are used for training only, never dev (face frames capped). Test sets: the "
            "original 4 videos, the glasses recordings, and a screen-recorded real call of a test-set person "
            "(never in training), all untouched. Old rows use thresholds frozen on their original "
            "dev sets (ASVspoof / FF++), adapted rows on the adaptation dev set. Segments of one video are correlated, "
            "so CIs are optimistic.", ""]
    body = []
    for module, tset, files, odev, title in tables:
        files = [f for f in files if Path(f).exists()]
        if not files:
            continue
        cmd = [sys.executable, str(REPO / "eval" / "report.py"), *map(str, files)]
        for d in odev + new_dev:
            if Path(d).exists():
                cmd += ["--dev", str(d)]
        out = subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8").stdout
        body += [f"## {title}", "", out.split("\nEER is threshold-free")[0].strip(), ""]
    # dev-set numbers for reference
    for d in new_dev:
        if d.exists():
            s = scorefile.read(d)
            body.append(f"Adaptation dev, {s['meta']['method']}: EER {metrics.eer(s['scores'][s['is_bona']], s['scores'][~s['is_bona']])[0]:.2%}")
    body += ["", "EER is threshold-free (each set's own). APCER/BPCER use the threshold frozen on that method's dev set."]

    # ---- fusion on original media with the adapted models (video call: voice + face)
    def aligned(module_file, ds="media"):
        d = scorefile.read(SCORES / f"{module_file}__adapt_dev.csv")
        thr = metrics.eer(d["scores"][d["is_bona"]], d["scores"][~d["is_bona"]])[1]
        shift = np.log(0.65 / 0.35) - thr
        if not (SCORES / f"{module_file}__{ds}.csv").exists():
            return {}
        t = scorefile.read(SCORES / f"{module_file}__{ds}.csv")
        return {i: float(1 / (1 + np.exp(-(s + shift)))) for i, s in zip(t["id"], t["scores"])}
    face_file = "face_cnn-adapt" if (SCORES / "face_cnn-adapt__adapt_dev.csv").exists() else "face_lr-adapt"
    if face_file == "face_cnn-adapt":  # pick the face rung with the lower adaptation-dev EER (decided on dev only)
        e = {}
        for m in ("face_cnn-adapt", "face_lr-adapt"):
            d = scorefile.read(SCORES / f"{m}__adapt_dev.csv")
            e[m] = metrics.eer(d["scores"][d["is_bona"]], d["scores"][~d["is_bona"]])[0]
        face_file = min(e, key=e.get)
    vs = aligned("voice_lr-adapt") if (SCORES / "voice_lr-adapt__adapt_dev.csv").exists() else {}
    fs = aligned(face_file)
    ids = sorted({p.stem for lab in ("bonafide", "attack") for p in (MEDIA / "frames" / lab).glob("*.jpg")})
    groups = defaultdict(list)
    for i in ids:
        res = scoring.fuse_multi_modal_scores(voice_liveness_score=vs.get(i), face_liveness_score=fs.get(i), scenario="video_call")
        groups["real people" if i.startswith("real") else "AI avatars"].append(res["verdict"])
    V = [scoring.TRUSTED, scoring.SECONDARY, scoring.HIGH_RISK, scoring.INSUFFICIENT]
    body += ["", f"## Fusion on original media with adapted models (voice learned weights + {face_file}, chosen on dev)", "",
             "| Segments | n | " + " | ".join(V) + " |", "|---|---|" + "---|" * len(V)]
    for name in ("real people", "AI avatars"):
        c = Counter(groups[name])
        body.append(f"| {name} | {len(groups[name])} | " + " | ".join(str(c[v]) for v in V) + " |")
    dep_file = WORK / "media_call_deployed.json"
    if dep_file.exists():
        dep = json.loads(dep_file.read_text(encoding="utf-8"))
        vc, fc_ = aligned("voice_lr-adapt", "media_call"), aligned(face_file, "media_call")
        body += ["", "## Fusion on the screen-recorded real call (extra test; every segment should be Trusted)", "",
                 "| Models | n | " + " | ".join(V) + " |", "|---|---|" + "---|" * len(V)]
        for name, get in (("deployed (old)", lambda i: (dep[i].get("voice"), dep[i].get("face"))),
                          ("adapted", lambda i: (vc.get(i), fc_.get(i)))):
            c = Counter(scoring.fuse_multi_modal_scores(voice_liveness_score=get(i)[0], face_liveness_score=get(i)[1],
                                                        scenario="video_call")["verdict"] for i in sorted(dep))
            body.append(f"| {name} | {len(dep)} | " + " | ".join(str(c[v]) for v in V) + " |")
    (RESULTS / "adapt_media.md").write_text("\n".join(head + body) + "\n", encoding="utf-8")
    print("wrote", RESULTS / "adapt_media.md")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="stage", required=True)
    a = sub.add_parser("prepare")
    a.add_argument("--train-real", required=True)
    a.add_argument("--train-fake", required=True)
    a.add_argument("--dev", action="append", default=[], help="file name of a training video to put in dev (repeatable)")
    a.add_argument("--extra-test-real", help="folder of screen-recorded real calls: extra test set, never trained on")
    b = sub.add_parser("face-cnn")
    b.add_argument("--epochs", type=int, default=5)
    b.add_argument("--lr", type=float, default=1e-4)
    b.add_argument("--batch", type=int, default=32)
    sub.add_parser("fit")
    args = p.parse_args()
    {"prepare": prepare, "face-cnn": face_cnn, "fit": fit}[args.stage](args)


if __name__ == "__main__":
    main()
