"""Equal-weight portfolio baseline and simple momentum ranking."""

from __future__ import annotations

import csv
import json
import math
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class BaselineSummary:
    start_date: str
    end_date: str
    sessions: int
    symbols: int
    cumulative_return: float
    annualized_return: float
    annualized_volatility: float
    maximum_drawdown: float
    positive_sessions: int
    negative_sessions: int
    best_session_return: float
    worst_session_return: float
    median_stock_return: float
    winning_stocks: int
    losing_stocks: int


def _compound(returns: list[float]) -> float:
    wealth = 1.0
    for value in returns:
        wealth *= 1.0 + value
    return wealth - 1.0


def _maximum_drawdown(wealth: list[float]) -> float:
    peak = wealth[0]
    maximum = 0.0
    for value in wealth:
        peak = max(peak, value)
        maximum = min(maximum, value / peak - 1.0)
    return maximum


def build_baseline(input_path: Path, output_root: Path, stem: str) -> BaselineSummary:
    with input_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"Input dataset is empty: {input_path}")
    required = {"session_date", "symbol", "return_1d"}
    missing = required.difference(rows[0])
    if missing:
        raise ValueError(f"Feature dataset missing fields: {sorted(missing)}")

    by_session: dict[str, list[float]] = defaultdict(list)
    by_symbol: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        if row["return_1d"] == "":
            continue
        value = float(row["return_1d"])
        by_session[row["session_date"]].append(value)
        by_symbol[row["symbol"]].append(value)
    if not by_session or not by_symbol:
        raise ValueError("Feature dataset has no usable returns")

    session_dates = sorted(by_session)
    portfolio_returns = [statistics.fmean(by_session[day]) for day in session_dates]
    wealth: list[float] = []
    value = 1.0
    for daily_return in portfolio_returns:
        value *= 1.0 + daily_return
        wealth.append(value)

    stock_returns = {symbol: _compound(values) for symbol, values in by_symbol.items()}
    rankings = sorted(stock_returns.items(), key=lambda item: item[1], reverse=True)
    cumulative_return = wealth[-1] - 1.0
    sessions = len(session_dates)
    annualized_return = (1.0 + cumulative_return) ** (252 / sessions) - 1.0
    annualized_volatility = (
        statistics.stdev(portfolio_returns) * math.sqrt(252)
        if len(portfolio_returns) > 1
        else 0.0
    )
    summary = BaselineSummary(
        start_date=session_dates[0],
        end_date=session_dates[-1],
        sessions=sessions,
        symbols=len(by_symbol),
        cumulative_return=cumulative_return,
        annualized_return=annualized_return,
        annualized_volatility=annualized_volatility,
        maximum_drawdown=_maximum_drawdown(wealth),
        positive_sessions=sum(value > 0 for value in portfolio_returns),
        negative_sessions=sum(value < 0 for value in portfolio_returns),
        best_session_return=max(portfolio_returns),
        worst_session_return=min(portfolio_returns),
        median_stock_return=statistics.median(stock_returns.values()),
        winning_stocks=sum(value > 0 for value in stock_returns.values()),
        losing_stocks=sum(value < 0 for value in stock_returns.values()),
    )

    output_root.mkdir(parents=True, exist_ok=True)
    with (output_root / f"{stem}.equity_curve.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["session_date", "equal_weight_return", "wealth_index"],
        )
        writer.writeheader()
        for day, daily_return, wealth_value in zip(
            session_dates, portfolio_returns, wealth, strict=True
        ):
            writer.writerow(
                {
                    "session_date": day,
                    "equal_weight_return": daily_return,
                    "wealth_index": wealth_value,
                }
            )

    with (output_root / f"{stem}.momentum.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=["rank", "symbol", "period_return"])
        writer.writeheader()
        for rank, (symbol, period_return) in enumerate(rankings, start=1):
            writer.writerow(
                {"rank": rank, "symbol": symbol, "period_return": period_return}
            )

    (output_root / f"{stem}.summary.json").write_text(
        json.dumps(asdict(summary), indent=2), encoding="utf-8"
    )
    top_five = rankings[:5]
    bottom_five = rankings[-5:]
    report_lines = [
        f"# Baseline analysis — {stem}",
        "",
        "## Equal-weight Nifty 500",
        "",
        f"- Period: {summary.start_date} to {summary.end_date}",
        f"- Sessions: {summary.sessions}",
        f"- Stocks: {summary.symbols}",
        f"- Cumulative return: {summary.cumulative_return:.2%}",
        f"- Annualized return (short-sample extrapolation): {summary.annualized_return:.2%}",
        f"- Annualized volatility: {summary.annualized_volatility:.2%}",
        f"- Maximum drawdown: {summary.maximum_drawdown:.2%}",
        f"- Positive/negative sessions: {summary.positive_sessions}/{summary.negative_sessions}",
        f"- Best/worst session: {summary.best_session_return:.2%} / {summary.worst_session_return:.2%}",
        f"- Median individual-stock return: {summary.median_stock_return:.2%}",
        f"- Winning/losing stocks: {summary.winning_stocks}/{summary.losing_stocks}",
        "",
        "## Top five period returns",
        "",
        *(f"- {symbol}: {value:.2%}" for symbol, value in top_five),
        "",
        "## Bottom five period returns",
        "",
        *(f"- {symbol}: {value:.2%}" for symbol, value in bottom_five),
        "",
        "## Limitations",
        "",
        "- This is a pipeline-validation sample, not evidence of a durable strategy.",
        "- It uses a current Nifty 500 snapshot and therefore is not a historical-membership backtest.",
        "- Equal weighting ignores transaction costs, liquidity, rebalancing, taxes, and capacity.",
        f"- The annualized return extrapolates {summary.sessions} sessions and should not guide investment decisions.",
    ]
    (output_root / f"{stem}.report.md").write_text(
        "\n".join(report_lines) + "\n", encoding="utf-8"
    )
    return summary

