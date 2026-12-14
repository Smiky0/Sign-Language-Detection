"""Collect landmark training rows from a live webcam.

Run from the ``backend`` directory::

    python -m scripts.capture.collect_from_camera A

Press ``s`` to record 20 samples and ``q`` to save and quit.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

import cv2
import mediapipe as mp
import pandas as pd

from app.vision.crop import cut_out_ratio_maintained
from app.vision.landmarks import extract_landmarks
from scripts.capture.camera import cam_setup

BACKEND_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BACKEND_DIR / "data" / "raw"
COLUMNS = ["label"] + [f"x{i}" for i in range(1, 22)] + [
    f"y{i}" for i in range(1, 22)
]


def extract_features(frame, hands, hands_ratio) -> Optional[list[float]]:
    """Return a normalized 42-value feature vector, or ``None``."""
    frame = cv2.flip(frame, 1)
    data_x, data_y = extract_landmarks(frame, hands)
    if len(data_x) != 21 or len(data_y) != 21:
        return None

    cropped = cut_out_ratio_maintained(frame, data_x, data_y)
    ratio_x, ratio_y = extract_landmarks(cropped, hands_ratio)
    if len(ratio_x) != 21 or len(ratio_y) != 21:
        return None

    return [value / 400.0 for value in ratio_x] + [
        value / 400.0 for value in ratio_y
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", help="Single class label, e.g. A")
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--output-dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / f"{args.label}.csv"

    hands = mp.solutions.hands.Hands(
        min_detection_confidence=0.8,
        min_tracking_confidence=0.8,
        max_num_hands=1,
    )
    hands_ratio = mp.solutions.hands.Hands(
        min_detection_confidence=0.8,
        min_tracking_confidence=0.8,
        max_num_hands=1,
    )

    cam = cam_setup()
    rows: list[list[float]] = []
    try:
        while True:
            ok, frame = cam.read()
            if not ok or frame is None:
                print("Camera read failed", file=sys.stderr)
                break

            detected = extract_features(frame, hands, hands_ratio) is not None
            status = "hand detected" if detected else "show your hand"
            cv2.putText(
                frame,
                f"{args.label} | {status} | s=record q=save",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0) if detected else (0, 0, 255),
                2,
            )
            cv2.imshow("Collect samples", frame)

            key = cv2.waitKey(5) & 0xFF
            if key == ord("s"):
                captured = 0
                for _ in range(args.samples):
                    ok, sample = cam.read()
                    if not ok or sample is None:
                        break
                    features = extract_features(sample, hands, hands_ratio)
                    if features:
                        rows.append([args.label, *features])
                        captured += 1
                    cv2.waitKey(5)
                print(f"Captured {captured}/{args.samples} samples")
            elif key == ord("q"):
                break
    finally:
        cam.release()
        hands.close()
        hands_ratio.close()
        cv2.destroyAllWindows()

    if not rows:
        print("No samples captured; nothing written.", file=sys.stderr)
        return 1

    new_rows = pd.DataFrame(rows, columns=COLUMNS)
    if output.is_file():
        existing = pd.read_csv(output)
        new_rows = pd.concat([existing, new_rows], ignore_index=True)
    new_rows.to_csv(output, index=False)
    print(f"Saved {len(rows)} samples to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
