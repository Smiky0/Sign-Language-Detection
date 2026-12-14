"""Capture labeled hand photos for offline landmark extraction.

Run from the ``backend`` directory::

    python -m scripts.capture.collect_frames A

Press ``s`` to save a frame and ``q`` to quit.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from scripts.capture.camera import cam_setup

BACKEND_DIR = Path(__file__).resolve().parents[2]
IMAGE_DIR = BACKEND_DIR / "data" / "images"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", help="Class folder to write images into")
    parser.add_argument("--output-dir", type=Path, default=IMAGE_DIR)
    args = parser.parse_args()

    output_dir = args.output_dir / args.label
    output_dir.mkdir(parents=True, exist_ok=True)

    cam = cam_setup()
    saved = 0
    try:
        while True:
            ok, frame = cam.read()
            if not ok or frame is None:
                print("Camera read failed")
                break

            cv2.imshow("Capture (s=save, q=quit)", frame)
            key = cv2.waitKey(25) & 0xFF
            if key == ord("s"):
                cv2.imwrite(str(output_dir / f"{saved}.jpg"), frame)
                saved += 1
                print(f"Saved {saved} frame(s)")
            elif key == ord("q"):
                break
    finally:
        cam.release()
        cv2.destroyAllWindows()

    print(f"Wrote {saved} image(s) to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
