"""Consented own-device (T3) test-set collection — a copy of each upload, labelled by batch.

This is NOT part of the fresh-analysis identity-check path (see CLAUDE.md "The one
rule that must never regress"): nothing saved here is ever read back by the
backend. It exists only to build labelled test sets from the glasses, batch by
batch, with every person recorded having consented. Everything lands under
DEBUG_RECORDINGS_DIR, which is gitignored.

- Voice: debug_recordings/<label>/, label = first line of debug_recordings/current_label.txt
  (default "unlabeled" — voice has always been kept for listen-back; "off" turns it off).
- Images: debug_recordings/images/<label>/, label = first line of
  debug_recordings/current_image_label.txt. **Off unless a label is set** — faces and
  ID cards are more sensitive than voice, so there is no default bucket.

Set DISABLE_DEBUG_RECORDINGS=1 to turn both off (test_api.py does).
"""

import os
import re
import shutil
import time
from uuid import uuid4

DEBUG_RECORDINGS_DIR = "debug_recordings"
_LABEL_FILES = {"voice": "current_label.txt", "image": "current_image_label.txt"}


def _label(kind: str) -> str:
    try:
        with open(os.path.join(DEBUG_RECORDINGS_DIR, _LABEL_FILES[kind]), encoding="utf-8") as f:
            label = re.sub(r"[^a-z0-9_-]", "", f.readline().strip().lower())
    except OSError:
        label = ""
    if kind == "voice":
        return "" if label == "off" else (label or "unlabeled")
    return "" if label in ("", "unlabeled", "off") else label


def save_copy(upload_path: str, kind: str, prefix: str) -> None:
    """Copy one upload into its labelled collection folder. Never raises."""
    if os.environ.get("DISABLE_DEBUG_RECORDINGS"):
        return
    try:
        label = _label(kind)
        if not label:
            return
        base = DEBUG_RECORDINGS_DIR if kind == "voice" else os.path.join(DEBUG_RECORDINGS_DIR, "images")
        out_dir = os.path.join(base, label)
        os.makedirs(out_dir, exist_ok=True)
        ext = os.path.splitext(upload_path)[1] or ".bin"
        out_name = f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}{ext}"
        shutil.copyfile(upload_path, os.path.join(out_dir, out_name))
    except Exception as exc:
        # Collection is a convenience — never let it break the real endpoint.
        print(f"[collection] failed to save {kind} copy: {exc}")
