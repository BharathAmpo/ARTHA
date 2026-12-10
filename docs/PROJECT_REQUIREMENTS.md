# Project requirements

## Mission

Build a personal AI-assisted quantitative research platform that identifies and evaluates opportunities in Indian equities across intraday, swing, and long-term horizons.

## MVP scope

The first usable research prototype will:

1. Collect and validate historical end-of-day market data.
2. Store reproducible datasets with source and collection metadata.
3. Calculate returns, volatility, and selected technical features without look-ahead leakage.
4. Backtest baseline strategies with fees, taxes, slippage, and liquidity assumptions.
5. Compare strategies with appropriate benchmarks.
6. Produce explainable research signals, including `NO TRADE`.
7. Enforce central risk limits independently of model predictions.

The initial current research universe is Nifty 500. Each downloaded constituent list is stored as a dated snapshot. Historical backtests must not assume that the latest snapshot represents membership on earlier dates.

Strategy results will be compared separately with Nifty 50, Nifty Midcap 100, and Nifty Smallcap 100. Where available, total-return variants should be preferred because they include distributions that price indices omit.

## Explicitly out of scope for the MVP

- Real-money order placement
- Fully automated execution
- Leverage, futures, and options
- Claims or guarantees of profitability
- Paid data or infrastructure without explicit approval
- Deep learning before baseline models and evaluation are reliable

## Strategy separation

Intraday, swing, and long-term engines must have independent targets, features, models, validation, performance records, and capital limits. Shared data must be aligned to the information that was available at each historical decision time.

## Mandatory quality requirements

- Chronological train/validation/test splits
- No future-data leakage
- Reproducible datasets and experiments
- Realistic transaction costs and execution assumptions
- Benchmark comparison
- Explainable decisions and auditable logs
- Paper trading before any controlled broker integration
- Human override and emergency shutdown

