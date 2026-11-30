"""Score the own-device (T3) recording session — every module, every rung we can run on CPU.

    backend\\.venv\\Scripts\\python.exe eval/score_t3.py                 # voice, face, document, fusion (video call)
    backend\\.venv\\Scripts\\python.exe eval/score_t3.py --face-id       # + face-to-ID and in-person fusion (slow, DeepFace)
    backend\\.venv\\Scripts\\python.exe eval/score_t3.py --live-order jeevant,yuvansh   # who sat first in step D

Reads backend/debug_recordings/ as written by tools/record_t3.py (+ deliverables/mock_ids/index.csv)
and writes score files to eval/scores/t3/ and tables to eval/results/t3_*.md. Thresholds are the
ones frozen on each module's development data (eval/report.py with the dev/val score files); nothing
here trains or tunes on T3. Each step's photo is paired with its voice clip by timestamp. Images with
no face found and clips gated as no speech are counted separately, not scored, exactly as deployed.

AASIST rungs for voice and the document CNN need the GPU venv; this script freezes the voice set
(labels.csv) and prints those commands at the end.
"""

import argparse
import csv
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "eval"))
sys.path.insert(0, str(REPO / "backend"))
import scorefile  # noqa: E402
from utils import document_model, face_model, scoring, voice_model  # noqa: E402
from utils.anti_spoofing import (analyze_document_authenticity, analyze_facial_liveness,  # noqa: E402
                                 analyze_voice_liveness, face_features, voice_features)

REC = REPO / "backend" / "debug_recordings"
FREEZE = REPO.parent / "datasets" / f"T3_own_device_{datetime.now():%Y-%m-%d}" / "voice"
SCORES = REPO / "eval" / "scores" / "t3"
RESULTS = REPO / "eval" / "results"
DEV = {"face": [REPO / f"eval/scores/face/face_{t}__ffpp_c23_val.csv" for t in ("heuristic", "heuristic-lr", "cnn-effb0")],
       "document": [REPO / f"eval/scores/document/doc_{t}__sidtd_val.csv" for t in ("heuristic", "heuristic-lr")],
       "voice": [REPO / f"eval/scores/voice/{t}__asvspoof2019_dev.csv" for t in ("heuristic", "heuristic-lr")]}
FACE_COMPARISONS = {  # name: (genuine folders, attack folders, what it tests)
    "screen": (["face_screen_real"], ["face_call_fake"], "real vs deepfake videos on the same laptop screen (matched)"),
    "video_call": (["face_call_real"], ["face_call_fake"], "genuine video call vs deepfake on screen"),
    "in_person": (["face_live"], ["face_photo"], "live person vs photo on a phone (presentation attack)"),
}
VOICE_COMPARISONS = {"laptop_call": (["bonafide_call"], ["attack_tts"], "genuine call vs AI voice, same laptop speaker")}


def ts(p):
    m = re.search(r"_(\d{8}_\d{6})_", Path(p).name)
    return datetime.strptime(m.group(1), "%Y%m%d_%H%M%S") if m else None


def files(folder, image):
    d = REC / "images" / folder if image else REC / folder
    pat = "*.jpg" if image else "*.wav"
    return sorted(d.glob(pat), key=lambda p: (ts(p) or datetime.min, p.name)) if d.is_dir() else []


def frozen_dev_methods(dev_files):
    return {scorefile.read(f)["meta"]["method"]: f for f in dev_files if Path(f).exists()}


