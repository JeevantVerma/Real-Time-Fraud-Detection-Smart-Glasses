"""Own-media document and face-to-ID test with SPECIMEN mock staff ID cards.

    backend\\.venv\\Scripts\\python.exe eval/score_mock_ids.py

Uses the two consenting team members' real videos already cut by eval/score_media.py
(../datasets/media_eval_<date>/frames/bonafide/real1_*.jpg, real2_*.jpg):
  - portraits: face crops from early segments (5, 15, 25) of each video, one card per
    portrait per design (tools/make_mock_ids.py card layout, fictional names, SPECIMEN marks)
    -> 3 portraits x 3 designs x 2 people = 18 genuine cards;
  - tampered: every genuine card edited twice and re-saved as JPEG, as a forger would:
    photo_swap (the other member's portrait pasted in) and text_edit (employee ID changed)
    -> 36 tampered cards;
  - live faces for face-to-ID: frames from the later part of each video (segment >= 40),
    so the live photo is not the frame the card portrait came from.
Document check: the deployed learned-weight ELA model (utils/document_model.py) and the
hand-set ELA rule, thresholds frozen on SIDTD validation. Face-to-ID: DeepFace Facenet +
MTCNN as in routes/face.py (embeddings computed once per image; distance = cosine, the
pair's smallest over detected faces, as DeepFace.verify does), at the deployed raw-similarity
threshold 0.312 (chosen on LFW). Cards and crops stay in deliverables/mock_ids/ (gitignored);
score files hold numbers only. Test-only: nothing here trains or tunes.
"""

import argparse
import random
import subprocess
import sys
from itertools import product
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "eval"))
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "tools"))
import metrics  # noqa: E402
import scorefile  # noqa: E402
from make_mock_ids import DESIGNS, card, portrait, text_edit  # noqa: E402
from utils import document_model  # noqa: E402
from utils.anti_spoofing import analyze_document_authenticity  # noqa: E402

FACE_ID_THRESHOLD = 0.312  # routes/face.py
PORTRAIT_SEGS = (5, 15, 25)
LIVE_FROM, N_LIVE = 40, 6
HAAR = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def crop_portrait(frame_path, out_path):
    """Passport-style crop (250:320) around the largest face."""
    img = cv2.imread(str(frame_path))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = HAAR.detectMultiScale(gray, 1.1, 5, minSize=(80, 80))
    if len(faces) == 0:
        return False
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    ch = int(h * 2.0)
    cw = int(ch * 250 / 320)
    cx, cy = x + w // 2, y + int(h * 0.6)
    x0, y0 = max(0, cx - cw // 2), max(0, cy - ch // 2)
    crop = img[y0:min(img.shape[0], y0 + ch), x0:min(img.shape[1], x0 + cw)]
    cv2.imwrite(str(out_path), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return True


def build_cards(frames, out):
    rng = random.Random(11)
    (out / "portraits").mkdir(parents=True, exist_ok=True)
    (out / "genuine").mkdir(parents=True, exist_ok=True)
    (out / "tampered").mkdir(parents=True, exist_ok=True)
    people = {}
    for i, video in enumerate(("real1", "real2")):
        key = f"member{i + 1}"
        pics = []
        for s in PORTRAIT_SEGS:
            p = out / "portraits" / f"{key}_s{s:02d}.jpg"
            if crop_portrait(frames / f"{video}_{s:03d}.jpg", p):
                pics.append(p)
        people[key] = dict(video=video, display=f"Test Officer {chr(65 + i)}", pics=pics,
                           dob=f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(1985, 2004)}",
                           blood=rng.choice(["A+", "B+", "O+", "AB+"]))
    cards = []  # dict(path, person, kind, edit, design)
    keys = list(people)
    for key, p in people.items():
        other = people[keys[1 - keys.index(key)]]
        for j, pic_path in enumerate(p["pics"]):
            pic = portrait(pic_path)
            other_pic = portrait(other["pics"][j % len(other["pics"])])
            for design in range(len(DESIGNS)):
                emp_id = f"{DESIGNS[design][0][:3]}/{rng.randint(10000, 99999)}"
                name = f"d{design + 1}_{key}_p{j + 1}"
                g = card(design, p, pic, emp_id, rng)
                gpath = out / "genuine" / f"{name}.jpg"
                g.save(gpath, quality=92)
                cards.append(dict(path=gpath, person=key, kind="genuine", edit="", design=design + 1))
                base = Image.open(gpath).convert("RGB")
                t = base.copy()
                t.paste(other_pic, (40, 160))
                ImageDraw.Draw(t).rectangle((40, 160, 290, 480), outline=(60, 60, 60), width=2)
                tpath = out / "tampered" / f"{name}_photo_swap.jpg"
                t.save(tpath, quality=rng.choice([85, 90, 95]))
                cards.append(dict(path=tpath, person=key, kind="tampered", edit="photo_swap", design=design + 1))
                tpath = out / "tampered" / f"{name}_text_edit.jpg"
                text_edit(base, design, rng).save(tpath, quality=rng.choice([85, 90, 95]))
                cards.append(dict(path=tpath, person=key, kind="tampered", edit="text_edit", design=design + 1))
    return people, cards


def embeddings(path):
    from deepface import DeepFace
    reps = DeepFace.represent(img_path=str(path), model_name="Facenet", detector_backend="mtcnn",
                              enforce_detection=False)
    return [np.array(r["embedding"], dtype=float) for r in reps]


def similarity(ea, eb):
    if not ea or not eb:
        return None
    d = min(1 - float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b))) for a in ea for b in eb)
    return max(0.0, min(1.0, 1.0 - d / 0.8))


