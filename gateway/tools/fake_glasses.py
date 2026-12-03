"""Pretend to be the glasses: post /edge/cycle to the gateway, the way the firmware will.

Examples (from gateway/):
    python tools/fake_glasses.py                                 # one genuine-voice cycle
    python tools/fake_glasses.py --preset spoof --count 5 --interval 4
    python tools/fake_glasses.py --image me.jpg                  # voice features + a face JPEG
    python tools/fake_glasses.py --image card.jpg --kind document
    python tools/fake_glasses.py --image me.jpg --id-document card.jpg --no-voice
    python tools/fake_glasses.py --audio clip.wav --no-voice     # raw test mode
    python tools/fake_glasses.py --session video_call            # start a session first

The token is read from DEVICE_TOKEN in gateway/.env unless --token is given.
Use only photos and clips of people who agreed to it.
"""

import argparse
import io
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import read_env_file  # noqa: E402

# Feature values chosen so the deployed voice model (backend utils/voice_model.py)
# lands clearly on each side of its threshold. device_liveness_score is what the
# glasses' own on-device model would report (used only if the server is down).
PRESETS = {
    "genuine": {"high_frequency_ratio": 0.0043, "spectral_centroid_std": 966.0, "energy_variance": 0.019,
                "rms": 0.12, "device_liveness_score": 0.84},
    "spoof": {"high_frequency_ratio": 0.000017, "spectral_centroid_std": 1712.0, "energy_variance": 0.019,
              "rms": 0.12, "device_liveness_score": 0.18},
    "borderline": {"high_frequency_ratio": 0.0006, "spectral_centroid_std": 1150.0, "energy_variance": 0.019,
                   "rms": 0.10, "device_liveness_score": 0.6},
    "silent": {"high_frequency_ratio": 0.0001, "spectral_centroid_std": 20.0, "energy_variance": 0.0001,
               "rms": 0.005, "device_liveness_score": None},
    # Median features of real glasses recordings (3 Dec, video-call scenario): a genuine caller,
    # and an AI-avatar voice played from a laptop. For the backend's opt-in adapted voice model
    # (FDS_MODEL_SET=adapted). The deployed default model scores both as genuine (0.89 / 0.84) -
    # the measured failure that the adapted model fixes (0.81 / 0.37). device_liveness_score is
    # the on-device (default) model's output for the same features.
    "glasses_genuine": {"high_frequency_ratio": 0.0000516701, "spectral_centroid_std": 214.7,
                        "energy_variance": 0.0168057, "rms": 0.12, "device_liveness_score": 0.89},
    "glasses_ai": {"high_frequency_ratio": 0.000209283, "spectral_centroid_std": 437.745,
                   "energy_variance": 0.0141555, "rms": 0.12, "device_liveness_score": 0.84},
    "glasses_borderline": {"high_frequency_ratio": 0.0000925901, "spectral_centroid_std": 288.966,
                           "energy_variance": 0.0156451, "rms": 0.10, "device_liveness_score": 0.87},
}


def synthetic_jpeg() -> bytes:
    """A plain test pattern (no face in it), if Pillow is installed."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        sys.exit("No --image given and Pillow isn't installed. Pass --image <jpeg>.")
    img = Image.new("RGB", (640, 480), (200, 170, 150))
    draw = ImageDraw.Draw(img)
    draw.ellipse((220, 100, 420, 360), fill=(225, 190, 165))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--gateway", default="http://127.0.0.1:8080")
    p.add_argument("--token", help="X-Device-Token (default: DEVICE_TOKEN from gateway/.env)")
    p.add_argument("--preset", choices=sorted(PRESETS), default="genuine", help="voice features to send")
    p.add_argument("--no-voice", action="store_true", help="don't send voice_features")
    p.add_argument("--audio", type=Path, help="WAV file to send as voice_audio (raw test mode)")
    p.add_argument("--image", type=Path, help="JPEG to send as image")
    p.add_argument("--synthetic-image", action="store_true", help="send a generated test JPEG (no face)")
    p.add_argument("--kind", choices=("face", "document"), default="face")
    p.add_argument("--id-document", type=Path, help="JPEG of an ID card (face-to-ID, needs --image)")
    p.add_argument("--session", choices=("video_call", "voice_call", "in_person"),
                   help="start a wearer session first")
    p.add_argument("--caller-number", help="with --session: the caller's number (fictional test data only)")
    p.add_argument("--caller-link", help="with --session: the caller's link / email domain")
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--interval", type=float, default=5.0, help="seconds between cycles")
    args = p.parse_args()

    token = args.token or read_env_file(Path(__file__).resolve().parent.parent / ".env").get("DEVICE_TOKEN")
    if not token:
        sys.exit("No device token: pass --token or set DEVICE_TOKEN in gateway/.env")
    base = args.gateway.rstrip("/")
    headers = {"X-Device-Token": token}

    with httpx.Client(timeout=120) as client:
        if args.session:
            r = client.post(f"{base}/app/session", json={
                "scenario": args.session, "caller_number": args.caller_number, "caller_link": args.caller_link})
            r.raise_for_status()
            print("session:", r.json())

        ping = client.get(f"{base}/edge/ping", headers=headers)
        if ping.status_code != 200:
            sys.exit(f"/edge/ping -> {ping.status_code} {ping.text}")

        jpeg = args.image.read_bytes() if args.image else (synthetic_jpeg() if args.synthetic_image else None)
        id_jpeg = args.id_document.read_bytes() if args.id_document else None
        wav = args.audio.read_bytes() if args.audio else None

        for i in range(args.count):
            # Always multipart, like the firmware; (None, value) is a plain form field.
            parts = []
            if not args.no_voice:
                features = {k: v for k, v in PRESETS[args.preset].items() if v is not None}
                parts.append(("voice_features", (None, json.dumps(features))))
            if wav:
                parts.append(("voice_audio", ("voice.wav", wav, "audio/wav")))
            if jpeg:
                parts += [("image", ("frame.jpg", jpeg, "image/jpeg")), ("kind", (None, args.kind)),
                          ("sharpness", (None, "120.5")), ("brightness", (None, "0.52"))]
            if id_jpeg:
                parts.append(("id_document", ("id.jpg", id_jpeg, "image/jpeg")))
            if not parts:
                sys.exit("Nothing to send: drop --no-voice, or add --image / --audio.")
            r = client.post(f"{base}/edge/cycle", headers=headers, files=parts)
            t = time.strftime("%H:%M:%S")
            try:
                print(f"[{t}] cycle {i + 1}: {r.status_code} {json.dumps(r.json())}")
            except ValueError:
                print(f"[{t}] cycle {i + 1}: {r.status_code} {r.text[:200]}")
            if i + 1 < args.count:
                time.sleep(args.interval)


if __name__ == "__main__":
    main()