def write_and_report(module, name, rows_by_method, dev_files, title, extra_lines):
    """rows_by_method: {method: [row dicts]} -> score files + eval/report.py table."""
    SCORES.mkdir(parents=True, exist_ok=True)
    test_files = []
    for method, rows in rows_by_method.items():
        if not rows or len({r["label"] for r in rows}) < 2:
            continue
        tag = re.sub(r"[^a-z0-9]+", "-", method.lower()).strip("-")
        out = SCORES / f"{module}_{tag}__t3_{name}.csv"
        scorefile.write(out, rows, dict(module=module, method=method, dataset=f"t3_{name}",
                                        input_policy="own-device capture through the glasses (T3, test only)"))
        test_files.append(str(out))
    md = RESULTS / f"t3_{module}_{name}.md"
    if not test_files:
        md.write_text(f"# {title}\n\nNot enough data yet (need both genuine and attack samples).\n", encoding="utf-8")
        return
    cmd = [sys.executable, str(REPO / "eval" / "report.py"), *test_files, "--out", str(md)]
    for d in dev_files:
        if Path(d).exists():
            cmd += ["--dev", str(d)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    body = md.read_text(encoding="utf-8")
    md.write_text(f"# {title}\n\n" + "\n".join(extra_lines) + "\n\n" + body, encoding="utf-8")
    print(f"wrote {md}")


# ------------------------------------------------------------------ voice
def score_voice():
    methods = frozen_dev_methods(DEV["voice"])
    for name, (gen, att, what) in VOICE_COMPARISONS.items():
        rows, gated = defaultdict(list), Counter()
        for folders, label in ((gen, "bonafide"), (att, "attack")):
            for folder in folders:
                for p in files(folder, False):
                    x, sr = sf.read(str(p), dtype="float64")
                    rms = float(np.sqrt(np.mean(x ** 2)))
                    feats = voice_features(x, sr)
                    if not voice_model.speech_present(feats[1], rms):
                        gated[label] += 1
                        continue
                    base = dict(id=f"{folder}/{p.name}", label=label, subset=f"t3_{name}",
                                attack_type="" if label == "bonafide" else folder, device="glasses", speaker_id="")
                    rows["Heuristic"].append(dict(base, score=f"{analyze_voice_liveness(str(p))['voice_liveness_score']:.6f}"))
                    rows["Heuristic, learned weights"].append(dict(base, score=f"{voice_model.model_score(*feats):.6f}"))
        n = Counter(r["label"] for r in rows["Heuristic"])
        write_and_report("voice", name, {m: r for m, r in rows.items() if m in methods}, DEV["voice"],
                         f"Own-device voice (T3): {what}",
                         [f"Scored: {n['bonafide']} genuine / {n['attack']} AI clips. Gated as no speech (not scored, "
                          f"as deployed): {gated['bonafide']} genuine / {gated['attack']} AI.",
                          "AASIST rungs: run eval/voice/score_aasist.py on the frozen set (commands printed by this script)."])
        freeze_voice_set(gen + att)


def freeze_voice_set(folders):
    out = FREEZE
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "label", "attack_type", "device", "speaker_id"])
        for folder in folders:
            for p in files(folder, False):
                (out / folder).mkdir(exist_ok=True)
                shutil.copy2(p, out / folder / p.name)
                genuine = folder.startswith("bonafide")
                w.writerow([f"{folder}/{p.name}", "bonafide" if genuine else "attack", "" if genuine else folder, "glasses", ""])
    print(f"froze voice set -> {out}")
    return out


# ------------------------------------------------------------------ face
def face_scores(p):
    img = cv2.imread(str(p))
    heur = analyze_facial_liveness(str(p))["face_liveness_score"]
    feats = face_features(img)
    lr_meta = scorefile.read(DEV["face"][1])["meta"]
    learned = None
    if feats is not None:
        z = (np.log(np.maximum(np.array(feats[:3], dtype=float), 1e-12)) - lr_meta["mu"]) / np.array(lr_meta["sd"])
        learned = float(np.r_[1.0, z] @ np.array(lr_meta["weights"]))
    cnn = face_model.assess(img) if face_model.available() else {"face_found": False}
    return heur, learned, (cnn["logit"] if cnn.get("face_found") else None), cnn.get("face_liveness_score")


def score_face():
    methods = frozen_dev_methods(DEV["face"])
    names = {"heur": "Face heuristic", "lr": "Face heuristic, learned weights",
             "cnn": "Face CNN fine-tuned (EfficientNet-B0, FF++)"}
    cache = {}
    for name, (gen, att, what) in FACE_COMPARISONS.items():
        rows, nofound = defaultdict(list), Counter()
        for folders, label in ((gen, "bonafide"), (att, "attack")):
            for folder in folders:
                for p in files(folder, True):
                    if p not in cache:
                        cache[p] = face_scores(p)
                    heur, learned, logit, _ = cache[p]
                    base = dict(id=f"{folder}/{p.name}", label=label, subset=f"t3_{name}",
                                attack_type="" if label == "bonafide" else folder, device="glasses", speaker_id="")
                    rows[names["heur"]].append(dict(base, score=f"{heur:.6f}"))
                    if learned is not None:
                        rows[names["lr"]].append(dict(base, score=f"{learned:.6f}"))
                    if logit is None:
                        nofound[label] += 1
                    else:
                        rows[names["cnn"]].append(dict(base, score=f"{logit:.6f}"))
        write_and_report("face", name, {m: r for m, r in rows.items() if m in methods}, DEV["face"],
                         f"Own-device face (T3): {what}",
                         [f"No face found by MTCNN (CNN not evaluated, as deployed): {nofound['bonafide']} genuine / "
                          f"{nofound['attack']} attack photos. Single frames, scored with thresholds frozen on FF++ validation."])
    return cache


# ------------------------------------------------------------------ documents
def card_order():
    idx = REPO / "deliverables" / "mock_ids" / "index.csv"
    if not idx.exists():
        return {}, {}
    rows = list(csv.DictReader(open(idx, encoding="utf-8")))
    return ([r for r in rows if r["kind"] == "genuine"], [r for r in rows if r["kind"] == "tampered"])


