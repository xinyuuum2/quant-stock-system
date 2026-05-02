from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge multiple AKShare batch directories")
    parser.add_argument("--inputs", nargs="+", required=True, help="Input directories containing prices.csv and fundamentals.csv")
    parser.add_argument("--output-dir", default="data/akshare_merged", help="Directory for merged CSV files")
    return parser.parse_args()


def _merge_csv(directories: list[str], filename: str) -> pd.DataFrame:
    frames = []
    for directory in directories:
        path = Path(directory) / filename
        frames.append(pd.read_csv(path))
    merged = pd.concat(frames, ignore_index=True).drop_duplicates()
    return merged.sort_values(["date", "ticker"]).reset_index(drop=True)


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    prices = _merge_csv(args.inputs, "prices.csv")
    fundamentals = _merge_csv(args.inputs, "fundamentals.csv")

    prices.to_csv(output_dir / "prices.csv", index=False)
    fundamentals.to_csv(output_dir / "fundamentals.csv", index=False)

    print(f"Saved merged prices to {output_dir / 'prices.csv'}")
    print(f"Saved merged fundamentals to {output_dir / 'fundamentals.csv'}")
    print(f"Tickers merged: {prices['ticker'].nunique()}")
    print(f"Rows: prices={len(prices)}, fundamentals={len(fundamentals)}")


if __name__ == "__main__":
    main()
