from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class BacktestResult:
    equity_curve: pd.DataFrame
    holdings: pd.DataFrame
    metrics: dict[str, float]


def _annualized_return(daily_returns: pd.Series) -> float:
    if daily_returns.empty:
        return 0.0
    total_return = (1 + daily_returns).prod()
    years = max(len(daily_returns) / 252.0, 1 / 252.0)
    return total_return ** (1 / years) - 1


def _max_drawdown(equity: pd.Series) -> float:
    rolling_peak = equity.cummax()
    drawdown = equity / rolling_peak - 1
    return float(drawdown.min())


def run_backtest(
    prices: pd.DataFrame,
    selections: pd.DataFrame,
    initial_capital: float,
    transaction_cost_bps: float,
) -> BacktestResult:
    price_frame = prices[["date", "ticker", "daily_return"]].copy()
    all_dates = pd.DatetimeIndex(sorted(price_frame["date"].unique()))

    holdings_by_date: dict[pd.Timestamp, pd.DataFrame] = {}
    for date, group in selections.groupby("date"):
        holdings_by_date[pd.Timestamp(date)] = group[["ticker", "weight", "composite_score"]].copy()

    current_holdings = pd.DataFrame(columns=["ticker", "weight", "composite_score"])
    daily_records = []
    holding_records = []
    portfolio_value = initial_capital
    transaction_cost = transaction_cost_bps / 10000.0

    for current_date in all_dates:
        current_date = pd.Timestamp(current_date)
        if current_date in holdings_by_date:
            new_holdings = holdings_by_date[current_date].copy()
            turnover = 1.0 if current_holdings.empty else 0.5 * (
                current_holdings.set_index("ticker")["weight"]
                .sub(new_holdings.set_index("ticker")["weight"], fill_value=0)
                .abs()
                .sum()
            )
            portfolio_value *= 1 - turnover * transaction_cost
            current_holdings = new_holdings

        day_returns = price_frame[price_frame["date"] == current_date][["ticker", "daily_return"]]
        if not current_holdings.empty:
            merged = current_holdings.merge(day_returns, on="ticker", how="left")
            merged["daily_return"] = merged["daily_return"].fillna(0.0)
            portfolio_return = float((merged["weight"] * merged["daily_return"]).sum())
            holding_snapshot = merged.copy()
            holding_snapshot["date"] = current_date
            holding_records.append(holding_snapshot)
        else:
            portfolio_return = 0.0

        portfolio_value *= 1 + portfolio_return
        daily_records.append(
            {
                "date": current_date,
                "portfolio_return": portfolio_return,
                "portfolio_value": portfolio_value,
            }
        )

    equity_curve = pd.DataFrame(daily_records)
    holding_history = pd.concat(holding_records, ignore_index=True) if holding_records else pd.DataFrame()

    daily_returns = equity_curve["portfolio_return"]
    volatility = float(daily_returns.std() * np.sqrt(252)) if len(daily_returns) > 1 else 0.0
    annual_return = _annualized_return(daily_returns)
    sharpe = annual_return / volatility if volatility > 0 else 0.0
    metrics = {
        "total_return": float(equity_curve["portfolio_value"].iloc[-1] / initial_capital - 1),
        "annualized_return": float(annual_return),
        "annualized_volatility": volatility,
        "sharpe": float(sharpe),
        "max_drawdown": _max_drawdown(equity_curve["portfolio_value"]),
    }

    return BacktestResult(equity_curve=equity_curve, holdings=holding_history, metrics=metrics)
