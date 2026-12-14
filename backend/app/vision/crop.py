"""Hand crop normalization."""

from __future__ import annotations

import os

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

import cv2
import numpy as np

RESIZE_SIZE = 400
CUTOUT_PADDING = 25


def cut_out_ratio_maintained(frame: np.ndarray, data_x, data_y) -> np.ndarray:
    """Crop the hand bounding box and center it on a 400x400 white canvas."""
    white_frame = np.full((RESIZE_SIZE, RESIZE_SIZE, 3), 255, np.uint8)
    if not data_x or not data_y:
        return white_frame

    height, width = frame.shape[:2]
    x_min = max(int(min(data_x)) - CUTOUT_PADDING, 0)
    x_max = min(int(max(data_x)) + CUTOUT_PADDING, width)
    y_min = max(int(min(data_y)) - CUTOUT_PADDING, 0)
    y_max = min(int(max(data_y)) + CUTOUT_PADDING, height)

    cropped = frame[y_min:y_max, x_min:x_max]
    if cropped.size == 0 or cropped.shape[0] == 0 or cropped.shape[1] == 0:
        return white_frame

    cropped_height, cropped_width = cropped.shape[:2]
    scale = RESIZE_SIZE / max(cropped_height, cropped_width)
    new_width = max(1, int(round(cropped_width * scale)))
    new_height = max(1, int(round(cropped_height * scale)))
    resized = cv2.resize(cropped, (new_width, new_height))

    x_offset = (RESIZE_SIZE - new_width) // 2
    y_offset = (RESIZE_SIZE - new_height) // 2
    white_frame[
        y_offset : y_offset + new_height, x_offset : x_offset + new_width
    ] = resized

    return white_frame
