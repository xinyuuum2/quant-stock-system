from __future__ import annotations

from pathlib import Path

import pandas as pd


def print_metrics(metrics: dict[str, float]) -> None:
    print("Backtest metrics")
    for key, value in metrics.items():
        print(f"- {key}: {value:.4f}")


def save_outputs(output_dir: str | Path, equity_curve: pd.DataFrame, selections: pd.DataFrame) -> None:
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    equity_curve.to_csv(path / "equity_curve.csv", index=False)
    selections.to_csv(path / "selected_stocks.csv", index=False)