def pct(x):
    return f"{100 * x:.2f}%"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--media", default=str(REPO.parent / "datasets" / "media_eval_2026-12-03"))
    p.add_argument("--out", default=str(REPO / "deliverables" / "mock_ids" / "eval_set"))
    args = p.parse_args()
    frames, out = Path(args.media) / "frames" / "bonafide", Path(args.out)
    scores_dir, results = REPO / "eval" / "scores" / "mock_ids", REPO / "eval" / "results"
    scores_dir.mkdir(parents=True, exist_ok=True)

    people, cards = build_cards(frames, out)
    n_gen = sum(c["kind"] == "genuine" for c in cards)
    print(f"cards: {n_gen} genuine, {len(cards) - n_gen} tampered; portraits per person:",
          {k: len(v["pics"]) for k, v in people.items()})

    # ---------------- document check
    rows = {"Document heuristic (ELA)": [], "Document heuristic, learned weights": []}
    for c in cards:
        r = analyze_document_authenticity(str(c["path"]))
        d = r["details"]
        base = dict(id=c["path"].stem, label="bonafide" if c["kind"] == "genuine" else "attack", subset="mock_id",
                    attack_type=c["edit"], device="digital_card", speaker_id="")
        rows["Document heuristic (ELA)"].append(dict(base, score=f"{r['doc_authenticity_score']:.6f}"))
        rows["Document heuristic, learned weights"].append(
            dict(base, score=f"{document_model.model_score(d['ela_std'], d['ela_mean']):.6f}"))
    files = []
    for method, r in rows.items():
        f = scores_dir / f"doc_{'heuristic-lr' if 'learned' in method else 'heuristic'}__mock_id.csv"
        scorefile.write(f, r, dict(module="document", method=method, dataset="mock_id",
                                   input_policy="digital SPECIMEN card image (no camera)"))
        files.append(f)
    md = results / "mock_id_document.md"
    cmd = [sys.executable, str(REPO / "eval" / "report.py"), *map(str, files), "--by", "attack_type", "--out", str(md)]
    for t in ("heuristic", "heuristic-lr"):
        cmd += ["--dev", str(REPO / f"eval/scores/document/doc_{t}__sidtd_val.csv")]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    md.write_text("# Document check on SPECIMEN mock staff IDs (own media, digital cards)\n\n"
                  f"{n_gen} genuine cards (2 consenting members x 3 portraits x 3 fictional designs, saved once as JPEG) vs "
                  f"{len(cards) - n_gen} tampered (each card edited twice: photo_swap, text_edit; re-saved as JPEG). "
                  "Digital files, not photographed by a camera: this tests the forgery signal itself; "
                  "a camera photo of a printed or on-screen card adds its own compression and blur. "
                  "Cards are correlated (same layouts and people), so CIs are optimistic.\n\n"
                  "Reading: the learned-weight model ranks tampered cards lower on average (right direction, AUC above 0.5) "
                  "but every clean digital card, genuine or not, falls below the SIDTD-frozen threshold: flat computer-drawn "
                  "cards have far lower compression error than SIDTD's photographed ID templates. The two global ELA "
                  "statistics also cannot localise a small pasted patch (text_edit at chance). Finding: needs localised "
                  "forgery maps and training on camera-captured cards.\n\n"
                  + md.read_text(encoding="utf-8"), encoding="utf-8")
    print("wrote", md)

    # ---------------- face-to-ID: live frame vs presented card
    live = {}
    for key, pp in people.items():
        segs = sorted(frames.glob(f"{pp['video']}_*.jpg"))
        later = [s for s in segs if int(s.stem.split("_")[1]) >= LIVE_FROM]
        idx = np.linspace(0, len(later) - 1, N_LIVE).round().astype(int)
        live[key] = [later[i] for i in idx]
    emb = {}
    for path in [c["path"] for c in cards if c["kind"] == "genuine" or c["edit"] == "photo_swap"] + \
            [x for v in live.values() for x in v]:
        emb[path] = embeddings(path)
    pairs = []  # (label, kind, sim)
    for c in cards:
        if c["kind"] == "genuine":
            for key in people:
                for lv in live[key]:
                    pairs.append(("bonafide" if key == c["person"] else "attack",
                                  "same person" if key == c["person"] else "other person's genuine card",
                                  similarity(emb[lv], emb[c["path"]]), c["path"].stem + "|" + lv.stem))
        elif c["edit"] == "photo_swap":
            # card in c["person"]'s name carrying the other member's photo, shown by c["person"]
            for lv in live[c["person"]]:
                pairs.append(("attack", "photo-swapped card, named holder presents it",
                              similarity(emb[lv], emb[c["path"]]), c["path"].stem + "|" + lv.stem))
    failed = sum(s is None for _, _, s, _ in pairs)
    ok = [x for x in pairs if x[2] is not None]
    fid_rows = [dict(id=i, label=l, score=f"{s:.6f}", subset="mock_id", attack_type=k, device="original_media",
                     speaker_id="") for l, k, s, i in ok]
    scorefile.write(scores_dir / "face_id_mtcnn__mock_id.csv", fid_rows,
                    dict(module="face_id", method="DeepFace Facenet + mtcnn detector", dataset="mock_id",
                         input_policy="live video frame vs digital SPECIMEN card, as routes/face.py"))
    gen = np.array([s for l, _, s, _ in ok if l == "bonafide"])
    lines = ["# Face-to-ID on SPECIMEN mock staff IDs (own media)", "",
             f"Live photo = a frame from the member's own video (later part, segment >= {LIVE_FROM}, {N_LIVE} per member); "
             "presented ID = a digital mock card (portrait taken from an earlier segment of the same video). "
             f"Matched exactly as deployed (Facenet + MTCNN, raw similarity threshold {FACE_ID_THRESHOLD} from LFW). "
             f"Pairs where no face was found: {failed}. Only two people, and live/card faces come from the same "
             "recording session, so this is a functional check, not a population estimate.", "",
             "| Pairs | n | Accepted as same person | Rejected | Mean similarity |", "|---|---|---|---|---|"]
    kinds = ["same person", "other person's genuine card", "photo-swapped card, named holder presents it"]
    for k in kinds:
        s = np.array([x[2] for x in ok if x[1] == k])
        if s.size:
            acc = int((s >= FACE_ID_THRESHOLD).sum())
            lines.append(f"| {k} | {s.size} | {acc} ({pct(acc / s.size)}) | {s.size - acc} | {s.mean():.3f} |")
    imp = np.array([s for l, _, s, _ in ok if l == "attack"])
    e = metrics.eer(gen, imp)[0]
    fnmr = float((gen < FACE_ID_THRESHOLD).mean())
    fmr = float((imp >= FACE_ID_THRESHOLD).mean())
    lines += ["", f"At the deployed threshold: false match rate {pct(fmr)}, false non-match rate {pct(fnmr)}. "
              f"EER {pct(e)}, AUC {metrics.auc(gen, imp):.4f} (threshold-free).",
              f"Genuine pairs: lowest similarity {gen.min():.3f}; impostor pairs: mean {imp.mean():.3f}, highest {imp.max():.3f}."]
    lfw = REPO / "eval/scores/face_id/deepface_facenet_mtcnn__lfw.csv"
    if lfw.exists():
        L = scorefile.read(lfw)
        li, lg = L["scores"][~L["is_bona"]], L["scores"][L["is_bona"]]
        lines += ["", f"Why impostors pass: on LFW (where the threshold was chosen) impostor pairs average {li.mean():.3f}; "
                  f"these two members' impostor pairs average {imp.mean():.3f}, i.e. the model finds two people of similar "
                  "age and appearance far more alike than LFW's mostly unrelated celebrity pairs (a known demographic effect "
                  "of face recognisers trained on web celebrity data). The ranking is perfect; the LFW-chosen operating point "
                  "does not transfer.",
                  "", "Post-hoc comparison only (not deployed, not chosen on this data): DeepFace's own default Facenet "
                  f"cutoff (cosine distance 0.40 = similarity 0.50) gives LFW FMR {pct(float((li >= 0.5).mean()))} / "
                  f"FNMR {pct(float((lg < 0.5).mean()))}, and here FMR {pct(float((imp >= 0.5).mean()))} / "
                  f"FNMR {pct(float((gen < 0.5).mean()))}."]
    (results / "mock_id_face_id.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", results / "mock_id_face_id.md")


if __name__ == "__main__":
    main()
