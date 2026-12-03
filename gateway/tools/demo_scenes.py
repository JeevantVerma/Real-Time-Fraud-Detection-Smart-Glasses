"""Run the five demo scenes through the gateway, the way the glasses would, and check each verdict.

    python tools/demo_scenes.py --gateway http://<phone-ip>:8080 --caller-photo me.jpg \\
        --avatar-frame avatar.jpg --id-card card_of_someone_else.jpg [--token ...] [--only 2 5]

Scenes (simulated glasses traffic, via tools/fake_glasses.py):
  1  genuine video call      caller's photo + genuine voice                -> Trusted
  2  AI-avatar video call    avatar frame + AI-voice preset                -> High-risk impersonation
  3  known scam number       voice call from +910000000001 (fictional)     -> High-risk impersonation
  4  unsure voice call       borderline voice                              -> Needs secondary verification
  5  in person, wrong ID     caller's photo + someone else's SPECIMEN card -> High-risk impersonation

Start the backend with FDS_MODEL_SET=adapted and pass --model-set adapted to use the adapted
models (voice presets taken from real glasses recordings).
Use only photos of people who agreed to it, SPECIMEN cards, and the fictional seed numbers.
The token is read from DEVICE_TOKEN in gateway/.env unless --token is given.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCAM_NUMBER = "+910000000001"  # fictional seed entry in backend/data/threat_indicators.json


def scenes(a):
    # voice presets per backend model set (see PRESETS in fake_glasses.py)
    g, ai, bl = (("glasses_genuine", "glasses_ai", "glasses_borderline") if a.model_set == "adapted"
                 else ("genuine", "spoof", "borderline"))
    return {
        1: ("Genuine video call", "TRUSTED",
            ["--session", "video_call", "--image", a.caller_photo, "--preset", g]),
        2: ("AI-avatar video call", "HIGH_RISK_IMPERSONATION",
            ["--session", "video_call", "--image", a.avatar_frame, "--preset", ai]),
        3: ("Known scam number (fictional)", "HIGH_RISK_IMPERSONATION",
            ["--session", "voice_call", "--caller-number", SCAM_NUMBER, "--preset", g]),
        4: ("Unsure voice call", "NEEDS_SECONDARY_VERIFICATION",
            ["--session", "voice_call", "--preset", bl]),
        5: ("In person, someone else's ID", "HIGH_RISK_IMPERSONATION",
            ["--session", "in_person", "--image", a.caller_photo, "--id-document", a.id_card, "--no-voice"]),
    }


def find_verdict(text):
    """Last JSON object printed by fake_glasses.py -> its verdict field (searched recursively)."""
    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("verdict"), str):
                return o["verdict"]
            for v in o.values():
                r = walk(v)
                if r:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = walk(v)
                if r:
                    return r
        return None
    for line in reversed(text.splitlines()):
        if "cycle" in line and "{" in line:
            try:
                return walk(json.loads(line[line.index("{"):])), line
            except ValueError:
                pass
    return None, ""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--gateway", default="http://127.0.0.1:8080")
    p.add_argument("--token")
    p.add_argument("--caller-photo", required=True, help="front-facing photo of the (consenting) caller")
    p.add_argument("--avatar-frame", required=True, help="frame of an AI avatar")
    p.add_argument("--id-card", required=True, help="SPECIMEN card of a different person (scene 5)")
    p.add_argument("--model-set", choices=("default", "adapted"), default="default",
                   help="must match the backend's FDS_MODEL_SET (picks the voice presets)")
    p.add_argument("--only", type=int, nargs="*", help="run only these scene numbers")
    p.add_argument("--pause", type=float, default=6.0, help="seconds between scenes (time to screenshot)")
    a = p.parse_args()
    for f in (a.caller_photo, a.avatar_frame, a.id_card):
        if not Path(f).is_file():
            sys.exit(f"missing file: {f}")
    results = []
    for n, (name, expected, extra) in scenes(a).items():
        if a.only and n not in a.only:
            continue
        cmd = [sys.executable, str(HERE / "fake_glasses.py"), "--gateway", a.gateway] + (["--token", a.token] if a.token else []) + extra
        t0 = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        verdict, line = find_verdict(r.stdout)
        ok = verdict == expected
        results.append((n, name, expected, verdict, ok, time.time() - t0))
        print(f"scene {n}: {name:32s} expected {expected:30s} got {verdict}  {'OK' if ok else 'CHECK'}  ({time.time() - t0:.1f} s)")
        if not ok:
            print("   ", (r.stdout + r.stderr).strip()[-600:])
        time.sleep(a.pause)
    print(f"\n{sum(r[4] for r in results)}/{len(results)} scenes gave the expected verdict")


if __name__ == "__main__":
    main()
