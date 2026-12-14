"""Runtime configuration, read from environment variables."""

from __future__ import annotations

import logging
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8010"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

FRAME_WINDOW = max(1, int(os.getenv("FRAME_WINDOW", "20")))
MIN_VOTE_FRACTION = min(
    1.0, max(0.0, float(os.getenv("MIN_VOTE_FRACTION", "0.4")))
)
NO_HAND_FRACTION = 0.6
MIN_VOTES = max(1, int(round(FRAME_WINDOW * MIN_VOTE_FRACTION)))
NO_HAND_VOTES = max(1, int(FRAME_WINDOW * NO_HAND_FRACTION))

MAX_CONCURRENT_INFERENCE = max(
    1, int(os.getenv("MAX_CONCURRENT_INFERENCE", "2"))
)
MAX_CONNECTIONS = max(1, int(os.getenv("MAX_CONNECTIONS", "8")))
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",")
    if origin.strip()
]

LABELS = "ABCDEFGHIKLMNOPQRSTUVWXY"
MODEL_KIND = os.getenv("MODEL_KIND", "ensemble").strip().lower()
DEFAULT_MODELS = {
    "ensemble": "models/ensemble_model.onnx",
    "random_forest": "models/random_forest_model.onnx",
}

if MODEL_KIND not in DEFAULT_MODELS and "MODEL_PATH" not in os.environ:
    raise ValueError(
        f"Unsupported MODEL_KIND={MODEL_KIND!r}; "
        f"expected one of {sorted(DEFAULT_MODELS)}"
    )

MODEL_PATH = Path(
    os.getenv("MODEL_PATH", str(BACKEND_DIR / DEFAULT_MODELS.get(MODEL_KIND, "")))
)
if not MODEL_PATH.is_absolute():
    MODEL_PATH = (BACKEND_DIR / MODEL_PATH).resolve()
if not MODEL_PATH.is_file():
    raise FileNotFoundError(
        f"ONNX model not found at {MODEL_PATH}. Set MODEL_PATH or MODEL_KIND."
    )
