# 实用量化选股系统 Starter

这是一个从零起步、可直接运行的量化选股系统骨架，目标不是只做研究脚本，而是搭出一个后续能继续扩展的数据化选股底座。

## 当前能力

- 基于本地 CSV 数据读取行情与基本面
- 计算常用基础因子
  - 20日动量
  - 60日动量
  - 盈利收益率（`1 / PE`）
  - ROE
  - 低波动
- 横截面 z-score 标准化 + 加权总分
- 月频调仓
- 简单双边交易成本回测
- 导出净值曲线与每次调仓选股结果

## 项目结构

```text
Codex_project/
├── config/
│   └── default.yaml
├── data/
│   └── sample/
├── scripts/
│   └── generate_sample_data.py
├── src/
│   └── quant_stock_system/
│       ├── backtest.py
│       ├── config.py
│       ├── data_loader.py
│       ├── factors.py
│       ├── main.py
│       ├── reporting.py
│       └── strategy.py
└── requirements.txt
```

## 快速开始

1. 生成示例数据

```bash
python3 scripts/generate_sample_data.py
```

2. 运行策略

```bash
PYTHONPATH=src python3 -m quant_stock_system.main --config config/default.yaml --output outputs
```

3. 查看输出

- `outputs/equity_curve.csv`
- `outputs/selected_stocks.csv`

## 接入 AKShare 真实 A 股数据

1. 安装依赖

```bash
pip3 install -r requirements.txt
```

2. 抓取一批 A 股样本数据

```bash
python3 scripts/fetch_akshare_data.py --start 20240101 --end 20260502 --max-stocks 30 --exclude-st
```

3. 用真实数据跑策略

```bash
PYTHONPATH=src python3 -m quant_stock_system.main --config config/akshare.yaml --output outputs/akshare
```

4. 查看结果

- `data/akshare/prices.csv`
- `data/akshare/fundamentals.csv`
- `outputs/akshare/equity_curve.csv`
- `outputs/akshare/selected_stocks.csv`

## 当前已加入的交易约束近似

- 最低价格过滤
- 20日平均成交额过滤
- 最少观察交易日过滤：默认 `60` 天
- 停牌代理过滤：`turnover <= 0`
- 涨停代理过滤：`daily_return >= 9.8%`
- 跌停代理过滤：`daily_return <= -9.8%`

说明：
- 这些约束是基于当前 AKShare 价格数据可获得字段做的近似，不是交易所级别的精确成交可达性模型
- 尤其“上市天数”当前使用的是样本内已观察交易天数，而不是交易所真实上市日期

## 这版 AKShare 接入的边界

- 日线价格来自 `stock_zh_a_hist()`
- 股票列表来自 `stock_info_a_code_name()`
- 最新估值快照来自 `stock_zh_a_spot_em()`
- 季度财务指标来自 `stock_financial_analysis_indicator()`
- 当前为了先把真实数据链路跑通，`pe_ttm` 使用的是最新快照值，`roe` 使用季度指标前向填充
- 所以它已经适合研究和系统联调，但还不能视为严格无未来函数的正式实盘回测数据集

## 真实落地时建议的下一步

1. 接真实数据源
   - A股可先接 TuShare / AkShare
   - 港美股可接 Polygon / Alpaca / IBKR / Yahoo 作为研究数据
2. 扩展股票池规则
   - 停牌过滤
   - ST / 北交所 / 科创板规则
   - 上市天数限制
3. 强化回测真实性
   - 使用调仓日下一交易日成交
   - 涨跌停与成交量约束
   - 滑点、冲击成本、容量限制
4. 做参数管理与实验记录
   - 按策略版本保存配置
   - 输出回测报告和因子表现
5. 接入实盘执行
   - 由选股结果生成目标持仓
   - 对接券商 API 或人工下单流程

## 一个重要提醒

这套 starter 更像“可持续演进的工程底座”，不是直接拿来实盘的成品。真正实盘前，最关键的是补齐数据质量、交易约束、风控和监控告警。
