"""Freeze a T3 (own-device) voice test set from backend/debug_recordings/.

Copies every recording under debug_recordings/<label>/ into a dated folder
outside the repo and writes the labels.csv that eval/voice/datasets.py
(--dataset folder) reads. A <label> starting with "bonafide" is genuine speech;
"bonafide_<name>" also records <name> as the speaker. Any other label (e.g.
"attack_tts") is an attack, with the label kept as attack_type.
"unlabeled" and loose top-level files are skipped. Test-only: never train on it.

  python eval/voice/make_t3_set.py --out C:/.../datasets/T3_voice_esp32_2026-11-20 --device esp32
"""

import argparse
import csv
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", default=str(REPO_ROOT / "backend" / "debug_recordings"))
    p.add_argument("--out", required=True)
    p.add_argument("--device", default="esp32")
    args = p.parse_args()
    src, out = Path(args.src), Path(args.out)

    rows = []
    for label_dir in sorted(d for d in src.iterdir() if d.is_dir() and d.name != "unlabeled"):
        files = sorted(f for f in label_dir.iterdir() if f.suffix.lower() == ".wav")
        (out / label_dir.name).mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copy2(f, out / label_dir.name / f.name)
            genuine = label_dir.name.startswith("bonafide")
            speaker = label_dir.name.partition("_")[2] if genuine else ""
            rows.append(dict(path=f"{label_dir.name}/{f.name}", label="bonafide" if genuine else "attack",
                             attack_type="" if genuine else label_dir.name, device=args.device,
                             speaker_id=speaker))
        print(f"{label_dir.name}: {len(files)} clips")

    with open(out / "labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["path", "label", "attack_type", "device", "speaker_id"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out / 'labels.csv'} ({len(rows)} clips)")


if __name__ == "__main__":
    main()
