"""Merge per-class landmark CSVs into one training dataset."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BACKEND_DIR / "data" / "raw"
OUTPUT = BACKEND_DIR / "data" / "total.csv"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    files = sorted(args.input_dir.glob("*.csv"))
    if not files:
        print(f"No CSV files found in {args.input_dir}")
        return 1

    frame = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output, index=False)
    print(f"Merged {len(files)} files ({len(frame)} rows) into {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