def map_captures(captures, cards):
    """Cards were shown in index order, 2 captures each (tools/record_t3.py instructions)."""
    if not cards:
        return {p: None for p in captures}
    per = max(1, round(len(captures) / len(cards)))
    return {p: cards[min(i // per, len(cards) - 1)] for i, p in enumerate(captures)}


def score_documents():
    methods = frozen_dev_methods(DEV["document"])
    genuine_cards, tampered_cards = card_order()
    rows, failed = defaultdict(list), Counter()
    mapping = {}
    for folder, label, cards in (("doc_real", "bonafide", genuine_cards), ("doc_fake", "attack", tampered_cards)):
        caps = files(folder, True)
        mapping.update(map_captures(caps, cards))
        for p in caps:
            r = analyze_document_authenticity(str(p))
            d = r["details"]
            if "ela_std" not in d:
                failed[label] += 1
                continue
            card = mapping.get(p)
            edit = (card["edit"].split(":")[0] if card and card["edit"] else "tampered") if label == "attack" else ""
            base = dict(id=f"{folder}/{p.name}", label=label, subset="t3_mock_ids", attack_type=edit,
                        device="glasses", speaker_id="")
            rows["Document heuristic (ELA)"].append(dict(base, score=f"{r['doc_authenticity_score']:.6f}"))
            rows["Document heuristic, learned weights"].append(
                dict(base, score=f"{document_model.model_score(d['ela_std'], d['ela_mean']):.6f}"))
    write_and_report("document", "mock_ids", {m: r for m, r in rows.items() if m in methods}, DEV["document"],
                     "Own-device documents (T3): mock SPECIMEN IDs through the glasses' camera",
                     [f"Captures that could not be analysed: {failed['bonafide']} genuine / {failed['attack']} tampered.",
                      "Edit types (attack_type) come from deliverables/mock_ids/index.csv, assuming cards were shown in "
                      "file-name order, 2 cycles each. Document CNN rung: GPU venv (command printed below)."])
    return mapping


# ------------------------------------------------------------------ face-to-ID (slow)
def face_id_similarity(a, b):
    from deepface import DeepFace
    try:
        res = DeepFace.verify(img1_path=str(a), img2_path=str(b), detector_backend="mtcnn",
                              model_name="Facenet", enforce_detection=False)
        return max(0.0, min(1.0, 1.0 - res.get("distance", 1.0) / 0.8))
    except Exception:
        return None


def score_face_id(mapping, live_order):
    live = files("face_live", True)
    if not live or not mapping:
        print("face-to-ID: need face_live photos and mapped mock-ID captures")
        return []
    half = len(live) // 2
    who = {p: (live_order[0] if i < half else live_order[1]) for i, p in enumerate(live)}
    pairs, rows = [], []
    for card_cap, card in mapping.items():
        if card is None:
            continue
        portrait = card["edit"].split(":")[1] if card["edit"].startswith("photo_swap") else card["person"]
        for lp in live:
            sim = face_id_similarity(lp, card_cap)
            genuine = who[lp] == portrait
            pairs.append(dict(live=lp, card=card_cap, card_row=card, person=who[lp], genuine=genuine, sim=sim))
            if sim is not None:
                rows.append(dict(id=f"{lp.name}|{card_cap.name}", label="bonafide" if genuine else "attack",
                                 score=f"{sim:.6f}", subset="t3_face_id", attack_type="" if genuine else "impostor",
                                 device="glasses", speaker_id=""))
    SCORES.mkdir(parents=True, exist_ok=True)
    out = SCORES / "face_id_deepface-facenet-mtcnn__t3.csv"
    scorefile.write(out, rows, dict(module="face_id", method="DeepFace Facenet + mtcnn", dataset="t3_face_id"))
    s = scorefile.read(out)
    import metrics
    b, a = s["scores"][s["is_bona"]], s["scores"][~s["is_bona"]]
    eer, _ = metrics.eer(b, a)
    apcer, bpcer = metrics.rates_at(b, a, 0.312)
    md = RESULTS / "t3_face_id.md"
    md.write_text(
        "# Own-device face-to-ID (T3): live faces vs mock IDs through the glasses\n\n"
        f"Pairs: {len(b)} genuine / {len(a)} impostor ({sum(p['sim'] is None for p in pairs)} failed). "
        f"EER {100 * eer:.2f}%. At the deployed threshold (similarity 0.312, from LFW): "
        f"false matches {100 * apcer:.2f}%, false non-matches {100 * bpcer:.2f}%.\n", encoding="utf-8")
    print(f"wrote {md}")
    return pairs


# ------------------------------------------------------------------ fusion
def verdict_table(title, groups):
    lines = [f"## {title}", "", "| Interactions | n | " + " | ".join(V) + " |", "|---|---|" + "---|" * len(V)]
    for name, verdicts in groups.items():
        c = Counter(verdicts)
        lines.append(f"| {name} | {len(verdicts)} | " + " | ".join(str(c[v]) for v in V) + " |")
    return lines


V = [scoring.TRUSTED, scoring.SECONDARY, scoring.HIGH_RISK, scoring.INSUFFICIENT]


def score_fusion(face_cache, pairs):
    lines = ["# Own-device fusion (T3): verdicts on recorded interactions", "",
             "Each recording cycle (voice clip + the photo taken right after it) is one interaction, fused with the "
             "deployed rules (utils/scoring.py). Attacks should rarely reach Trusted.", ""]
    for gen_v, gen_f, att_v, att_f in (("bonafide_call", "face_call_real", "attack_tts", "face_call_fake"),):
        groups = {}
        for v_folder, f_folder, name in ((gen_v, gen_f, "genuine video calls"), (att_v, att_f, "deepfake + AI voice")):
            verdicts = []
            for vp, fp in zip(files(v_folder, False), files(f_folder, True)):
                x, sr = sf.read(str(vp), dtype="float64")
                voice = voice_model.assess(*voice_features(x, sr), rms=float(np.sqrt(np.mean(x ** 2))))["voice_liveness_score"]
                face = (face_cache.get(fp) or face_scores(fp))[3]
                res = scoring.fuse_multi_modal_scores(voice_liveness_score=voice, face_liveness_score=face,
                                                      scenario="video_call")
                verdicts.append(res["verdict"])
            groups[name] = verdicts
        lines += verdict_table("Video call", groups)
    if pairs:
        groups = defaultdict(list)
        for pr in pairs:
            if pr["sim"] is None:
                continue
            doc = analyze_document_authenticity(str(pr["card"]))["details"]
            doc_score = document_model.assess(doc["ela_std"], doc["ela_mean"])["doc_authenticity_score"] if "ela_std" in doc else None
            from routes.face import _aligned
            res = scoring.fuse_multi_modal_scores(doc_authenticity_score=doc_score, face_id_match_score=_aligned(pr["sim"]),
                                                  scenario="in_person")
            tampered = pr["card_row"]["kind"] == "tampered"
            key = ("own genuine card" if pr["genuine"] and not tampered else
                   "tampered card (text edited)" if tampered and pr["card_row"]["edit"].startswith("text") else
                   "tampered card (photo swapped)" if tampered else "someone else's genuine card")
            groups[key].append(res["verdict"])
        lines += [""] + verdict_table("In person (ID card + face-to-ID)", groups)
    md = RESULTS / "t3_fusion.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {md}")


def main():
    global REC, SCORES, RESULTS, FREEZE
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--face-id", action="store_true", help="also run face-to-ID and in-person fusion (slow)")
    p.add_argument("--live-order", default="jeevant,yuvansh", help="who sat in front of the glasses first in step D")
    p.add_argument("--rec", default=str(REC), help="recordings folder (default: backend/debug_recordings)")
    p.add_argument("--scores", default=str(SCORES))
    p.add_argument("--results", default=str(RESULTS))
    p.add_argument("--freeze", default=str(FREEZE), help="where to copy the frozen voice set (+ labels.csv)")
    args = p.parse_args()
    REC, SCORES, RESULTS, FREEZE = Path(args.rec), Path(args.scores), Path(args.results), Path(args.freeze)
    RESULTS.mkdir(parents=True, exist_ok=True)
    score_voice()
    cache = score_face()
    mapping = score_documents()
    pairs = score_face_id(mapping, args.live_order.split(",")) if args.face_id else []
    score_fusion(cache, pairs)
    t3 = FREEZE
    print("\nGPU venv, after the session (AASIST rungs on the frozen voice set; method names match the dev files):")
    for tag, weights, method in (
            ("pretrained", None, "AASIST-L pretrained"),
            ("ft_both", r"..\aasist\runs\aasist-l_ft_both\final.pth", "AASIST-L fine-tuned (RawBoost+channel)"),
            ("scratch_both", r"..\aasist\runs\aasist-l_scratch_both\final.pth", "AASIST-L from scratch (RawBoost+channel)")):
        w = f' --weights "{weights}"' if weights else ""
        print(f'  ..\\aasist\\.venv\\Scripts\\python.exe eval/voice/score_aasist.py --dataset folder --root "{t3}"{w} '
              f'--method-name "{method}" --out eval/scores/t3/voice_aasist-l_{tag}__t3_laptop_call.csv')


if __name__ == "__main__":
    main()
