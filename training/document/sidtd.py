"""SIDTD (templates) split used by every document-module approach.

- Two document types are held out entirely ("unseen" split): the stand-in for document
  designs the model never saw (T2 — e.g. Indian IDs in deployment).
- The other eight types: genuine images split 80/10/10 per type (seed 0) into
  train / val / test. A forged image goes to the split of its source image; a
  crop-and-replace forgery whose second source sits in a different split is dropped,
  so no source image is shared across splits.
"""

import json
import random
from pathlib import Path

UNSEEN_TYPES = ("grc_passport", "svk_id")


def doc_type(name: str) -> str:
    """'alb_id_00.jpg' / 'alb_id_00_fake_6_25.jpg' -> 'alb_id'."""
    stem = Path(name).stem.split("_fake_")[0]
    return stem.rsplit("_", 1)[0]


def build(root) -> list[dict]:
    """Rows: path, label (bonafide/attack), doc_type, split, src (group id), ctype."""
    root = Path(root) / "templates"
    reals = sorted(p.name for p in (root / "Images" / "reals").glob("*.jpg"))
    split_of = {}
    by_type = {}
    for r in reals:
        by_type.setdefault(doc_type(r), []).append(r)
    rng = random.Random(0)
    for t, names in sorted(by_type.items()):
        if t in UNSEEN_TYPES:
            split_of.update({n: "unseen" for n in names})
            continue
        names = names[:]
        rng.shuffle(names)
        n_tr, n_va = int(0.8 * len(names)), int(0.1 * len(names))
        for i, n in enumerate(names):
            split_of[n] = "train" if i < n_tr else "val" if i < n_tr + n_va else "test"

    rows = [dict(path=str(root / "Images" / "reals" / r), label="bonafide", doc_type=doc_type(r),
                 split=split_of[r], src=r, ctype="") for r in reals]
    dropped = 0
    for ann in sorted((root / "Annotations" / "fakes").glob("*.json")):
        a = json.loads(ann.read_text(encoding="utf-8"))
        split = split_of.get(a["src"])
        second = a.get("second_src")
        if split is None or (second not in (None, "None") and split_of.get(second) != split):
            dropped += 1
            continue
        rows.append(dict(path=str(root / "Images" / "fakes" / f"{a['name']}.jpg"), label="attack",
                         doc_type=doc_type(a["src"]), split=split, src=a["src"], ctype=a["ctype"]))
    build.dropped = dropped
    return rows


if __name__ == "__main__":
    import collections
    import sys
    rows = build(sys.argv[1])
    c = collections.Counter((r["split"], r["label"]) for r in rows)
    for k in sorted(c):
        print(k, c[k])
    print("dropped cross-split crop-and-replace fakes:", build.dropped)
