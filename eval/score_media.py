"""Score original media (no capture chain): real-person recordings vs AI-avatar videos.

    backend\\.venv\\Scripts\\python.exe eval/score_media.py --real "<folder of real .mp4>" --fake "<folder of AI-avatar .mp4>"

Each video is cut into 5-second segments: the segment's audio (16 kHz mono, as the glasses record)
and one frame from its middle. Every segment is scored by the deployed and comparison models with
thresholds frozen on development data (eval/report.py), and fused into a video-call verdict.
AASIST voice rungs run in the GPU venv (../aasist/.venv) on the extracted audio.
Results: eval/results/media_*.md. Test-only material: nothing here trains or tunes.

Caveat (reported): segments of one video are not independent, so the bootstrap CIs (per segment)
are optimistic; and real and fake may also differ in how they were recorded/encoded.
"""

import argparse
import csv
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "eval"))
sys.path.insert(0, str(REPO / "backend"))
import scorefile  # noqa: E402
from utils import face_model, scoring, voice_model  # noqa: E402
from utils.anti_spoofing import analyze_facial_liveness, analyze_voice_liveness, face_features, voice_features  # noqa: E402

SR, SEG = 16000, 5
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE_DEV = [REPO / f"eval/scores/voice/{t}__asvspoof2019_dev.csv" for t in
             ("heuristic", "heuristic-lr", "aasist-l_pretrained", "aasist-l_ft_both", "aasist-l_scratch_both")]
FACE_DEV = [REPO / f"eval/scores/face/face_{t}__ffpp_c23_val.csv" for t in ("heuristic", "heuristic-lr", "cnn-effb0")]
AASIST = (("pretrained", None, "AASIST-L pretrained"),
          ("ft_both", REPO.parent / "aasist/runs/aasist-l_ft_both/final.pth", "AASIST-L fine-tuned (RawBoost+channel)"),
          ("scratch_both", REPO.parent / "aasist/runs/aasist-l_scratch_both/final.pth", "AASIST-L from scratch (RawBoost+channel)"))


