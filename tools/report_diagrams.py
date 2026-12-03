"""Design diagrams and the Gantt chart for the final report (matplotlib, so they can be checked as images).

    python tools/report_diagrams.py [out_dir]     (default: deliverables/report_latex/figures)

Status colours match the report's legend: green = built & verified, orange = being built /
integration pending, grey dashed = future work. Status as of 4 Dec 2026 — update STATUS-dependent
colours here when something changes, then rerun.
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "deliverables" / "report_latex" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
                     "savefig.dpi": 220, "savefig.bbox": "tight"})

STYLE = {
    "built": dict(fc="#e6f4ea", ec="#2e7d32", ls="-"),
    "wip": dict(fc="#fff1e0", ec="#e65100", ls="-"),
    "future": dict(fc="#f2f2f2", ec="#8a8a8a", ls="--"),
    "plain": dict(fc="white", ec="#444444", ls="-"),
    "tier": dict(fc="#fafafa", ec="#9e9e9e", ls="-"),
    "store": dict(fc="#e8eaf6", ec="#3949ab", ls="-"),
    "decision": dict(fc="#fffde7", ec="#9e7700", ls="-"),
}


def box(ax, x, y, w, h, text, kind="plain", fs=8.5, bold=False, round_=0.06, zorder=2):
    s = STYLE[kind]
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=f"round,pad=0.02,rounding_size={round_}",
                                fc=s["fc"], ec=s["ec"], ls=s["ls"], lw=1.2, zorder=zorder))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, zorder=zorder + 1,
            fontweight="bold" if bold else "normal", wrap=True)
    return (x, y, w, h)


def diamond(ax, x, y, w, h, text, fs=8):
    s = STYLE["decision"]
    ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)], closed=True,
                         fc=s["fc"], ec=s["ec"], lw=1.2, zorder=2))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, zorder=3)
    return (x, y, w, h)


def arrow(ax, p, q, text="", color="#555555", ls="-", fs=7.5, both=False, rad=0.0, tpos=0.5, toff=(0, 0.12),
          lw=1.3, at=None, ha="center"):
    a = FancyArrowPatch(p, q, arrowstyle="<|-|>" if both else "-|>", mutation_scale=11, color=color, lw=lw,
                        ls=ls, connectionstyle=f"arc3,rad={rad}", zorder=1, shrinkA=2, shrinkB=2)
    ax.add_patch(a)
    if text:
        mx, my = at or (p[0] + (q[0] - p[0]) * tpos + toff[0], p[1] + (q[1] - p[1]) * tpos + toff[1])
        ax.text(mx, my, text, ha=ha, va="center", fontsize=fs, zorder=4,
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def edge(b, side):
    x, y, w, h = b
    return {"l": (x - w / 2, y), "r": (x + w / 2, y), "t": (x, y + h / 2), "b": (x, y - h / 2)}[side]


def legend(ax, x, y, items=("built", "wip", "future"), fs=8):
    names = {"built": "Built & verified", "wip": "Being built / integration pending", "future": "Future work",
             "store": "Data store (no biometrics)"}
    for i, k in enumerate(items):
        s = STYLE[k]
        ax.add_patch(FancyBboxPatch((x + i * 5.2, y - 0.15), 0.5, 0.3, boxstyle="round,pad=0.01", fc=s["fc"],
                                    ec=s["ec"], ls=s["ls"], lw=1.1))
        ax.text(x + i * 5.2 + 0.65, y, names[k], va="center", fontsize=fs)


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w * 2); ax.set_ylim(0, h * 2); ax.axis("off")
    return fig, ax


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)
    print("wrote", OUT / name)


# ---- F-02 data-flow diagram -----------------------------------------------------------
def dataflow():
    fig, ax = canvas(10.6, 7.0)          # x 0..21.2, y 0..14
    tiers = ((3.3, 6.0, "EDGE: smart glasses"), (10.2, 5.6, "GATEWAY: wearer's phone"),
             (17.3, 7.4, "SERVER: analysis service"))
    for x, w, title in tiers:
        ax.add_patch(FancyBboxPatch((x - w / 2, 0.9), w, 11.9, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="#fafafa", ec="#bdbdbd", lw=1))
        ax.text(x, 12.35, title, ha="center", fontsize=10, fontweight="bold")
    sens = box(ax, 3.3, 10.8, 5.0, 1.0, "Microphone (5 s, 16 kHz) and\ncamera (640×480 JPEG)", "built")
    edge_p = box(ax, 3.3, 8.0, 5.0, 1.6, "On device: 3 voice features,\nTinyML voice score,\nimage quality check", "built")
    led = box(ax, 3.3, 2.0, 5.0, 1.1, "LED pattern (server verdict, or\non-device verdict when offline)", "built")
    app_in = box(ax, 10.2, 10.8, 4.8, 1.0, "Wearer app: scenario,\ncaller's number / link", "built")
    gw = box(ax, 10.2, 8.0, 4.8, 1.6, "/edge/cycle\n(device token; uploads\nheld in memory only)", "built")
    app_out = box(ax, 10.2, 4.6, 4.8, 1.2, "Wearer app: notification,\nvibration, history", "built")
    mods = box(ax, 15.6, 8.0, 3.6, 1.6, "4 analysis\nmodules", "built")
    risk = box(ax, 15.6, 4.6, 3.6, 1.6, "/risk-score:\nfusion → verdict\n+ action", "built")
    ti = box(ax, 19.4, 8.0, 2.8, 1.4, "Threat\nindicators", "store")
    log = box(ax, 19.4, 4.6, 2.8, 1.6, "Audit log:\nscores + verdict,\nhash-chained", "store")
    box(ax, 17.3, 2.0, 6.2, 1.0, "Security dashboard: verdicts, audit check", "built")

    arrow(ax, edge(sens, "b"), edge(edge_p, "t"), "raw audio + JPEG", at=(3.55, 9.65), ha="left", fs=8)
    arrow(ax, edge(edge_p, "r"), edge(gw, "l"), "features, score,\nJPEG(s)", at=(6.8, 8.75), fs=8)
    arrow(ax, edge(app_in, "b"), edge(gw, "t"), "session", at=(10.95, 9.6), fs=8)
    arrow(ax, edge(gw, "r"), edge(mods, "l"), "API key", at=(13.2, 8.35), fs=8)
    arrow(ax, edge(mods, "b"), edge(risk, "t"), "scores; uploads\ndeleted", at=(15.8, 6.3), ha="left", fs=8)
    arrow(ax, (12.6, 7.2), (13.8, 5.2), "scenario,\ncaller no./link", at=(12.4, 6.1), fs=8)
    arrow(ax, (19.4, 7.3), (17.4, 5.2), "match?", at=(18.8, 6.4), ha="left", fs=8)
    arrow(ax, edge(risk, "r"), edge(log, "l"), "append", at=(17.75, 4.95), fs=8)
    arrow(ax, edge(log, "b"), (19.4, 2.5), "", fs=8)
    arrow(ax, edge(risk, "l"), edge(app_out, "r"), "verdict event", at=(13.2, 4.95), fs=8)
    arrow(ax, edge(app_out, "b"), (5.8, 2.2), "verdict", at=(8.2, 3.05), fs=8, rad=-0.15)
    arrow(ax, edge(edge_p, "b"), edge(led, "t"), "server unreachable", ls="--", at=(3.5, 4.9), ha="left", fs=8)
    ax.text(10.6, 0.35, "Never stored: audio, face images, ID images, the caller's number or link.   "
            "Stored: threat indicators (fictional seed data) and verdict metadata only.", ha="center", fontsize=8.5,
            style="italic")
    legend(ax, 0.6, 13.4, ("built", "store"))
    save(fig, "fig_dataflow.png")


# ---- F-03b sequence diagram, in-person scenario ---------------------------------------
def sequence_in_person():
    fig, ax = canvas(9.6, 6.0)
    cols = [(1.2, "Employee"), (4.2, "Glasses"), (7.4, "Phone gateway\n+ wearer app"), (11.2, "Server\nmodules"),
            (14.6, "Server fusion\n+ audit log"), (17.8, "Security\ndashboard")]
    for x, t in cols:
        box(ax, x, 11.2, 2.4, 0.9, t, "plain", fs=8.5, bold=True)
        ax.plot([x, x], [10.75, 0.7], color="#9e9e9e", ls="--", lw=0.8, zorder=0)
    X = dict(zip(["emp", "gl", "gw", "mod", "fus", "dash"], [c[0] for c in cols]))
    steps = [
        ("emp", "gw", "select 'in person'", "built"),
        ("gl", "gl", "capture visitor's face (JPEG)", "built"),
        ("gl", "gl", "hold BOOT: capture ID card (JPEG)", "built"),
        ("gl", "gw", "/edge/cycle: face JPEG + id_document", "wip"),
        ("gw", "mod", "/document-check (ID) and /face-to-id-sync (face, ID), in parallel", "built"),
        ("mod", "fus", "doc_authenticity, face_id_match", "built"),
        ("fus", "fus", "required: document + face-to-ID;\nfloor; threat intel", "built"),
        ("fus", "gw", "verdict + action (e.g. keep visitor at desk)", "built"),
        ("fus", "dash", "verdict, evidence, audit entry", "built"),
        ("gw", "emp", "notification + vibration", "built"),
        ("gw", "gl", "verdict → LED pattern", "built"),
    ]
    y = 10.0
    for a, b, text, kind in steps:
        color = "#2e7d32" if kind == "built" else "#e65100"
        ls = "-" if kind == "built" else "--"
        if a == b:
            x = X[a]
            ax.annotate("", xy=(x, y - 0.35), xytext=(x, y), arrowprops=dict(arrowstyle="-|>", color=color, lw=1.2,
                        ls=ls, connectionstyle="arc,angleA=0,angleB=0,armA=28,armB=28,rad=4"))
            ax.text(x + 0.6, y - 0.17, text, fontsize=8, va="center", color="#222222")
        else:
            arrow(ax, (X[a], y), (X[b], y), text, color=color, ls=ls, toff=(0, 0.2), fs=8)
        y -= 0.85
    ax.text(10.0, 0.25, "Green solid: built & verified.  Orange dashed: being built (the glasses do not yet send "
            "the ID photo; the gateway and server path is built and tested).", ha="center", fontsize=8.3,
            style="italic")
    save(fig, "fig_sequence_in_person.png")


# ---- F-06a component diagram -------------------------------------------------------------
def components():
    fig, ax = canvas(10.6, 6.0)
    groups = [(2.9, "Firmware (ESP32-S3, C++)", 11.6, [
        ("microphone.cpp: PDM capture", "built"), ("camera.cpp: OV3660, flip fix", "built"),
        ("edge_voice.cpp: features + TinyML", "built"), ("edge_image.cpp: quality check", "built"),
        ("gateway.cpp: /edge/cycle client", "built"), ("main.cpp: cycle, LED, offline", "built")]),
        (10.6, "Gateway (Python, Termux)", 11.6, [
        ("Edge API: /edge/cycle, /edge/ping", "built"), ("App API: /app/session, status,\nhistory, /app/stream", "built"),
        ("server_client: retries, budget", "built"), ("events: verdict events,\noffline verdict", "built"),
        ("Wearer app (PWA, served here)", "built")]),
        (18.3, "Analysis service (FastAPI)", 11.6, [
        ("routes: voice, face, document,\nface-to-ID, risk, sessions", "built"),
        ("voice_model: learned weights", "built"), ("face_model: EfficientNet-B0", "built"),
        ("document_model: ELA, learned", "built"), ("scoring: verdicts, floor", "built"),
        ("threat_intel · session_log", "built"), ("API-key middleware", "built")])]
    for gx, title, top, items in groups:
        h = 0.95 * len(items) + 1.0
        ax.add_patch(FancyBboxPatch((gx - 2.6, top - h), 5.2, h, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="#fafafa", ec="#9e9e9e", lw=1))
        ax.text(gx, top - 0.35, title, ha="center", fontsize=9.5, fontweight="bold")
        for i, (t, k) in enumerate(items):
            box(ax, gx, top - 1.15 - 0.95 * i, 4.7, 0.8, t, k, fs=7.8)
    box(ax, 10.6, 2.2, 4.7, 0.9, "Security dashboard (React): verdict\nfeed, audit check, threat matches", "built",
        fs=7.8)
    arrow(ax, (5.3, 8.3), (8.2, 8.3), "Wi-Fi 2.4 GHz\nX-Device-Token", both=True, at=(6.75, 9.0), fs=7.8)
    arrow(ax, (13.0, 8.3), (15.9, 8.3), "HTTP(S)\nX-API-Key", both=True, at=(14.45, 9.0), fs=7.8)
    arrow(ax, (15.9, 3.0), (13.0, 2.3), "/sessions,\n/sessions/verify", at=(14.5, 3.3), fs=7.8)
    legend(ax, 0.6, 0.6)
    save(fig, "fig_components.png")


# ---- F-17 fusion activity diagram ----------------------------------------------------------
def fusion_activity():
    fig, ax = canvas(8.4, 8.0)
    cx = 6.4
    ax.add_patch(plt.Circle((cx, 15.3), 0.2, color="k"))
    s1 = box(ax, cx, 14.4, 7.2, 0.9, "Receive evaluated module scores (0–1, each\naligned so its frozen threshold = 0.65) + scenario")
    s2 = box(ax, cx, 12.9, 7.2, 0.9, "Threat-intel check of caller number / link\n(if given): match + severity")
    s3 = box(ax, cx, 11.4, 7.2, 0.9, "Weighted liveness over evaluated modules only\n(voice .35, face .35, ID-match .15, doc .15)")
    s4 = box(ax, cx, 9.9, 7.2, 0.9, "Risk band: <0.25 Safe · <0.65 Suspicious · else Fraud\nEscalation floor: any <0.65 → ≥ Suspicious")
    s5 = box(ax, cx, 8.6, 7.2, 0.7, "Any <0.35, or two <0.65 → Fraud;  take the worse")
    d1 = diamond(ax, cx, 7.0, 5.2, 1.5, "Required check missing,\nno failure, no threat match?")
    ins = box(ax, 13.4, 7.0, 3.8, 1.0, "INSUFFICIENT EVIDENCE\n(capture again)", "plain", bold=True, fs=8)
    s6 = box(ax, cx, 5.3, 7.2, 0.8, "Map: Safe → Trusted · Suspicious → Secondary\n· Fraud → High-risk")
    d2 = diamond(ax, cx, 3.8, 4.8, 1.3, "Trusted but risk within\n0.03 of a band edge?")
    s7 = box(ax, cx, 2.3, 7.2, 0.8, "Threat match: raise to Secondary (medium/low)\nor High-risk (high severity)")
    s8 = box(ax, cx, 0.9, 7.2, 0.8, "Return verdict + recommended action; append to\nhash-chained audit log")
    sec = box(ax, 13.4, 3.8, 3.4, 0.8, "→ NEEDS SECONDARY\nVERIFICATION", "plain", fs=8)
    for a, b in ((s1, s2), (s2, s3), (s3, s4), (s4, s5), (s5, d1), (s6, d2), (d2, s7), (s7, s8)):
        arrow(ax, edge(a, "b"), edge(b, "t"))
    arrow(ax, (cx, 15.1), edge(s1, "t"))
    arrow(ax, edge(d1, "r"), edge(ins, "l"), "yes", toff=(0, 0.25))
    arrow(ax, edge(d1, "b"), edge(s6, "t"), "no", toff=(0.35, 0))
    arrow(ax, edge(d2, "r"), edge(sec, "l"), "yes", toff=(0, 0.25))
    ax.text(cx + 0.35, 3.0, "no", fontsize=7.5)
    arrow(ax, edge(sec, "b"), (cx + 3.6, 2.45), "", rad=-0.2)
    ax.text(0.3, 0.2, "Implemented in backend/utils/scoring.py; module calibration on development data and learned "
            "fusion weights are being added (P-07).", fontsize=7.8, style="italic")
    save(fig, "fig_fusion_activity.png")


# ---- F-16 Gantt chart (actual timeline, status as of 4 Dec 2026) --------------------------
def gantt():
    months = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    # (activity, start week, end week inclusive, status); weeks numbered 1..24 (4 per month), w1 = days 1–7
    W = lambda m, w: months.index(m) * 4 + w  # noqa: E731
    rows = [
        ("Problem identification and planning", W("Jul", 1), W("Jul", 2), "done"),
        ("Literature review and technology analysis", W("Jul", 3), W("Aug", 2), "done"),
        ("Architecture and communication design", W("Aug", 1), W("Aug", 2), "done"),
        ("Firmware: voice capture and upload (ESP32-S3)", W("Aug", 2), W("Aug", 3), "done"),
        ("Mid-semester evaluation", W("Aug", 4), W("Aug", 4), "done"),
        ("Evaluation protocol; voice benchmark baselines", W("Oct", 4), W("Nov", 1), "done"),
        ("Voice: fine-tuning, training from scratch, ablations", W("Nov", 1), W("Nov", 3), "done"),
        ("Problem statement revision; threat model", W("Nov", 3), W("Nov", 3), "done"),
        ("Camera firmware; first own-device recordings", W("Nov", 3), W("Nov", 3), "done"),
        ("Face-to-ID evaluation and detector fix", W("Nov", 3), W("Nov", 4), "done"),
        ("Server: verdicts, threat intel, audit chain, API key", W("Nov", 4), W("Nov", 4), "done"),
        ("Face and document modules (FF++, SIDTD)", W("Nov", 4), W("Nov", 4), "done"),
        ("Edge TinyML firmware; phone gateway; wearer app", W("Nov", 4), W("Nov", 4), "done"),
        ("Enclosure: 3D-printed glasses, pod, battery (outsourced)", W("Nov", 4), W("Nov", 4), "done"),
        ("Own-device test sets (video call, media, mock IDs)", W("Nov", 4), W("Dec", 1), "done"),
        ("Retraining on 2026 avatar and real videos", W("Dec", 1), W("Dec", 1), "done"),
        ("Security dashboard", W("Dec", 1), W("Dec", 1), "done"),
        ("Integration on hardware; scenario and latency tests", W("Dec", 1), W("Dec", 1), "done"),
        ("Report, poster, presentation; patent disclosure", W("Nov", 4), W("Dec", 1), "wip"),
        ("Demo video; final evaluation (5 Dec)", W("Dec", 1), W("Dec", 1), "todo"),
    ]
    colors = {"done": "#43a047", "wip": "#fbc02d", "todo": "#cfcfcf"}
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    n = len(rows)
    for i, (name, s, e, st) in enumerate(rows):
        y = n - i
        ax.barh(y, e - s + 1, left=s - 0.5, height=0.62, color=colors[st], edgecolor="#555555", lw=0.6)
    ax.set_yticks(range(n, 0, -1)); ax.set_yticklabels([r[0] for r in rows], fontsize=8.6)
    ax.set_xlim(0.5, 24.5); ax.set_ylim(0.3, n + 0.9)
    ax.set_xticks(range(1, 25)); ax.set_xticklabels([str((i - 1) % 4 + 1) for i in range(1, 25)], fontsize=7.5)
    for m in range(6):
        ax.axvline(m * 4 + 0.5, color="#888888", lw=0.8)
        ax.text(m * 4 + 2.5, n + 0.55, months[m] + " 2026", ha="center", fontsize=9, fontweight="bold")
    ax.axvline(W("Dec", 1) + 0.1, color="#c62828", lw=1.2, ls="--")
    ax.text(W("Dec", 1) + 0.25, n + 0.15, "4 Dec", color="#c62828", fontsize=7.5, ha="left")
    ax.grid(axis="x", alpha=0.25)
    ax.set_xlabel("Week of month")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(fc=colors[k], ec="#555555", label=l) for k, l in
                       (("done", "Completed"), ("wip", "In progress"), ("todo", "Planned"))],
              loc="lower left", fontsize=8.5, frameon=False)
    save(fig, "fig_gantt_actual.png")


if __name__ == "__main__":
    dataflow()
    sequence_in_person()
    components()
    fusion_activity()
    gantt()
