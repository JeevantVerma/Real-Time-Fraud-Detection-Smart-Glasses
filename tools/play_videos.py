"""Full-screen looping video player for the recording session (no browser needed).

    python tools/play_videos.py deliverables/recording_kit/real

Plays every .mp4 in the folder in name order, at the video's own frame rate, full screen,
looping until you press Esc or q. Uses OpenCV's decoder, which plays the FaceForensics++
files that the browser page kept failing on. A small counter shows which file is playing.
"""

import sys
import time
from pathlib import Path

import cv2


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "deliverables/recording_kit/real")
    videos = sorted(folder.glob("*.mp4"))
    if not videos:
        sys.exit(f"no .mp4 files in {folder}")
    win = "recording player (Esc to quit)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    i = 0
    while True:
        cap = cv2.VideoCapture(str(videos[i]))
        period = 1.0 / (cap.get(cv2.CAP_PROP_FPS) or 30.0)
        label = f"{i + 1}/{len(videos)} {videos[i].name}"
        next_t = time.perf_counter()
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            h = frame.shape[0]
            cv2.putText(frame, label, (10, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1)
            cv2.imshow(win, frame)
            next_t += period
            key = cv2.waitKey(max(1, int((next_t - time.perf_counter()) * 1000))) & 0xFF
            if key in (27, ord("q")):
                cap.release()
                cv2.destroyAllWindows()
                return
        cap.release()
        i = (i + 1) % len(videos)


if __name__ == "__main__":
    main()
