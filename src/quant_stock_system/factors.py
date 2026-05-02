from __future__ import annotations

import numpy as np
import pandas as pd

from quant_stock_system.data_loader import merge_prices_with_fundamentals


def build_factor_frame(prices: pd.DataFrame, fundamentals: pd.DataFrame) -> pd.DataFrame:
    price_frame = prices.copy()
    price_frame = price_frame.sort_values(["ticker", "date"]).reset_index(drop=True)

    grouped = price_frame.groupby("ticker", group_keys=False)
    price_frame["observed_trading_days"] = grouped.cumcount() + 1
    price_frame["momentum_20d"] = grouped["close"].pct_change(20)
    price_frame["momentum_60d"] = grouped["close"].pct_change(60)
    price_frame["volatility_20d"] = grouped["daily_return"].rolling(20).std().reset_index(level=0, drop=True)
    price_frame["avg_turnover_20d"] = grouped["turnover"].rolling(20).mean().reset_index(level=0, drop=True)
    price_frame["is_suspended_proxy"] = price_frame["turnover"].fillna(0) <= 0
    price_frame["is_limit_up_proxy"] = price_frame["daily_return"].fillna(0) >= 0.098
    price_frame["is_limit_down_proxy"] = price_frame["daily_return"].fillna(0) <= -0.098

    merged = merge_prices_with_fundamentals(price_frame, fundamentals)
    merged["earnings_yield"] = np.where(merged["pe_ttm"] > 0, 1.0 / merged["pe_ttm"], np.nan)
    merged["low_volatility"] = -merged["volatility_20d"]

    return merged


def zscore_by_date(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    scored = frame.copy()
    for column in columns:
        grouped = scored.groupby("date")[column]
        mean = grouped.transform("mean")
        std = grouped.transform("std").replace(0, np.nan)
        scored[f"{column}_z"] = (scored[column] - mean) / std
    return scored
