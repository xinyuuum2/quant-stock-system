from __future__ import annotations

import argparse
import time
from pathlib import Path

import akshare as ak
import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch A-share data with AKShare")
    parser.add_argument("--start", default="20240101", help="Start date in YYYYMMDD")
    parser.add_argument("--end", default="20260502", help="End date in YYYYMMDD")
    parser.add_argument("--output-dir", default="data/akshare", help="Directory for normalized CSV output")
    parser.add_argument("--offset", type=int, default=0, help="Skip the first N stocks in the universe before fetching")
    parser.add_argument("--max-stocks", type=int, default=30, help="Maximum number of stocks to fetch for a trial run")
    parser.add_argument("--pause", type=float, default=0.3, help="Pause between requests in seconds")
    parser.add_argument("--exclude-st", action="store_true", help="Exclude ST stocks from the universe")
    parser.add_argument("--use-fundamentals", action="store_true", help="Try to enrich data with valuation and ROE fields")
    parser.add_argument("--checkpoint-every", type=int, default=20, help="Write partial CSV files every N successful tickers")
    parser.add_argument("--retries", type=int, default=2, help="Retry count for each ticker")
    return parser.parse_args()


def _get_universe(offset: int, max_stocks: int, exclude_st: bool) -> pd.DataFrame:
    sh = ak.stock_info_sh_name_code(symbol="主板A股").rename(columns={"证券代码": "ticker", "证券简称": "name"})
    sh = sh[["ticker", "name"]]
    sz = ak.stock_info_sz_name_code(symbol="A股列表").rename(columns={"A股代码": "ticker", "A股简称": "name"})
    sz = sz[["ticker", "name"]]
    universe = pd.concat([sh, sz], ignore_index=True).drop_duplicates(subset=["ticker"])
    universe["ticker"] = universe["ticker"].astype(str).str.zfill(6)
    universe["name"] = universe["name"].astype(str).str.strip()
    if exclude_st:
        universe = universe[~universe["name"].str.contains("ST", na=False)]
    return universe.iloc[offset : offset + max_stocks].reset_index(drop=True)


def _fetch_price_history(ticker: str, start: str, end: str) -> pd.DataFrame:
    exchange_prefix = "sh" if ticker.startswith(("600", "601", "603", "605", "688", "689", "900")) else "sz"
    history = ak.stock_zh_a_daily(symbol=f"{exchange_prefix}{ticker}", start_date=start, end_date=end, adjust="qfq")
    if history.empty:
        return pd.DataFrame()

    history = history.rename(columns={"amount": "trading_amount"})
    history["date"] = pd.to_datetime(history["date"])
    history["ticker"] = ticker
    history["close"] = pd.to_numeric(history["close"], errors="coerce")
    history["trading_amount"] = pd.to_numeric(history["trading_amount"], errors="coerce")
    history["daily_return"] = history["close"].pct_change()
    return history[["date", "ticker", "close", "daily_return", "trading_amount"]].rename(
        columns={"trading_amount": "turnover"}
    ).dropna()


def _fetch_spot_snapshot() -> pd.DataFrame:
    spot = ak.stock_zh_a_spot_em()
    spot = spot.rename(
        columns={
            "代码": "ticker",
            "名称": "name",
            "最新价": "latest_price",
            "市盈率-动态": "pe_ttm",
            "市净率": "pb",
            "总市值": "market_cap",
        }
    )
    spot["ticker"] = spot["ticker"].astype(str).str.zfill(6)
    return spot[["ticker", "name", "latest_price", "pe_ttm", "pb", "market_cap"]]


def _extract_roe_column(frame: pd.DataFrame) -> str | None:
    candidates = [column for column in frame.columns if "净资产收益率" in column or column.upper() == "ROE"]
    return candidates[0] if candidates else None


def _fetch_quarterly_roe(ticker: str) -> pd.DataFrame:
    indicators = ak.stock_financial_analysis_indicator(symbol=ticker)
    if indicators.empty:
        return pd.DataFrame(columns=["date", "ticker", "roe"])

    date_column = "日期" if "日期" in indicators.columns else indicators.columns[0]
    roe_column = _extract_roe_column(indicators)
    if roe_column is None:
        return pd.DataFrame(columns=["date", "ticker", "roe"])

    quarterly = indicators[[date_column, roe_column]].copy()
    quarterly.columns = ["date", "roe"]
    quarterly["date"] = pd.to_datetime(quarterly["date"], errors="coerce")
    quarterly["roe"] = pd.to_numeric(quarterly["roe"], errors="coerce") / 100.0
    quarterly["ticker"] = ticker
    return quarterly.dropna().sort_values("date")


