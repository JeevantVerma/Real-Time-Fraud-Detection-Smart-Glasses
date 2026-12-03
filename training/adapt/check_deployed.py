"""Check the adapted models through the backend's own code path (FDS_MODEL_SET=adapted).

    backend\\.venv\\Scripts\\python.exe training/adapt/check_deployed.py

adapt_media.py scores the face CNN on saved JPEG crops; the backend crops each frame itself
(utils/face_model.py). This re-scores the same test frames through the backend path, for both
model sets, and reports module results plus video-call fusion. Test data only; nothing is fit.
Writes eval/results/adapt_deployed.md.
"""

import csv
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MEDIA = REPO.parent / "datasets" / "media_eval_2026-12-03"
WORK = REPO.parent / "datasets" / "adapt_2026-12-03"
T3 = REPO / "backend" / "debug_recordings" / "_T3_glasses_3dec"
OUT = REPO / "eval" / "results" / "adapt_deployed.md"
CALL_VIDEOS = Path(r"C:/Users/Jeevant/Desktop/castone vide/test_real_call")  # --extra-test-real of adapt_media.py


def call_frames():
    """Mid-segment frames of the screen-recorded real call(s), cut as in adapt_media.py prepare."""
    import cv2
    out = WORK / "media_call_frames"
    if out.is_dir():
        return
    out.mkdir(parents=True)
    vids = sorted(p for p in CALL_VIDEOS.iterdir() if p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"})
    for i, v in enumerate(vids):
        cap = cv2.VideoCapture(str(v))
        fps, n = cap.get(cv2.CAP_PROP_FPS) or 30, int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for k in range(int(n / fps) // 5):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int((k + 0.5) * 5 * fps))
            ok, img = cap.read()
            if ok:
                cv2.imwrite(str(out / f"call{i + 1}_{k:03d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        cap.release()


def run_one(model_set):
    """Score everything with one model set; returns dict of per-segment module scores."""
    import cv2
    sys.path.insert(0, str(REPO / "backend"))
    from utils import face_model, voice_model
    vrows = list(csv.DictReader(open(WORK / "voice.csv", newline="", encoding="utf-8")))
    voice = {(r["set"], r["id"]): (r["label"], voice_model.assess(float(r["hf"]), float(r["cstd"]), float(r["ev"]))["voice_liveness_score"])
             for r in vrows if r["set"] in ("media", "glasses", "media_call")}
    face = {}
    for lab in ("bonafide", "attack"):
        for jpg in sorted((MEDIA / "frames" / lab).glob("*.jpg")):
            face[("media", jpg.stem)] = (lab, face_model.assess(cv2.imread(str(jpg)))["face_liveness_score"])
    for folder, lab in (("face_call_real", "bonafide"), ("face_call_fake", "attack")):
        for jpg in sorted((T3 / "images" / folder).glob("*.jpg")):
            face[("glasses", f"{folder}_{jpg.stem}")] = (lab, face_model.assess(cv2.imread(str(jpg)))["face_liveness_score"])
    for jpg in sorted((WORK / "media_call_frames").glob("*.jpg")) if (WORK / "media_call_frames").is_dir() else []:
        face[("media_call", jpg.stem)] = ("bonafide", face_model.assess(cv2.imread(str(jpg)))["face_liveness_score"])
    return dict(model=voice_model.MODEL["name"], face=face_model.MODEL_PATH.name,
                voice={f"{k[0]}|{k[1]}": v for k, v in voice.items()}, face_s={f"{k[0]}|{k[1]}": v for k, v in face.items()})


def main():
    if os.environ.get("_CHECK_CHILD"):
        import json
        print("JSON" + json.dumps(run_one(os.environ.get("FDS_MODEL_SET", ""))))
        return
    import json
    call_frames()
    sys.path.insert(0, str(REPO / "eval"))
    sys.path.insert(0, str(REPO / "backend"))
    import metrics
    import numpy as np
    from utils import scoring
    res = {}
    for ms in ("default", "adapted"):
        env = dict(os.environ, _CHECK_CHILD="1", FDS_MODEL_SET="" if ms == "default" else "adapted")
        out = subprocess.run([sys.executable, __file__], env=env, capture_output=True, text=True, encoding="utf-8").stdout
        res[ms] = json.loads(out[out.rindex("JSON") + 4:].strip())
    lines = ["# Adapted vs default models, through the backend's own code path", "",
             "Same test material as eval/results/adapt_media.md (original 4 videos, glasses recordings, the "
             "screen-recorded real call), scored by utils/voice_model.py and utils/face_model.py exactly as the "
             "server runs them, with FDS_MODEL_SET unset (default) or `adapted`. Accept = module score above "
             "fusion's 0.65 line. No-speech / no-face items are not scored.", "",
             "| Module | Test set | Model set | Genuine accepted | AI accepted | EER | AUC |", "|---|---|---|---|---|---|---|"]
    for mod, key in (("Voice", "voice"), ("Face", "face_s")):
        for tset in ("media", "glasses", "media_call"):
            for ms in ("default", "adapted"):
                items = [(lab, s) for k, (lab, s) in res[ms][key].items() if k.startswith(tset + "|") and s is not None]
                if not items:
                    continue
                g = np.array([s for lab, s in items if lab == "bonafide"])
                a = np.array([s for lab, s in items if lab == "attack"])
                acc = lambda x: f"{int((x > 0.65).sum())}/{len(x)} ({(x > 0.65).mean():.0%})" if len(x) else "-"
                e = f"{metrics.eer(g, a)[0]:.1%}" if len(a) and len(g) else "-"
                auc = f"{metrics.auc(g, a):.2f}" if len(a) and len(g) else "-"
                lines.append(f"| {mod} | {tset} | {ms} | {acc(g)} | {acc(a)} | {e} | {auc} |")
    # fusion per 5-s segment on media (+ call), video-call scenario
    V = [scoring.TRUSTED, scoring.SECONDARY, scoring.HIGH_RISK, scoring.INSUFFICIENT]
    lines += ["", "## Fused video-call verdicts per 5-s segment (voice + face, as the server fuses them)", "",
              "| Segments | Model set | n | " + " | ".join(V) + " |", "|---|---|---|" + "---|" * len(V)]
    for tset, group, pref in (("media", "real people (original videos)", "real"), ("media", "AI avatars (original videos)", "fake"),
                              ("media_call", "screen-recorded real call", "call")):
        for ms in ("default", "adapted"):
            ids = sorted({k.split("|")[1] for k in list(res[ms]["voice"]) + list(res[ms]["face_s"])
                          if k.startswith(tset + "|") and k.split("|")[1].startswith(pref)})
            if not ids:
                continue
            c = Counter(scoring.fuse_multi_modal_scores(
                voice_liveness_score=res[ms]["voice"].get(f"{tset}|{i}", (None, None))[1],
                face_liveness_score=res[ms]["face_s"].get(f"{tset}|{i}", (None, None))[1], scenario="video_call")["verdict"]
                for i in ids)
            lines.append(f"| {group} | {ms} | {len(ids)} | " + " | ".join(str(c[v]) for v in V) + " |")
    lines += ["", f"Models: default = {res['default']['model']} + {res['default']['face']}; "
                  f"adapted = {res['adapted']['model']} + {res['adapted']['face']}."]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