def extract(video, label, tag, out):
    """-> list of segments: dict(id, label, wav, jpg, video)."""
    wav_full = out / "full" / f"{tag}.wav"
    wav_full.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(SR),
                    "-sample_fmt", "s16", str(wav_full)], check=True)
    audio, _ = sf.read(wav_full, dtype="int16")
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    segs = []
    for k in range(len(audio) // (SR * SEG)):
        sid = f"{tag}_{k:03d}"
        wav = out / "voice" / label / f"{sid}.wav"
        wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(wav, audio[k * SR * SEG:(k + 1) * SR * SEG], SR, subtype="PCM_16")
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((k + 0.5) * SEG * fps))
        ok, frame = cap.read()
        jpg = out / "frames" / label / f"{sid}.jpg"
        jpg.parent.mkdir(parents=True, exist_ok=True)
        if ok:
            cv2.imwrite(str(jpg), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        segs.append(dict(id=sid, label=label, wav=wav, jpg=jpg if ok else None, video=tag))
    cap.release()
    return segs


def report(test_files, dev_files, out_md, title, lines):
    cmd = [sys.executable, str(REPO / "eval" / "report.py"), *map(str, test_files), "--out", str(out_md)]
    for d in dev_files:
        if d.exists():
            cmd += ["--dev", str(d)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    out_md.write_text(f"# {title}\n\n" + "\n".join(lines) + "\n\n" + out_md.read_text(encoding="utf-8"), encoding="utf-8")
    print("wrote", out_md)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--real", required=True)
    p.add_argument("--fake", required=True)
    p.add_argument("--out", default=str(REPO.parent / "datasets" / f"media_eval_{datetime.now():%Y-%m-%d}"))
    args = p.parse_args()
    out = Path(args.out)
    scores_dir, results = REPO / "eval" / "scores" / "media", REPO / "eval" / "results"
    scores_dir.mkdir(parents=True, exist_ok=True)

    segs, videos = [], []
    for folder, label in ((args.real, "bonafide"), (args.fake, "attack")):
        for i, v in enumerate(sorted(Path(folder).glob("*.mp4"))):
            tag = f"{'real' if label == 'bonafide' else 'fake'}{i + 1}"
            videos.append((tag, v.name))
            segs += extract(v, label, tag, out)
    print(f"{len(segs)} segments from {len(videos)} videos: {videos}")

    # ---------------- voice (CPU rungs)
    rows = {"Heuristic": [], "Heuristic, learned weights": []}
    voice_live, gated = {}, Counter()
    for s in segs:
        x, sr = sf.read(s["wav"], dtype="float64")
        feats = voice_features(x, sr)
        rms = float(np.sqrt(np.mean(x ** 2)))
        voice_live[s["id"]] = voice_model.assess(*feats, rms=rms)["voice_liveness_score"]
        if not voice_model.speech_present(feats[1], rms):
            gated[s["label"]] += 1
            continue
        base = dict(id=s["id"], label=s["label"], subset="media", attack_type="" if s["label"] == "bonafide" else "ai_avatar",
                    device="original_media", speaker_id="")
        rows["Heuristic"].append(dict(base, score=f"{analyze_voice_liveness(str(s['wav']))['voice_liveness_score']:.6f}"))
        rows["Heuristic, learned weights"].append(dict(base, score=f"{voice_model.model_score(*feats):.6f}"))
    voice_files = []
    for method, r in rows.items():
        f = scores_dir / f"voice_{'heuristic-lr' if 'learned' in method else 'heuristic'}__media.csv"
        scorefile.write(f, r, dict(module="voice", method=method, dataset="media"))
        voice_files.append(f)
    # AASIST rungs on the speech segments (same set the CPU rungs scored)
    vdir = out / "voice"
    with open(vdir / "labels.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["path", "label", "attack_type", "device", "speaker_id"])
        kept = {r["id"] for r in rows["Heuristic"]}
        for s in segs:
            if s["id"] in kept:
                w.writerow([f"{s['label']}/{s['wav'].name}", s["label"], "" if s["label"] == "bonafide" else "ai_avatar",
                            "original_media", ""])
    gpu_py = REPO.parent / "aasist" / ".venv" / "Scripts" / "python.exe"
    for tag, weights, method in AASIST:
        f = scores_dir / f"voice_aasist-l_{tag}__media.csv"
        cmd = [str(gpu_py), str(REPO / "eval/voice/score_aasist.py"), "--dataset", "folder", "--root", str(vdir),
               "--method-name", method, "--out", str(f)]
        if weights:
            cmd += ["--weights", str(weights)]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(REPO))
        if r.returncode == 0:
            voice_files.append(f)
        else:
            print(f"AASIST {tag} failed:", r.stderr[-400:])
    n = Counter(r["label"] for r in rows["Heuristic"])
    report(voice_files, VOICE_DEV, results / "media_voice.md",
           "Voice on original media: real people vs AI avatars (no capture chain)",
           [f"Videos: {videos}. 5-s segments with speech: {n['bonafide']} real / {n['attack']} AI "
            f"(no-speech segments not scored: {gated['bonafide']} real / {gated['attack']} AI).",
            "Segments of one video are correlated, so CIs are optimistic; real and AI videos may also differ in recording/encoding."])

    # ---------------- face
    lr_meta = scorefile.read(FACE_DEV[1])["meta"]
    frows = {"Face heuristic": [], "Face heuristic, learned weights": [], "Face CNN fine-tuned (EfficientNet-B0, FF++)": []}
    face_live, nofound = {}, Counter()
    for s in segs:
        if s["jpg"] is None:
            continue
        img = cv2.imread(str(s["jpg"]))
        base = dict(id=s["id"], label=s["label"], subset="media", attack_type="" if s["label"] == "bonafide" else "ai_avatar",
                    device="original_media", speaker_id="")
        frows["Face heuristic"].append(dict(base, score=f"{analyze_facial_liveness(str(s['jpg']))['face_liveness_score']:.6f}"))
        feats = face_features(img)
        if feats is not None:
            z = (np.log(np.maximum(np.array(feats[:3], dtype=float), 1e-12)) - lr_meta["mu"]) / np.array(lr_meta["sd"])
            frows["Face heuristic, learned weights"].append(dict(base, score=f"{float(np.r_[1.0, z] @ np.array(lr_meta['weights'])):.6f}"))
        r = face_model.assess(img)
        face_live[s["id"]] = r["face_liveness_score"]
        if r["face_found"]:
            frows["Face CNN fine-tuned (EfficientNet-B0, FF++)"].append(dict(base, score=f"{r['logit']:.6f}"))
        else:
            nofound[s["label"]] += 1
    face_files = []
    for method, r in frows.items():
        tag = "cnn-effb0" if "CNN" in method else ("heuristic-lr" if "learned" in method else "heuristic")
        f = scores_dir / f"face_{tag}__media.csv"
        scorefile.write(f, r, dict(module="face", method=method, dataset="media"))
        face_files.append(f)
    nf = Counter(r["label"] for r in frows["Face heuristic"])
    report(face_files, FACE_DEV, results / "media_face.md",
           "Face on original media: real people vs AI avatars (no capture chain)",
           [f"Videos: {videos}. One frame per 5-s segment: {nf['bonafide']} real / {nf['attack']} AI. "
            f"No face found (CNN not evaluated): {nofound['bonafide']} real / {nofound['attack']} AI.",
            "Frames of one video are correlated, so CIs are optimistic; real and AI videos may also differ in recording/encoding."])

    # ---------------- fusion: each segment = one video-call check (deployed models)
    groups = {"real people": [], "AI avatars": []}
    for s in segs:
        res = scoring.fuse_multi_modal_scores(voice_liveness_score=voice_live.get(s["id"]),
                                              face_liveness_score=face_live.get(s["id"]), scenario="video_call")
        groups["real people" if s["label"] == "bonafide" else "AI avatars"].append(res["verdict"])
    V = [scoring.TRUSTED, scoring.SECONDARY, scoring.HIGH_RISK, scoring.INSUFFICIENT]
    lines = ["# Fusion on original media: verdicts per 5-s segment (video-call scenario, deployed models)", "",
             "| Segments | n | " + " | ".join(V) + " |", "|---|---|" + "---|" * len(V)]
    for name, vs in groups.items():
        c = Counter(vs)
        lines.append(f"| {name} | {len(vs)} | " + " | ".join(str(c[v]) for v in V) + " |")
    (results / "media_fusion.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", results / "media_fusion.md")


if __name__ == "__main__":
    main()
