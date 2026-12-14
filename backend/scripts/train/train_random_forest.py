"""Train the Random Forest baseline and export it to ONNX."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from skl2onnx import to_onnx
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BACKEND_DIR / "data" / "total.csv"
MODEL_DIR = BACKEND_DIR / "models"
LABELS = "ABCDEFGHIKLMNOPQRSTUVWXY"


def main() -> int:
    frame = pd.read_csv(DATA_PATH).dropna(axis=0, how="any")
    frame = frame[frame.count(axis=1) == 43]
    label_map = {label: index for index, label in enumerate(LABELS)}

    features = frame.drop(columns=["label"])
    targets = [label_map[label] for label in frame["label"]]
    x_train, x_test, y_train, y_test = train_test_split(
        features, targets, test_size=0.2, random_state=42
    )

    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(x_train, y_train)
    print(f"Test accuracy: {model.score(x_test, y_test):.4f}")

    onnx_model = to_onnx(model, features[:1].values.astype("float32"))
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    output = MODEL_DIR / "random_forest_model.onnx"
    output.write_bytes(onnx_model.SerializeToString())
    print(f"Saved {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
