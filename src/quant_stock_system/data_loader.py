from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass
class MarketData:
    prices: pd.DataFrame
    fundamentals: pd.DataFrame
    benchmark: pd.DataFrame | None = None


def _read_csv(path: str | Path, date_column: str = "date") -> pd.DataFrame:
    data = pd.read_csv(path)
    data[date_column] = pd.to_datetime(data[date_column])
    return data.sort_values([date_column, "ticker"]).reset_index(drop=True)


def load_market_data(price_file: str | Path, fundamentals_file: str | Path, benchmark_file: str | Path | None = None) -> MarketData:
    prices = _read_csv(price_file)
    fundamentals = _read_csv(fundamentals_file)

    benchmark = None
    if benchmark_file:
        benchmark_raw = pd.read_csv(benchmark_file)
        benchmark_raw["date"] = pd.to_datetime(benchmark_raw["date"])
        benchmark = benchmark_raw.sort_values("date").reset_index(drop=True)

    return MarketData(prices=prices, fundamentals=fundamentals, benchmark=benchmark)


def merge_prices_with_fundamentals(prices: pd.DataFrame, fundamentals: pd.DataFrame) -> pd.DataFrame:
    price_sorted = prices.sort_values(["ticker", "date"]).reset_index(drop=True)
    fundamental_sorted = fundamentals.sort_values(["ticker", "date"]).reset_index(drop=True)

    merged_frames = []
    for ticker, price_group in price_sorted.groupby("ticker", sort=False):
        ticker_fundamentals = fundamental_sorted[fundamental_sorted["ticker"] == ticker].copy()
        if ticker_fundamentals.empty:
            merged_frames.append(price_group.copy())
            continue

        merged_frames.append(
            pd.merge_asof(
                price_group.sort_values("date"),
                ticker_fundamentals.drop(columns=["ticker"]).sort_values("date"),
                on="date",
                direction="backward",
            )
        )

    return pd.concat(merged_frames, ignore_index=True)
