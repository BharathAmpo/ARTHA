# Risk management policy

Capital preservation has priority over profit optimization.

## Non-negotiable controls

- No revenge trading, martingale sizing, or increased risk solely to recover a loss.
- A model may recommend `NO TRADE`.
- Consecutive losses reduce or suspend exposure; they never automatically increase it.
- Reaching a configured daily loss limit stops new trading for that day.
- Significant drawdown suspends the affected strategy pending review.
- Missing, stale, or invalid market data blocks new simulated orders.
- Broker or execution-state uncertainty blocks new orders and triggers reconciliation.
- Resumption after suspension is gradual and requires validation.

Initial numerical limits remain undecided and must be tested before paper trading.

