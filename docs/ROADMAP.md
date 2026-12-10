# Development roadmap

## Phase 0 — Foundation

Requirements, architecture, risk policy, repository, environment, testing standards, and data-provider research.

## Phase 1 — Data engineering

Historical end-of-day prices, instrument universe, validation, metadata, and storage.

## Phase 2 — Feature engineering

Returns, volatility, liquidity, technical indicators, and point-in-time fundamental features.

## Phase 3 — Backtesting and risk

Execution simulator, transaction costs, benchmarks, position sizing, and loss limits.

## Phase 4 — Baseline ML

Simple regression/classification baselines followed by tree models, using walk-forward evaluation.

## Phase 5 — Strategy research

Separate long-term, swing, and intraday experiments. Intraday work depends on suitable historical intraday data.

## Phase 6 — Application

FastAPI services, research dashboard, experiment and signal views.

After the first model is trained, add a Results page that defaults to the latest available trading session and lets the user select an earlier session. Save each session’s stock rankings and model scores as generated. Show realized returns over the prediction window and benchmark results once that window has closed. Mark outcomes as pending until then, and show when the selected date has no saved results.

## Phase 7 — Paper trading

Live observation, simulated execution, reconciliation, monitoring, and sustained validation.

## Phase 8 — Controlled integration

Broker connectivity and advanced models only after explicit approval and successful validation.

If the cash-equity model shows consistent performance after costs on held-out data and in paper trading, explore futures and options (F&O) and other trading setups as separate research experiments. Assess data availability and model contract expiry, liquidity, margin, and execution costs before running derivatives backtests.

## Pending dashboard drill-downs

- Operations → Combined ledger rows. Make the count open the full historical membership change log. Show the effective date, removed and added symbols, and a link to the official NSE notice wherever recorded. For ticker changes sourced from daily reports, show the recorded provenance.
- Data Health → Extreme Moves Flagged. Make the count open the flags for the active dataset. Show the symbol, session date, detected return, and any recorded adjustment or review classification. Calculate the list and count from the same dataset.
 
## Future enhancement — Ask ARTHA

After the first model is fully developed and validated, add a private, read-only chat to the dashboard for personal use. It should answer questions about model rankings, charts, backtests, and data quality using ARTHA’s saved results and Project Notes, with links to the relevant dashboard views or reports.

