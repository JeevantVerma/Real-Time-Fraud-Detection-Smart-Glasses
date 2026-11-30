"""Figure for the report: the hash-chained audit log detecting an edited entry (real code, throwaway DB).

    python tools/report_audit_demo.py [out_dir]

Logs four fused verdicts into a temporary SQLite file with backend/utils/session_log.py,
verifies the chain, changes one stored verdict the way an insider with database access
might, verifies again, and renders the transcript as an image. The real session log
(backend/session_log.db) is never touched.
"""

import sqlite3
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from utils import scoring, session_log  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "deliverables" / "report_latex" / "figures"
lines = []


def say(text=""):
    print(text)
    lines.append(text)


with tempfile.TemporaryDirectory() as tmp:
    session_log.DB_PATH = Path(tmp) / "demo_session_log.db"
    cases = [dict(voice_liveness_score=0.91, face_liveness_score=0.88, scenario="video_call"),
             dict(voice_liveness_score=0.18, face_liveness_score=0.93, scenario="video_call"),
             dict(voice_liveness_score=0.84, scenario="voice_call", threat_intel={"matched": True, "threat_score": 1.0,
                                                                               "matches": [{"id": "ti-001"}]}),
             dict(doc_authenticity_score=0.92, face_id_match_score=0.05, scenario="in_person")]
    say("$ # four fused verdicts appended to the audit log")
    for c in cases:
        res = scoring.fuse_multi_modal_scores(**c)
        session_log.log_session(res)
        say(f"  {c['scenario']:<11} -> {res['verdict']}")
    head = session_log.head()
    say("")
    say("$ GET /sessions/verify")
    say(f"  {session_log.verify_chain()}")
    say("")
    say("$ # an insider edits entry 2 directly in the database: HIGH_RISK -> TRUSTED")
    conn = sqlite3.connect(session_log.DB_PATH)
    ids = [r[0] for r in conn.execute("SELECT id FROM sessions ORDER BY id")]
    conn.execute("UPDATE sessions SET verdict = 'TRUSTED', risk_level = 'SAFE' WHERE id = ?", (ids[1],))
    conn.commit()
    conn.close()
    say("$ GET /sessions/verify")
    say(f"  {session_log.verify_chain()}")
    say("")
    say(f"  chain head before the edit: {str(head)[:72]}...")

fig, ax = plt.subplots(figsize=(8.6, 0.23 * len(lines) + 0.4))
ax.axis("off")
fig.patch.set_facecolor("#1e1e1e")
ax.text(0.01, 0.98, "\n".join(lines), family="monospace", fontsize=8.6, color="#e0e0e0", va="top", ha="left",
        transform=ax.transAxes)
OUT.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT / "fig_audit_verify.png", dpi=220, bbox_inches="tight", facecolor=fig.get_facecolor())
print("wrote", OUT / "fig_audit_verify.png")
