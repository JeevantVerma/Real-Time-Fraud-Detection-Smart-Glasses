"""Recording console for the own-device (T3) test sets — start / stop saving with one key.

    python tools/record_t3.py        (backend running, glasses_camera firmware cycling)

The board keeps cycling the whole time; this only decides whether the backend saves
a copy of what it receives (backend/utils/collection.py label files). Nothing is saved
unless a step is running. When a step starts, the cycle already in progress is thrown
away, so a half-set-up scene never lands in the set. Each step stops by itself when it
has enough. Consenting people and SPECIMEN mock IDs only.
"""

import msvcrt
import os
import shutil
import time
from pathlib import Path

REC = Path(__file__).resolve().parent.parent / "backend" / "debug_recordings"
VOICE_FILE, IMAGE_FILE = REC / "current_label.txt", REC / "current_image_label.txt"
WARMUP = "_warmup"

# key, title, voice label (None = don't save voice), image label, target, what to do
STEPS = [
    ("a", "Genuine video call", "bonafide_call", "face_call_real", 20,
     "Yuvansh outside the room, video-calling the laptop (call full screen, speaker ~70%).\n"
     "He talks naturally in English the whole time and moves a little every few cycles.\n"
     "Wearer sits ~50 cm from the screen wearing the glasses, looking at it. Lights on."),
    ("b", "Attack: deepfake video + AI voice", "attack_tts", "face_call_fake", 20,
     "Laptop: open deliverables/recording_kit/attack.html in Chrome, F11, click Start.\n"
     "Same volume, same seat and distance as step A."),
    ("c", "Real faces on screen", None, "face_screen_real", 15,
     "Laptop: deliverables/recording_kit/real.html, F11, Start. Same seat and distance."),
    ("d", "Live faces in person", None, "face_live", 20,
     "One person wears the glasses; the other sits facing them ~1 m away (10 cycles, then swap).\n"
     "Room lights fully on, small head turns."),
    ("e", "Photo attack", None, "face_photo", 10,
     "Show a portrait photo on a phone at full brightness, where the face was in step D."),
    ("f", "Mock IDs - genuine (HOLD BOOT)", None, "doc_real", 12,
     "Cards from deliverables/mock_ids/genuine/, 2 cycles each. Hold BOOT the whole cycle.\n"
     "Card fills most of the view, ~25 cm away (printed, or a phone at full brightness)."),
    ("g", "Mock IDs - tampered (HOLD BOOT)", None, "doc_fake", 12,
     "Cards from deliverables/mock_ids/tampered/, same way as step F."),
]


def write_labels(voice, image):
    REC.mkdir(parents=True, exist_ok=True)
    VOICE_FILE.write_text((voice or "off") + "\n", encoding="utf-8")
    IMAGE_FILE.write_text((image or "off") + "\n", encoding="utf-8")


def count(label, image):
    if not label:
        return None
    d = REC / "images" / label if image else REC / label
    return sum(1 for p in d.iterdir() if p.is_file()) if d.is_dir() else 0


def progress(step):
    _, _, voice, image, target, _ = step
    counts = [c for c in (count(voice, False), count(image, True)) if c is not None]
    return min(counts), target


def latest_save():
    newest = 0.0
    for d in (REC, REC / "images"):
        if d.is_dir():
            for sub in d.iterdir():
                if sub.is_dir() and sub.name != WARMUP:
                    for p in sub.iterdir():
                        newest = max(newest, p.stat().st_mtime)
    return newest


def clear_warmup():
    for d in (REC / WARMUP, REC / "images" / WARMUP):
        shutil.rmtree(d, ignore_errors=True)


def screen(active, state, message):
    os.system("cls")
    print("OWN-DEVICE RECORDING  —  press a letter to start a step, S to stop, Q to quit\n")
    for step in STEPS:
        done, target = progress(step)
        mark = "OK " if done >= target else (">> " if active is step else "   ")
        v, im = count(step[2], False), count(step[3], True)
        detail = f"   (voice {v}, photos {im})" if v is not None else f"   (photos {im})"
        print(f" {mark}[{step[0].upper()}] {step[1]:<36} {done:>3} / {target}{detail}")
    print()
    if active:
        print(f"STEP {active[0].upper()}: {active[1]}  —  {state}\n")
        print(active[5])
    else:
        print("Nothing is being saved.")
    last = latest_save()
    if last:
        print(f"\nLast saved file: {int(time.time() - last)} s ago")
    if message:
        print("\n" + message)


def main():
    write_labels(None, None)
    clear_warmup()
    active, state, message, warm_since, pause_deadline = None, "", "", 0, 0.0
    while True:
        if active and state.startswith("getting ready"):
            # drop the cycle that was already in flight when the step started
            if count(WARMUP, True) > warm_since:
                write_labels(active[2], active[3])
                state = "RECORDING (press S to pause)"
        if active and state.startswith("pausing"):
            # voice already off; stop for good once this cycle's photo has arrived (keeps pairs complete)
            if count(active[3], True) >= count(active[2], False) or time.time() > pause_deadline:
                write_labels(None, None)
                message = "Paused — nothing is saved. Press the same letter to continue the step."
                active = None
        if active and state.startswith("RECORDING"):
            done, target = progress(active)
            if done >= target:
                write_labels(None, None)
                message = f"Step {active[0].upper()} complete. Set up the next scene, then press its letter."
                print("\a", end="")
                active = None
        screen(active, state, message)
        t_end = time.time() + 1.0
        while time.time() < t_end:
            if msvcrt.kbhit():
                key = msvcrt.getwch().lower()
                if key in ("s", " "):
                    if active and active[2] and state.startswith("RECORDING") \
                            and count(active[2], False) > count(active[3], True):
                        write_labels(None, active[3])  # a voice clip is waiting for its photo
                        state, pause_deadline = "pausing after this cycle's photo...", time.time() + 15
                    else:
                        write_labels(None, None)
                        message = "Paused — nothing is saved. Press the same letter to continue the step."
                        active = None
                elif key == "q":
                    write_labels(None, None)
                    clear_warmup()
                    print("\nStopped. Labels set to off.")
                    return
                else:
                    step = next((s for s in STEPS if s[0] == key), None)
                    if step:
                        write_labels(WARMUP if step[2] else None, WARMUP)
                        warm_since = count(WARMUP, True)
                        active, message = step, ""
                        state = "getting ready (skipping the cycle already in progress)..."
                break
            time.sleep(0.05)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        write_labels(None, None)
        clear_warmup()
