from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    rng = np.random.default_rng(42)
    tickers = [f"STK{i:03d}" for i in range(1, 21)]
    dates = pd.bdate_range("2023-01-02", "2024-12-31")

    price_records = []
    fundamental_records = []

    for idx, ticker in enumerate(tickers):
        drift = 0.0002 + idx * 0.00002
        vol = 0.015 + (idx % 5) * 0.002
        returns = rng.normal(drift, vol, len(dates))
        close = 20 * np.cumprod(1 + returns)
        turnover = rng.uniform(8e5, 6e6, len(dates))
        pe_base = rng.uniform(8, 30)
        roe_base = rng.uniform(0.08, 0.28)

        for date, daily_return, price, amount in zip(dates, returns, close, turnover):
            price_records.append(
                {
                    "date": date,
                    "ticker": ticker,
                    "close": round(float(price), 4),
                    "daily_return": round(float(daily_return), 6),
                    "turnover": round(float(amount), 2),
                }
            )
            pe_ttm = max(3.0, pe_base + rng.normal(0, 1.5))
            roe = min(max(roe_base + rng.normal(0, 0.02), 0.01), 0.4)
            fundamental_records.append(
                {
                    "date": date,
                    "ticker": ticker,
                    "pe_ttm": round(float(pe_ttm), 4),
                    "roe": round(float(roe), 4),
                }
            )

    base_dir = Path(__file__).resolve().parents[1]
    data_dir = base_dir / "data" / "sample"
    data_dir.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(price_records).to_csv(data_dir / "prices.csv", index=False)
    pd.DataFrame(fundamental_records).to_csv(data_dir / "fundamentals.csv", index=False)
    print(f"Sample data written to {data_dir}")


if __name__ == "__main__":
    main()
