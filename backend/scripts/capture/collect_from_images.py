"""Convert labeled hand images into landmark CSV rows.

Run from the ``backend`` directory::

    python -m scripts.capture.collect_from_images
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import mediapipe as mp
import pandas as pd

from app.vision.crop import cut_out_ratio_maintained
from app.vision.landmarks import extract_landmarks

BACKEND_DIR = Path(__file__).resolve().parents[2]
IMAGE_DIR = BACKEND_DIR / "data" / "images"
RAW_DIR = BACKEND_DIR / "data" / "raw"
COLUMNS = ["label"] + [f"x{i}" for i in range(1, 22)] + [
    f"y{i}" for i in range(1, 22)
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=IMAGE_DIR)
    parser.add_argument("--output-dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()

    if not args.images.is_dir():
        print(f"Image directory not found: {args.images}")
        return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    hands = mp.solutions.hands.Hands(
        static_image_mode=True,
        min_detection_confidence=0.2,
        min_tracking_confidence=0.8,
        max_num_hands=1,
    )
    hands_ratio = mp.solutions.hands.Hands(
        static_image_mode=True,
        min_detection_confidence=0.2,
        min_tracking_confidence=0.8,
        max_num_hands=1,
    )

    total = 0
    try:
        for class_dir in sorted(path for path in args.images.iterdir() if path.is_dir()):
            rows = []
            for image_path in sorted(class_dir.iterdir()):
                if image_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                    continue
                frame = cv2.imread(str(image_path))
                if frame is None:
                    continue
                frame = cv2.flip(frame, 1)

                data_x, data_y = extract_landmarks(frame, hands)
                if len(data_x) != 21 or len(data_y) != 21:
                    continue

                cropped = cut_out_ratio_maintained(frame, data_x, data_y)
                ratio_x, ratio_y = extract_landmarks(cropped, hands_ratio)
                if len(ratio_x) != 21 or len(ratio_y) != 21:
                    continue

                rows.append(
                    [class_dir.name]
                    + [value / 400.0 for value in ratio_x]
                    + [value / 400.0 for value in ratio_y]
                )

            if rows:
                output = args.output_dir / f"{class_dir.name}.csv"
                pd.DataFrame(rows, columns=COLUMNS).to_csv(output, index=False)
                total += len(rows)
                print(f"{class_dir.name}: {len(rows)} rows -> {output}")
    finally:
        hands.close()
        hands_ratio.close()

    print(f"Wrote {total} rows across {len(list(args.output_dir.glob('*.csv')))} files")
    return 0 if total else 1


if __name__ == "__main__":
    raise SystemExit(main())
