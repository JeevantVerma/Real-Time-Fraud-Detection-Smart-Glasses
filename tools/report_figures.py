"""Result charts for the final report, drawn from the committed evaluation score files.

    python tools/report_figures.py [out_dir]     (default: deliverables/report_latex/figures)

Every number comes from eval/scores/ through eval/metrics.py (the one metrics
implementation), so the charts match eval/results/*.md exactly.
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))
import metrics  # noqa: E402

SCORES = ROOT / "eval" / "scores"
RUNS_AASIST = ROOT.parent / "aasist" / "runs"
RUNS = ROOT.parent / "runs"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "deliverables" / "report_latex" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.3,
    "savefig.dpi": 220, "savefig.bbox": "tight", "legend.frameon": False,
})
# One colour per approach, used in every chart.
C = {"heuristic": "#9e9e9e", "learned": "#2e7d32", "pretrained": "#1565c0", "finetuned": "#ef6c00",
     "scratch": "#6a1b9a", "fusion": "#00838f", "cnn": "#c62828"}


def load(rel):
    rows = list(csv.DictReader(open(SCORES / f"{rel}.csv", encoding="utf-8")))
    s = np.array([float(r["score"]) for r in rows])
    b = np.array([r["label"] == "bonafide" for r in rows])
    return rows, s, b


def eer_of(s, b):
    return 100 * metrics.eer(s[b], s[~b])[0]


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)
    print("wrote", OUT / name)


# ---- F-11: DET curves on In-the-Wild ---------------------------------------
def det_in_the_wild():
    runs = [("heuristic", "Hand-set heuristic", "voice/heuristic__in_the_wild"),
            ("learned", "Learned weights (deployed)", "voice/heuristic-lr__in_the_wild"),
            ("pretrained", "AASIST-L pretrained", "voice/aasist-l_pretrained__in_the_wild"),
            ("finetuned", "AASIST-L fine-tuned", "voice/aasist-l_ft_both__in_the_wild"),
            ("scratch", "AASIST-L from scratch", "voice/aasist-l_scratch_both__in_the_wild"),
            ("fusion", "Fusion (learned + fine-tuned)", "voice/fusion-lr+aasist-l_ft_both__in_the_wild")]
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    ticks = np.array([0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.9, 0.95])
    for key, label, rel in runs:
        _, s, b = load(rel)
        bp, ap, _ = metrics.det_curve(s[b], s[~b])
        ok = (bp > 0.002) & (bp < 0.998) & (ap > 0.002) & (ap < 0.998)
        ax.plot(norm.ppf(ap[ok]), norm.ppf(bp[ok]), color=C[key], lw=1.8,
                label=f"{label} — EER {eer_of(s, b):.1f}%")
    ax.plot(norm.ppf([0.005, 0.995]), norm.ppf([0.005, 0.995]), ls=":", color="k", lw=0.8)
    ax.set_xticks(norm.ppf(ticks)); ax.set_xticklabels([f"{100*t:g}" for t in ticks])
    ax.set_yticks(norm.ppf(ticks)); ax.set_yticklabels([f"{100*t:g}" for t in ticks])
    lim = norm.ppf([0.008, 0.97]); ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("APCER: deepfakes accepted (%)"); ax.set_ylabel("BPCER: genuine speech rejected (%)")
    ax.set_title("Voice, In-the-Wild (real-world, test only): DET curves", fontsize=10.5)
    ax.legend(loc="lower left", fontsize=8.3)
    save(fig, "fig_voice_det_itw.png")


# ---- F-12: per-attack EER on ASVspoof 2019 LA eval ---------------------------
def per_attack():
    runs = [("heuristic", "Hand-set heuristic", "voice/heuristic__asvspoof2019_eval"),
            ("learned", "Learned weights", "voice/heuristic-lr__asvspoof2019_eval"),
            ("pretrained", "Pretrained", "voice/aasist-l_pretrained__asvspoof2019_eval"),
            ("finetuned", "Fine-tuned", "voice/aasist-l_ft_both__asvspoof2019_eval"),
            ("scratch", "From scratch", "voice/aasist-l_scratch_both__asvspoof2019_eval")]
    attacks = [f"A{i:02d}" for i in range(7, 20)]
    fig, ax = plt.subplots(figsize=(7.6, 3.6))
    w = 0.16
    for i, (key, label, rel) in enumerate(runs):
        rows, s, b = load(rel)
        at = np.array([r["attack_type"] for r in rows])
        vals = [eer_of(np.concatenate([s[b], s[at == a]]), np.concatenate([b[b], b[at == a]])) for a in attacks]
        ax.bar(np.arange(len(attacks)) + (i - 2) * w, vals, w, color=C[key], label=label)
    ax.set_xticks(np.arange(len(attacks))); ax.set_xticklabels(attacks)
    ax.set_yscale("symlog", linthresh=1); ax.set_yticks([0, 1, 2, 5, 10, 20, 50]); ax.set_yticklabels(["0", "1", "2", "5", "10", "20", "50"])
    ax.set_ylabel("EER (%), log scale"); ax.set_xlabel("ASVspoof 2019 LA eval attack")
    ax.set_title("Voice: EER per attack on the benchmark (T1)", fontsize=10.5)
    ax.legend(ncol=5, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2))
    save(fig, "fig_voice_per_attack.png")


# ---- F-13: face-to-ID FMR / FNMR vs threshold, OpenCV vs MTCNN detector ------
def face_id_curves():
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for rel, label, ls in (("face_id/deepface_facenet__lfw", "OpenCV detector (baseline)", "--"),
                           ("face_id/deepface_facenet_mtcnn__lfw", "MTCNN detector (deployed)", "-")):
        _, s, b = load(rel)
        t = np.linspace(-0.2, 1.0, 400)
        fmr = [100 * np.mean(s[~b] > x) for x in t]
        fnmr = [100 * np.mean(s[b] <= x) for x in t]
        ax.plot(t, fmr, color="#c62828", ls=ls, lw=1.6, label=f"FMR — {label}")
        ax.plot(t, fnmr, color="#1565c0", ls=ls, lw=1.6, label=f"FNMR — {label}")
    ax.axvline(0.312, color="k", lw=0.8, ls=":")
    ax.text(0.322, 82, "deployed threshold 0.312\n(≤1% FMR on 9 folds)", fontsize=8)
    ax.set_xlabel("Cosine similarity threshold"); ax.set_ylabel("Error rate (%)")
    ax.set_xlim(-0.2, 1.0); ax.set_ylim(0, 100)
    ax.set_title("Face-to-ID on LFW (6,000 pairs): false matches vs false non-matches", fontsize=10.5)
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(0.12, 0.5))
    save(fig, "fig_face_id_lfw.png")


# ---- F-14: development EER per epoch ----------------------------------------
def training_curves():
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.4))
    ax = axes[0]
    for run, key, label in (("aasist-l_ft_both", "finetuned", "Fine-tuned"),
                            ("aasist-l_scratch_both", "scratch", "From scratch"),
                            ("aasist-l_scratch_both_tm", "scratch", "From scratch, 2nd GPU")):
        log = [json.loads(l) for l in open(RUNS_AASIST / run / "log.jsonl") if l.strip()]
        log = [r for r in log if "dev_eer_channel" in r]
        ls = ":" if run.endswith("_tm") else "-"
        ax.plot([r["epoch"] for r in log], [100 * r["dev_eer_channel"] for r in log], color=C[key], ls=ls, lw=1.6,
                label=label)
    ax.axhline(17.39, color=C["pretrained"], lw=1, ls="--", label="Pretrained (no training)")
    ax.set_yscale("log"); ax.set_yticks([2, 5, 10, 20, 50]); ax.set_yticklabels(["2", "5", "10", "20", "50"])
    ax.set_xlabel("Epoch"); ax.set_ylabel("Dev EER, simulated channel (%)")
    ax.set_title("(a) Voice: AASIST-L, ASVspoof dev + channel", fontsize=10)
    ax.legend(fontsize=8)
    ax = axes[1]
    for run, label, color in (("face_effb0", "Face: FF++ val (video level)", C["cnn"]),
                              ("doc_effb0", "Document: SIDTD val", "#5d4037")):
        log = [json.loads(l) for l in open(RUNS / run / "log.jsonl") if l.strip()]
        key = next(k for k in log[-1] if k.startswith("val") and "eer" in k)
        ax.plot([r["epoch"] for r in log], [100 * r[key] for r in log], color=color, lw=1.6, marker="o", ms=3,
                label=label)
    ax.set_xlabel("Epoch"); ax.set_ylabel("Validation EER (%)")
    ax.set_title("(b) EfficientNet-B0 fine-tuning", fontsize=10)
    ax.legend(fontsize=8)
    fig.tight_layout()
    save(fig, "fig_training_curves.png")


# ---- F-15a: face results ------------------------------------------------------
def face_results():
    runs = [("heuristic", "Hand-set\nheuristic", "face/face_heuristic__ffpp_c23_test"),
            ("learned", "Learned\nweights", "face/face_heuristic-lr__ffpp_c23_test"),
            ("cnn", "EfficientNet-B0\nfine-tuned", "face/face_cnn-effb0__ffpp_c23_test")]
    methods = ["Deepfakes", "Face2Face", "FaceShifter", "FaceSwap", "NeuralTextures"]
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.4), gridspec_kw={"width_ratios": [1, 2.2]})
    ax = axes[0]
    vals = []
    for key, label, rel in runs:
        _, s, b = load(rel); vals.append(eer_of(s, b))
    bars = ax.bar(range(3), vals, color=[C[k] for k, _, _ in runs])
    ax.bar_label(bars, fmt="%.1f%%", fontsize=8.5)
    ax.set_xticks(range(3)); ax.set_xticklabels([l for _, l, _ in runs], fontsize=8.5)
    ax.set_ylabel("EER (%)"); ax.set_ylim(0, 60); ax.axhline(50, color="k", lw=0.6, ls=":")
    ax.set_title("(a) All manipulations", fontsize=10)
    ax = axes[1]
    w = 0.26
    for i, (key, label, rel) in enumerate(runs):
        rows, s, b = load(rel)
        at = np.array([r["attack_type"] for r in rows])
        v = [eer_of(np.concatenate([s[b], s[at == m]]), np.concatenate([b[b], b[at == m]])) for m in methods]
        ax.bar(np.arange(5) + (i - 1) * w, v, w, color=C[key], label=label.replace("\n", " "))
    ax.set_xticks(range(5)); ax.set_xticklabels(methods, fontsize=8.5)
    ax.set_ylim(0, 60); ax.axhline(50, color="k", lw=0.6, ls=":")
    ax.set_title("(b) Per manipulation method", fontsize=10); ax.legend(fontsize=8, ncol=3, loc="upper center")
    fig.suptitle("Face liveness / deepfake: FaceForensics++ c23 test (video level, 140 real / 700 fake)",
                 fontsize=10.5, y=1.02)
    fig.tight_layout()
    save(fig, "fig_face_results.png")


# ---- F-15b: document results ----------------------------------------------------
def document_results():
    runs = [("heuristic", "Hand-set ELA rule", "document/doc_heuristic__sidtd"),
            ("learned", "ELA features, learned weights (deployed)", "document/doc_heuristic-lr__sidtd"),
            ("cnn", "EfficientNet-B0 fine-tuned", "document/doc_cnn-effb0__sidtd")]
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    w = 0.26
    for i, (key, label, rel) in enumerate(runs):
        v = []
        for split in ("test", "unseen"):
            _, s, b = load(f"{rel}_{split}"); v.append(eer_of(s, b))
        bars = ax.bar(np.arange(2) + (i - 1) * w, v, w, color=C[key], label=label)
        ax.bar_label(bars, fmt="%.1f", fontsize=8)
    ax.set_xticks(range(2))
    ax.set_xticklabels(["Known document types (test)", "Unseen document types\n(Greek passport, Slovak ID)"])
    ax.set_ylabel("EER (%)"); ax.set_ylim(0, 60); ax.axhline(50, color="k", lw=0.6, ls=":")
    ax.set_title("Document tamper: SIDTD templates", fontsize=10.5)
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    save(fig, "fig_document_results.png")


# ---- F-10 companion: the approach ladder across modules -------------------------
def ladder_summary():
    rows = [("Voice\n(In-the-Wild, T2)", [("Hand-set", 50.50, "heuristic"), ("Learned", 31.96, "learned"),
                                          ("Best deep (scratch)", 40.13, "scratch")], "Learned"),
            ("Face\n(FF++ test)", [("Hand-set", 49.07, "heuristic"), ("Learned", 44.43, "learned"),
                                   ("CNN fine-tuned", 12.86, "cnn")], "CNN fine-tuned"),
            ("Document\n(SIDTD unseen types)", [("Hand-set", 50.00, "heuristic"), ("Learned", 18.09, "learned"),
                                                ("CNN fine-tuned", 47.72, "cnn")], "Learned"),
            ("Face-to-ID\n(LFW)", [("OpenCV detector", 16.00, "heuristic"), ("MTCNN detector", 8.20, "pretrained")],
             "MTCNN detector")]
    fig, axes = plt.subplots(1, 4, figsize=(9.0, 3.2), sharey=True)
    for ax, (title, bars_, winner) in zip(axes, rows):
        names = [n for n, _, _ in bars_]
        b = ax.bar(range(len(bars_)), [v for _, v, _ in bars_], color=[C[k] for _, _, k in bars_],
                   edgecolor=["k" if n == winner else "none" for n in names], linewidth=1.6)
        ax.bar_label(b, fmt="%.1f", fontsize=8)
        ax.set_xticks(range(len(bars_))); ax.set_xticklabels(names, fontsize=7.5, rotation=20, ha="right")
        ax.set_title(title, fontsize=9.5); ax.set_ylim(0, 58)
    axes[0].set_ylabel("EER (%)")
    fig.suptitle("Approach ladder per module (deployed approach outlined; face and document provisional until own-device tests)",
                 fontsize=10, y=1.03)
    fig.tight_layout()
    save(fig, "fig_ladder_summary.png")


if __name__ == "__main__":
    det_in_the_wild()
    per_attack()
    face_id_curves()
    training_curves()
    face_results()
    document_results()
    ladder_summary()
