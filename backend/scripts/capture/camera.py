"""Shared webcam setup."""

from __future__ import annotations

import sys

import cv2


def cam_setup(width: int = 1280, height: int = 720) -> cv2.VideoCapture:
    """Open the default camera with a platform-appropriate backend."""
    if sys.platform == "win32":
        cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    else:
        cam = cv2.VideoCapture(0)

    cam.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return cam
