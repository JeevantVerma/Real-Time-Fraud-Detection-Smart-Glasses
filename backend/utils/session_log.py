"""Tamper-evident log of fused verdicts — analytics source and audit trail.

Stores only verdict metadata (scores, levels, which checks ran, IDs of matched
threat indicators) — never raw audio, images, documents, or the caller's number or
link. That keeps it outside the fresh-analysis / no-stored-reference rule
(see CLAUDE.md).

Each record carries entry_hash = SHA-256(prev_hash + canonical JSON of the record),
chained to the previous record (the first uses 64 zeros), so editing or deleting a
past record is detectable with verify_chain(). Honest limit: someone with write
access could rebuild the whole chain, so the latest hash (head()) should also be
kept outside this database. Records written before the chain existed have NULL
hashes and are skipped.
"""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "session_log.db"
GENESIS = "0" * 64

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc TEXT NOT NULL,
    fraud_risk_score REAL,
    liveness_index REAL,
    risk_level TEXT,
    recommendation TEXT,
    borderline INTEGER,
    escalated INTEGER,
    evaluated_modalities TEXT,
    unchecked_modalities TEXT,
    modality_scores TEXT
);
"""
# Added after the first version; migrated in place with ALTER TABLE.
_NEW_COLUMNS = {
    "scenario": "TEXT",
    "verdict": "TEXT",
    "threat_matches": "TEXT",
    "prev_hash": "TEXT",
    "entry_hash": "TEXT",
}
# Fields covered by the hash, in a fixed order.
_HASHED = ("timestamp_utc", "fraud_risk_score", "liveness_index", "risk_level", "recommendation", "borderline",
           "escalated", "evaluated_modalities", "unchecked_modalities", "modality_scores", "scenario", "verdict",
           "threat_matches")


@contextmanager
def _connect():
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(_SCHEMA)
        have = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
        for name, kind in _NEW_COLUMNS.items():
            if name not in have:
                conn.execute(f"ALTER TABLE sessions ADD COLUMN {name} {kind}")
        yield conn
        conn.commit()
    finally:
        conn.close()


def _entry_hash(prev_hash: str, record: dict) -> str:
    canonical = json.dumps({k: record.get(k) for k in _HASHED}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()


def _last_hash(conn) -> str:
    row = conn.execute("SELECT entry_hash FROM sessions WHERE entry_hash IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
    return row[0] if row else GENESIS


def log_session(fusion_result: dict) -> None:
    """Append one fused-verdict record. Never raises — logging must not
    break the real /risk-score response if it fails."""
    try:
        threat = fusion_result.get("threat_intel") or {}
        record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "fraud_risk_score": fusion_result.get("fraud_risk_score"),
            "liveness_index": fusion_result.get("liveness_index"),
            "risk_level": fusion_result.get("risk_level"),
            "recommendation": fusion_result.get("recommendation"),
            "borderline": int(bool(fusion_result.get("borderline"))),
            "escalated": int(bool(fusion_result.get("escalated"))),
            "evaluated_modalities": json.dumps(fusion_result.get("evaluated_modalities", [])),
            "unchecked_modalities": json.dumps(fusion_result.get("unchecked_modalities", [])),
            "modality_scores": json.dumps(fusion_result.get("modalities", {})),
            "scenario": fusion_result.get("scenario"),
            "verdict": fusion_result.get("verdict"),
            "threat_matches": json.dumps([m.get("id") for m in threat.get("matches", [])]),
        }
        with _connect() as conn:
            record["prev_hash"] = _last_hash(conn)
            record["entry_hash"] = _entry_hash(record["prev_hash"], record)
            cols = list(record)
            conn.execute(f"INSERT INTO sessions ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                         [record[c] for c in cols])
    except Exception as exc:
        print(f"[session_log] failed to log session: {exc}")


def recent_sessions(limit: int = 50) -> list[dict]:
    """Return the most recent verdicts, newest first."""
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM sessions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def verify_chain() -> dict:
    """Recompute every chained record in order; report the first one that doesn't match."""
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM sessions WHERE entry_hash IS NOT NULL ORDER BY id").fetchall()
    prev = GENESIS
    for row in rows:
        record = dict(row)
        if record["prev_hash"] != prev or _entry_hash(prev, record) != record["entry_hash"]:
            return {"ok": False, "checked": len(rows), "first_bad_id": record["id"]}
        prev = record["entry_hash"]
    return {"ok": True, "checked": len(rows), "first_bad_id": None}


def head() -> dict:
    """Latest chain hash — publish it elsewhere to anchor the chain."""
    with _connect() as conn:
        row = conn.execute("SELECT id, entry_hash FROM sessions WHERE entry_hash IS NOT NULL "
                           "ORDER BY id DESC LIMIT 1").fetchone()
    return {"id": row[0], "entry_hash": row[1]} if row else {"id": None, "entry_hash": GENESIS}
