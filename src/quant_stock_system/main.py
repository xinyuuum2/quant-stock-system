from __future__ import annotations

import argparse

from quant_stock_system.backtest import run_backtest
from quant_stock_system.config import load_config
from quant_stock_system.data_loader import load_market_data
from quant_stock_system.factors import build_factor_frame, zscore_by_date
from quant_stock_system.reporting import print_metrics, save_outputs
from quant_stock_system.strategy import run_selection_strategy


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Quant stock selection system")
    parser.add_argument("--config", default="config/default.yaml", help="Path to YAML config")
    parser.add_argument("--output", default="outputs", help="Directory for result files")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config(args.config)

    market_data = load_market_data(
        price_file=config["data"]["price_file"],
        fundamentals_file=config["data"]["fundamentals_file"],
        benchmark_file=config["data"].get("benchmark_file"),
    )
    factor_frame = build_factor_frame(market_data.prices, market_data.fundamentals)
    factor_frame = zscore_by_date(factor_frame, list(config["strategy"]["factors"].keys()))

    strategy_result = run_selection_strategy(
        factor_frame=factor_frame,
        factor_weights=config["strategy"]["factors"],
        top_n=config["strategy"]["top_n"],
        min_price=config["universe"]["min_price"],
        min_avg_turnover=config["universe"]["min_avg_turnover"],
        rebalance_frequency=config["strategy"]["rebalance_frequency"],
        min_observed_trading_days=config["universe"].get("min_observed_trading_days", 60),
        exclude_suspension_proxy=config["universe"].get("exclude_suspension_proxy", True),
        exclude_limit_up=config["universe"].get("exclude_limit_up", True),
        exclude_limit_down=config["universe"].get("exclude_limit_down", True),
    )

    backtest_result = run_backtest(
        prices=market_data.prices,
        selections=strategy_result.selected,
        initial_capital=config["backtest"]["initial_capital"],
        transaction_cost_bps=config["backtest"]["transaction_cost_bps"],
    )

    print_metrics(backtest_result.metrics)
    save_outputs(args.output, backtest_result.equity_curve, strategy_result.selected)


if __name__ == "__main__":
    main()