def _build_daily_fundamentals(
    prices: pd.DataFrame,
    universe: pd.DataFrame,
    spot: pd.DataFrame,
    quarterly_map: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    fundamentals = []
    spot_map = universe.merge(spot, on=["ticker", "name"], how="left")

    for ticker, price_group in prices.groupby("ticker", sort=False):
        ticker_info = spot_map[spot_map["ticker"] == ticker]
        pe_ttm = ticker_info["pe_ttm"].iloc[0] if not ticker_info.empty else None
        quarterly = quarterly_map.get(ticker, pd.DataFrame(columns=["date", "roe", "ticker"]))

        base = price_group[["date", "ticker"]].copy()
        base["pe_ttm"] = pd.to_numeric(pe_ttm, errors="coerce")

        if quarterly.empty:
            base["roe"] = pd.NA
        else:
            merged = pd.merge_asof(
                base.sort_values("date"),
                quarterly[["date", "roe"]].sort_values("date"),
                on="date",
                direction="backward",
            )
            base["roe"] = merged["roe"]

        fundamentals.append(base)

    return pd.concat(fundamentals, ignore_index=True)


def _write_outputs(
    output_dir: Path,
    price_frames: list[pd.DataFrame],
    universe: pd.DataFrame,
    spot_snapshot: pd.DataFrame,
    quarterly_map: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not price_frames:
        raise RuntimeError("No price data fetched from AKShare")

    prices = pd.concat(price_frames, ignore_index=True)
    prices = prices.sort_values(["date", "ticker"]).reset_index(drop=True)
    fundamentals = _build_daily_fundamentals(prices, universe, spot_snapshot, quarterly_map)
    fundamentals = fundamentals.sort_values(["date", "ticker"]).reset_index(drop=True)

    output_dir.mkdir(parents=True, exist_ok=True)
    prices.to_csv(output_dir / "prices.csv", index=False)
    fundamentals.to_csv(output_dir / "fundamentals.csv", index=False)
    return prices, fundamentals


def main() -> None:
    args = parse_args()
    universe = _get_universe(offset=args.offset, max_stocks=args.max_stocks, exclude_st=args.exclude_st)
    output_dir = Path(args.output_dir)
    spot_snapshot = pd.DataFrame(columns=["ticker", "name", "latest_price", "pe_ttm", "pb", "market_cap"])
    if args.use_fundamentals:
        try:
            spot_snapshot = _fetch_spot_snapshot()
        except Exception as exc:  # noqa: BLE001
            print(f"Spot snapshot fetch failed, continuing without valuation fields: {exc}")

    price_frames = []
    quarterly_map: dict[str, pd.DataFrame] = {}
    success_count = 0
    failure_count = 0

    total = len(universe)
    for index, row in enumerate(universe.itertuples(index=False), start=1):
        ticker = row.ticker
        name = row.name
        print(f"[{index}/{total}] Fetching {ticker} {name}")

        history = pd.DataFrame()
        last_error: Exception | None = None
        for attempt in range(1, args.retries + 2):
            try:
                history = _fetch_price_history(ticker=ticker, start=args.start, end=args.end)
                if not history.empty:
                    break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                print(f"  attempt {attempt} failed for {ticker}: {exc}")
                time.sleep(args.pause)

        if history.empty:
            failure_count += 1
            print(f"  skipped {ticker}; no price data returned")
            if last_error is not None:
                print(f"  last error: {last_error}")
        else:
            price_frames.append(history)
            success_count += 1
            print(f"  ok {ticker}; rows={len(history)} success={success_count} failure={failure_count}")

        if args.use_fundamentals:
            try:
                quarterly_map[ticker] = _fetch_quarterly_roe(ticker)
            except Exception as exc:  # noqa: BLE001
                print(f"Quarterly indicator fetch failed for {ticker}: {exc}")
                quarterly_map[ticker] = pd.DataFrame(columns=["date", "ticker", "roe"])
        else:
            quarterly_map[ticker] = pd.DataFrame(columns=["date", "ticker", "roe"])

        if success_count > 0 and success_count % args.checkpoint_every == 0:
            prices, fundamentals = _write_outputs(output_dir, price_frames, universe, spot_snapshot, quarterly_map)
            print(
                f"Checkpoint written: tickers={prices['ticker'].nunique()} "
                f"rows={len(prices)} failures={failure_count}"
            )

        time.sleep(args.pause)

    prices, fundamentals = _write_outputs(output_dir, price_frames, universe, spot_snapshot, quarterly_map)

    print(f"Saved prices to {output_dir / 'prices.csv'}")
    print(f"Saved fundamentals to {output_dir / 'fundamentals.csv'}")
    print(f"Tickers fetched: {prices['ticker'].nunique()}")
    print(f"Rows: prices={len(prices)}, fundamentals={len(fundamentals)}")
    print(f"Success count: {success_count}")
    print(f"Failure count: {failure_count}")


if __name__ == "__main__":
    main()
