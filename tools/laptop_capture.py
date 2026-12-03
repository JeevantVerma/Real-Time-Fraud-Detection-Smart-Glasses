"""Make the laptop behave like the glasses: webcam + microphone capture cycles to the same backend.

    python tools/laptop_capture.py                  # backend URL from firmware/include/config.h
    python tools/laptop_capture.py --backend http://192.168.1.5:8000

Each cycle records 5 s of audio from the default microphone (16 kHz mono, as the glasses do),
sends it to /voice-check, then takes one webcam frame (1280x720) and sends it to /face-check,
exactly like the glasses_camera firmware. The backend's consented-collection labels decide where
copies are saved, so tools/record_t3.py drives the session unchanged. A small preview window
shows what the webcam sees (Esc or q quits). Consenting people only.
"""

import argparse
import io
import os
import re
import sys
import time
import wave
from pathlib import Path

import cv2
import numpy as np
import requests
import sounddevice as sd

REPO = Path(__file__).resolve().parent.parent
SR, SECONDS = 16000, 5


def backend_from_config():
    cfg = REPO / "firmware" / "include" / "config.h"
    if cfg.exists():
        m = re.search(r'#define\s+BACKEND_URL\s+"([^"]+)"', cfg.read_text(encoding="utf-8", errors="ignore"))
        if m:
            return m.group(1)
    return "http://127.0.0.1:8000"


def wav_bytes(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(samples.astype(np.int16).tobytes())
    return buf.getvalue()


def latest_frame(cap):
    frame = None
    for _ in range(5):  # drop buffered frames so the photo is current
        ok, f = cap.read()
        if ok:
            frame = f
    return frame


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", default=backend_from_config())
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--pause", type=float, default=2.0, help="seconds between cycles")
    args = p.parse_args()
    headers = {"X-API-Key": os.environ["FDS_API_KEY"]} if os.environ.get("FDS_API_KEY") else {}

    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        sys.exit("webcam not available")
    print(f"backend {args.backend} | mic: {sd.query_devices(kind='input')['name']} | Esc in the preview to stop")
    cv2.namedWindow("laptop capture (Esc to stop)", cv2.WINDOW_NORMAL)
    cycle = 0
    try:
        while True:
            cycle += 1
            # preview while recording, so the person can keep the phone / face in frame
            rec = sd.rec(SR * SECONDS, samplerate=SR, channels=1, dtype="int16")
            t_end = time.time() + SECONDS
            while time.time() < t_end:
                f = latest_frame(cap)
                if f is not None:
                    cv2.imshow("laptop capture (Esc to stop)", f)
                if cv2.waitKey(30) & 0xFF in (27, ord("q")):
                    raise KeyboardInterrupt
            sd.wait()
            audio = rec[:, 0]
            try:
                v = requests.post(f"{args.backend}/voice-check", headers=headers, timeout=30,
                                  files={"audio": ("voice.wav", wav_bytes(audio), "audio/wav")}).json()
            except requests.RequestException as exc:
                print(f"[{cycle}] voice upload failed: {exc}")
                continue
            frame = latest_frame(cap)
            ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90]) if frame is not None else (False, None)
            face = None
            if ok:
                try:
                    face = requests.post(f"{args.backend}/face-check", headers=headers, timeout=30,
                                         files={"image": ("frame.jpg", jpg.tobytes(), "image/jpeg")}).json()
                except requests.RequestException as exc:
                    print(f"[{cycle}] face upload failed: {exc}")
            rms = float(np.sqrt(np.mean((audio / 32768.0) ** 2)))
            print(f"[{cycle}] voice {v.get('voice_liveness_score')} (level {rms:.3f}) | "
                  f"face {face.get('face_liveness_score') if face else None} ({face.get('liveness_status') if face else '-'})")
            time.sleep(args.pause)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("stopped")


if __name__ == "__main__":
    main()
