"""How much do the fusion weights matter? Re-fuse held-out video-call segments with other voice:face splits.

    backend\\.venv\\Scripts\\python.exe eval/fusion_weight_sensitivity.py

Sensitivity check only: the deployed weights are not changed or chosen from this, and nothing is fit.
Uses the adapted model set (the demo configuration) through the backend code path, on the same held-out
segments as training/adapt/check_deployed.py. Writes eval/results/fusion_weights.md.
"""
import os
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
os.environ["FDS_MODEL_SET"] = "adapted"
sys.path.insert(0, str(REPO / "training" / "adapt"))
sys.path.insert(0, str(REPO / "backend"))
import check_deployed  # noqa: E402
from utils import scoring  # noqa: E402

res = check_deployed.run_one("adapted")
segs = []
for tset, pref, lab in (("media", "real", "genuine"), ("media", "fake", "AI avatar"), ("media_call", "call", "genuine")):
    ids = sorted({k.split("|")[1] for k in list(res["voice"]) + list(res["face_s"])
                  if k.startswith(tset + "|") and k.split("|")[1].startswith(pref)})
    for i in ids:
        v = res["voice"].get(f"{tset}|{i}", (None, None))[1]
        f = res["face_s"].get(f"{tset}|{i}", (None, None))[1]
        segs.append((lab, v, f))

base = dict(scoring.MODALITY_WEIGHTS)
V = (scoring.TRUSTED, scoring.SECONDARY, scoring.HIGH_RISK, scoring.INSUFFICIENT)


def verdicts(wv, wf):
    scoring.MODALITY_WEIGHTS.update(voice_liveness=wv, face_liveness=wf)
    out = [scoring.fuse_multi_modal_scores(voice_liveness_score=v, face_liveness_score=f, scenario="video_call")["verdict"]
           for _, v, f in segs]
    scoring.MODALITY_WEIGHTS.update(base)
    return out


def tally(out, lab):
    c = Counter(o for o, (l, _, _) in zip(out, segs) if l == lab)
    return "/".join(str(c[k]) for k in V)


ref = verdicts(0.35, 0.35)
both = sum(1 for _, v, f in segs if v is not None and f is not None)
free = sum(1 for _, v, f in segs if v is not None and f is not None and v >= 0.65 and f >= 0.65)
lines = ["# Fusion weight sensitivity (video call)", "",
         "Held-out 5-s segments (original media videos and the screen-recorded real call), adapted models, fused as "
         "the server does, with the voice share of the voice + face weight varied. The deployed split is 50:50 "
         "(0.35 / 0.35). Verdict counts: Trusted / Needs secondary / High-risk / Insufficient evidence. A sensitivity "
         "check only: the deployed weights were not changed or chosen from it.", "",
         f"Segments: {len(segs)} (both checks scored: {both}).", "",
         "| Voice share | Verdicts changed vs 50:50 | Genuine T/S/H/I | AI avatar T/S/H/I |", "|---|---|---|---|"]
for share in (0.3, 0.4, 0.5, 0.6, 0.7):
    out = verdicts(share, 1 - share)
    changed = sum(a != b for a, b in zip(out, ref))
    lines.append(f"| {share:.0%} | {changed}/{len(segs)} | {tally(out, 'genuine')} | {tally(out, 'AI avatar')} |")
lines += ["", f"Segments where both checks pass (the only ones the weights can affect; the escalation floor decides the "
              f"rest): {free}/{len(segs)}."]
out_file = REPO / "eval" / "results" / "fusion_weights.md"
out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
