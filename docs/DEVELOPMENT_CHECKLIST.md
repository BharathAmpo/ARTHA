# Development checklist

## Completed

- [x] Create the local ARTHA project directory
- [x] Initialize the Python package foundation
- [x] Document the preliminary requirements
- [x] Document the preliminary architecture
- [x] Document the risk principles
- [x] Establish an automated test foundation
- [x] Define the canonical end-of-day candle schema
- [x] Create a replaceable daily market-data provider contract
- [x] Implement and test the first official NSE daily-report adapter
- [x] Define a starter watchlist and benchmark set
- [x] Select Nifty 500 as the initial current research universe
- [x] Implement a dated official Nifty 500 constituent importer
- [x] Capture and validate the first official 500-constituent snapshot
- [x] Configure Nifty 50, Midcap 100, and Smallcap 100 benchmarks
- [x] Add resumable monthly end-of-day backfill planning
- [x] Add a 2 GB free-space safety floor
- [x] Preserve downloaded source reports alongside canonical data
- [x] Add cached-date skipping and a backfill manifest

## Next

- [x] Reconstruct 2026 historical Nifty 500 membership from official index changes
- [x] Support RR, BE, and BZ constituent candles without duplicate symbol/session rows
- [x] Complete and inspect the November 2026 Nifty 500 backfill
- [x] Capture missing current-universe symbols by trading session
- [x] Implement daily candle return, gap, range, volume, volatility, moving-average, and drawdown features
- [x] Add machine-readable and human-readable monthly quality reports
- [x] Add a sourced point-in-time corporate-action ledger
- [x] Implement auditable bonus and split adjustments without modifying raw candles
- [x] Implement an equal-weight Nifty 500 baseline
- [x] Add cumulative return, volatility, drawdown, and return-distribution summaries
- [x] Add a simple non-AI momentum ranking
- [x] Implement official NSE Indices total-return benchmark ingestion
- [x] Add a generated JSON snapshot for the local dashboard
- [x] Add configurable Indian equity-delivery transaction costs
- [x] Add buy-and-hold and periodic equal-weight rebalancing simulation
- [x] Model turnover, slippage, taxes, exchange fees, and DP charges
- [x] Add a resumable custom-range backfill command
- [x] Complete and validate the first rolling one-year Nifty 500 backfill
- [x] Build and validate the one-year official NSE corporate-action ledger
- [x] Create the one-year split/bonus-adjusted candle dataset
- [x] Run the adjusted one-year baseline and realistic cost scenarios
- [x] Add the official Nifty 500 price index to one-year benchmark comparisons
- [x] Add selectable 1D, 1W, 1M, 3M, 6M, 1Y, and custom dashboard chart ranges
- [ ] Decide Python 3.12 versus 3.13 after dependency compatibility checks
- [ ] Research and compare historical data providers
- [ ] Verify current Zerodha Kite pricing, permissions, and historical-data limitations
- [ ] Evaluate whether TradingView adds value to paper trading
- [ ] Extend schemas with instrument identity and corporate actions
- [ ] Define transaction-cost assumptions
- [ ] Define initial risk-limit candidates
- [x] Download and validate the first live NSE daily report (2,787 EQ-series candles for 2026-12-04)

