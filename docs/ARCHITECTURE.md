# System architecture

```text
Market and reference data
          |
          v
Collection -> validation -> versioned storage -> feature engineering
                                                   |
                    +------------------------------+---------------------------+
                    |                              |                           |
               Intraday engine                Swing engine              Investment engine
                    +------------------------------+---------------------------+
                                                   |
                                      Central risk management
                                                   |
                           Backtest -> paper trading -> controlled execution
                                                   |
                                      API, dashboard, monitoring
```

The initial implementation begins with end-of-day data, validation, feature engineering, and backtesting. Live data, Redis, TimescaleDB, FastAPI, Next.js, MLflow, and Zerodha integration will be introduced only when their phase begins.

## Canonical daily candle

Provider records are normalized to exchange, symbol, series, session date, OHLC prices, previous close, volume, trade count, and source. Validation rejects non-positive prices, negative counts, inconsistent OHLC ranges, and report dates that do not match the requested trading session.

The series field is retained rather than forcing `EQ`. Universe members may include REIT units (`RR`) or temporarily trade in another series such as `BE`; strategy eligibility rules will handle those distinctions explicitly later.

