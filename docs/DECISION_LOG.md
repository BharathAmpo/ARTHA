# Decision log

## 2026-12-08 — Project foundation

- ARTHA is a research-first platform, not a guaranteed-profit system.
- Indian cash equities are the initial market.
- Intraday, swing, and long-term strategies remain independent.
- Real-money trading, leverage, and F&O are outside the initial scope.
- Risk controls are independent of model outputs.
- The local environment begins with installed Python 3.13.9, while project metadata supports Python 3.12 and 3.13. ML dependency compatibility will be checked before choosing the long-term development interpreter.
- Dependencies will be introduced phase by phase instead of installing the complete proposed stack immediately.

## 2026-12-08 — Initial end-of-day data source

- Use NSE's official full daily equity report as the first end-of-day source.
- Keep the provider behind a project-owned interface so it can be replaced or supplemented.
- Persist raw source material separately from canonical validated data in later work.
- Treat the configured symbols as a starter watchlist, not a historical constituent universe. Training on today's constituents across past dates would create survivorship bias.
- Preserve all traded series in the exchange report. Nifty 500 currently includes REITs in `RR`, and equities can temporarily move from `EQ` to the trade-to-trade `BE` series.
- The adapter was smoke-tested against the official 2026-12-04 report and validated 2,787 `EQ`-series candles.

## 2026-12-08 — Initial equity universe

- Use Nifty 500 as ARTHA's initial current research universe.
- Import constituents from the official NSE Indices file and preserve dated snapshots.
- Do not use the current Nifty 500 list as historical membership; historical membership remains a separate data requirement.
- Use Nifty 50, Nifty Midcap 100, and Nifty Smallcap 100 as separate performance benchmarks, preferring total-return variants when suitable data is available.
- The first official snapshot was captured on 2026-12-08 and validated at exactly 500 unique constituents.

## 2026-12-08 — Exchange-session planning

- A weekday-only calendar is insufficient because NSE may hold special weekend sessions.
- Apply explicit exchange-session exceptions for holidays and Muhurat trading.
- Reject any report whose embedded trading date differs from the requested date; NSE archive endpoints may return the previous report for a holiday.

## 2026-12-08 — Corporate-action adjustment

- Preserve raw exchange candles unchanged and create a separate adjusted dataset.
- Record the announcement date, ex-date, ratio, action type, and source for every adjustment.
- Adjust pre-action OHLC prices downward and volume upward by the split/bonus factor; adjust the ex-date previous close to maintain return continuity.
- Verified 1:1 bonus events for CONCORDBIO on 2026-11-04 and TECHM on 2026-11-30.
- The rolling one-year ledger preserves all 659 current-universe NSE events, while only 13 bonuses and 5 splits alter historical OHLCV candles.
- Dividend, rights, merger, demerger, and other notices remain in the audit ledger; they are not passed through a split/bonus adjustment formula.
- Announcement dates for price-adjusting events come from NSE corporate announcements, existing official-source records, or an official NSE listing circular.

## 2026-12-08 — First non-AI baseline

- Use a daily equal-weight return across available Nifty 500 constituents as the first portfolio baseline.
- Produce a simple compounded period-return ranking as a transparent momentum reference.
- Label one-month annualization and current-constituent analysis as pipeline validation, not strategy evidence.
- Future models must be evaluated against simple baselines after transaction costs and historical-membership issues are addressed.

## 2026-12-08 — Benchmark and dashboard data

- Prefer gross total-return indices so reinvested distributions are represented. The automated TRI page endpoint currently returns an HTML protection page, so use official NSE daily price-index reports without bypassing the protection and label the temporary limitation explicitly.
- Use Nifty 50, Nifty Midcap 100, and Nifty Smallcap 100 as the first external benchmarks.
- Generate the dashboard snapshot from validated project outputs instead of manually maintaining performance values in the page.

## 2026-12-08 — Costs and rebalancing

- Use a hypothetical ₹1 crore research portfolio for the 500-stock equal-weight baseline; this is not representative of the user's ₹5,000 monthly budget.
- Configure all rates outside code and date the charge profile because taxes and broker fees can change.
- Include delivery STT, NSE transaction charges, SEBI turnover fees, GST, buy-side stamp duty, sell-side DP charges, and a conservative 5 bps slippage assumption per side.
- Compare buy-and-hold after initial allocation with periodic equal-weight rebalancing; record turnover and all costs.

## 2026-12-09 — Point-in-time Nifty 500 membership

- Reconstruct the one-year universe backward from the dated official 500-constituent snapshot using the March 30 and September 30 periodic reviews and the May 12 event-driven replacement.
- Select one candle per eligible constituent using its declared series first, followed by controlled EQ, BE, BZ, RR, and IV fallbacks.
- Treat official membership changes as portfolio turnover in cost simulations; do not infer membership changes from a temporarily absent candle.

