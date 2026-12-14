"""MediaPipe + ONNX inference pipeline."""

from __future__ import annotations

import logging
import os
from contextlib import suppress
from typing import Optional

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

import cv2
import mediapipe as mp
import numpy as np
import onnxruntime as rt

from app.config import LABELS, MODEL_KIND, MODEL_PATH
from app.vision.crop import cut_out_ratio_maintained
from app.vision.landmarks import extract_landmarks

LOGGER = logging.getLogger("inference.predictor")

LOGGER.info("Loading %s model from %s", MODEL_KIND, MODEL_PATH)
SESSION = rt.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])
INPUT_NAME = SESSION.get_inputs()[0].name
OUTPUT_NAME = SESSION.get_outputs()[0].name


def decode_prediction(raw: np.ndarray) -> Optional[str]:
    """Handle both label outputs (shape 1x1) and probability/logit outputs."""
    values = np.asarray(raw).reshape(-1)
    if values.size == 0:
        return None

    index = int(values[0]) if values.size == 1 else int(np.argmax(values))
    if 0 <= index < len(LABELS):
        return LABELS[index]
    LOGGER.warning("Model returned out-of-range class index %s", index)
    return None


class Predictor:
    """MediaPipe + ONNX pipeline owned by a single websocket connection."""

    def __init__(self) -> None:
        self.hands = mp.solutions.hands.Hands(
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7,
            max_num_hands=1,
        )
        self.hands_ratio = mp.solutions.hands.Hands(
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7,
            max_num_hands=1,
        )

    def close(self) -> None:
        for hands in (self.hands, self.hands_ratio):
            with suppress(Exception):
                hands.close()

    def process(self, payload: bytes) -> tuple[Optional[str], bool]:
        frame = cv2.imdecode(
            np.frombuffer(payload, np.uint8), cv2.IMREAD_COLOR
        )
        if frame is None:
            return None, False

        frame = cv2.flip(frame, 1)
        data_x, data_y = extract_landmarks(frame, self.hands)
        if len(data_x) != 21 or len(data_y) != 21:
            return None, False

        cropped = cut_out_ratio_maintained(frame, data_x, data_y)
        ratio_x, ratio_y = extract_landmarks(cropped, self.hands_ratio)
        if len(ratio_x) != 21 or len(ratio_y) != 21:
            return None, True

        features = np.asarray(
            [value / 400.0 for value in ratio_x]
            + [value / 400.0 for value in ratio_y],
            dtype=np.float32,
        ).reshape(1, 42)

        raw = SESSION.run([OUTPUT_NAME], {INPUT_NAME: features})[0]
        return decode_prediction(raw), True
