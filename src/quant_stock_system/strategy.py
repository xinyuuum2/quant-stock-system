from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class StrategyResult:
    selected: pd.DataFrame
    rebalance_dates: list[pd.Timestamp]


def _pick_rebalance_dates(dates: pd.Series, frequency: str) -> list[pd.Timestamp]:
    date_index = pd.DatetimeIndex(sorted(dates.unique()))
    if frequency == "M":
        return list(date_index.to_series().groupby(date_index.to_period("M")).max())
    raise ValueError(f"Unsupported rebalance frequency: {frequency}")


def run_selection_strategy(
    factor_frame: pd.DataFrame,
    factor_weights: dict[str, float],
    top_n: int,
    min_price: float,
    min_avg_turnover: float,
    rebalance_frequency: str,
    min_observed_trading_days: int = 60,
    exclude_suspension_proxy: bool = True,
    exclude_limit_up: bool = True,
    exclude_limit_down: bool = True,
) -> StrategyResult:
    working = factor_frame.copy()
    working = working[
        (working["close"] >= min_price)
        & (working["avg_turnover_20d"] >= min_avg_turnover)
        & (working["observed_trading_days"] >= min_observed_trading_days)
    ]

    if exclude_suspension_proxy:
        working = working[~working["is_suspended_proxy"]]
    if exclude_limit_up:
        working = working[~working["is_limit_up_proxy"]]
    if exclude_limit_down:
        working = working[~working["is_limit_down_proxy"]]

    z_columns = [f"{name}_z" for name in factor_weights]
    working = working.dropna(subset=z_columns)

    score = 0
    for factor_name, weight in factor_weights.items():
        score = score + working[f"{factor_name}_z"] * weight
    working["composite_score"] = score

    rebalance_dates = _pick_rebalance_dates(working["date"], rebalance_frequency)
    picks = []

    for rebalance_date in rebalance_dates:
        daily = working[working["date"] == rebalance_date].copy()
        daily = daily.sort_values("composite_score", ascending=False).head(top_n)
        if daily.empty:
            continue
        daily["weight"] = 1.0 / len(daily)
        picks.append(daily)

    selected = pd.concat(picks, ignore_index=True) if picks else pd.DataFrame()
    return StrategyResult(selected=selected, rebalance_dates=rebalance_dates)
