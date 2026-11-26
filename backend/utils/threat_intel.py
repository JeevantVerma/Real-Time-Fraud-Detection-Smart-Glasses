"""Threat-intelligence lookup: is a caller's number, link or document file a known-bad indicator?

Indicators describe attackers, so storing them is fine; the caller data being checked
is personal data and is never stored — only the IDs of matched indicators are logged.
Camera photos of documents can't be hash-matched (every photo differs), so the
document-hash check applies only to files uploaded as files (e.g. on the dashboard).
"""

import json
import re
from pathlib import Path

INDICATORS_PATH = Path(__file__).resolve().parent.parent / "data" / "threat_indicators.json"
SEVERITY_SCORE = {"high": 1.0, "medium": 0.6, "low": 0.3}


def normalize_phone(raw: str) -> str:
    """Canonical +91… form for Indian numbers; other international numbers keep their + prefix."""
    digits = re.sub(r"[^\d+]", "", raw or "")
    if digits.startswith("+"):
        return "+" + re.sub(r"\D", "", digits)
    digits = re.sub(r"\D", "", digits)
    if digits.startswith("00"):
        return "+" + digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return "+91" + digits[1:]
    if len(digits) == 12 and digits.startswith("91"):
        return "+" + digits
    if len(digits) == 10:
        return "+91" + digits
    return digits


def normalize_domain(raw: str) -> str:
    """Bare lower-case host: no scheme, credentials, www., port, path or trailing dot."""
    host = (raw or "").strip().lower()
    host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", host)
    host = host.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    host = host.rsplit("@", 1)[-1].split(":", 1)[0].rstrip(".")
    return host[4:] if host.startswith("www.") else host


def _domain_matches(host: str, indicator: str) -> bool:
    return host == indicator or host.endswith("." + indicator)


def load_indicators(path: Path = INDICATORS_PATH) -> list[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def check(phone_numbers=None, urls=None, document_sha256=None, indicators=None) -> dict:
    """Return {"matched", "threat_score", "matches": [{id, type, severity, note}]}."""
    indicators = load_indicators() if indicators is None else indicators
    phones = {normalize_phone(p) for p in (phone_numbers or []) if p}
    hosts = {normalize_domain(u) for u in (urls or []) if u}
    hashes = {h.strip().lower() for h in (document_sha256 or []) if h}

    matches = []
    for ind in indicators:
        kind, value = ind.get("type"), str(ind.get("value", ""))
        hit = (
            (kind == "phone" and normalize_phone(value) in phones)
            or (kind == "domain" and any(_domain_matches(h, normalize_domain(value)) for h in hosts))
            or (kind == "document_sha256" and value.lower() in hashes)
        )
        if hit:
            matches.append({k: ind.get(k) for k in ("id", "type", "severity", "note")})

    score = max((SEVERITY_SCORE.get(m["severity"], 0.0) for m in matches), default=0.0)
    return {"matched": bool(matches), "threat_score": score, "matches": matches}
