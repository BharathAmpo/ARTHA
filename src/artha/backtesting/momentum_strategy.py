"""Walk-forward, cost-aware stock-selection baseline."""

from __future__ import annotations

import csv
import json
import math
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path

from artha.backtesting.costs import DeliveryCostModel


@dataclass(frozen=True, slots=True)
class StrategySummary:
    start_date: str
    end_date: str
    sessions: int
    selected_stocks: int
    lookback_sessions: int
    rebalance_events: int
    gross_return: float
    net_return: float
    maximum_drawdown: float
    total_cost_rupees: float
    total_two_way_turnover: float
    methodology: str


def _percentile_ranks(values: dict[str, float], *, reverse: bool = False) -> dict[str, float]:
    ordered = sorted(values, key=values.get, reverse=reverse)
    denominator = max(len(ordered) - 1, 1)
    return {symbol: 1.0 - rank / denominator for rank, symbol in enumerate(ordered)}


def run_walk_forward_strategy(
    *,
    features_path: Path,
    cost_model: DeliveryCostModel,
    output_root: Path,
    name: str = "momentum_25_monthly",
    selected_stocks: int = 25,
    lookback_sessions: int = 63,
    minimum_average_turnover: float = 10_000_000,
) -> StrategySummary:
    with features_path.open(newline="", encoding="utf-8") as handle:
        source = list(csv.DictReader(handle))
    if not source:
        raise ValueError(f"Feature dataset is empty: {features_path}")

    by_date: dict[str, dict[str, dict[str, float]]] = {}
    history: dict[str, list[dict[str, float | str]]] = {}
    for row in source:
        point = {
            "date": row["session_date"],
            "return": float(row["return_1d"]),
            "close": float(row["adjusted_close"]),
            "turnover": float(row["adjusted_close"]) * float(row["adjusted_volume"]),
        }
        by_date.setdefault(row["session_date"], {})[row["symbol"]] = point
        history.setdefault(row["symbol"], []).append(point)
    for points in history.values():
        points.sort(key=lambda item: str(item["date"]))

    dates = sorted(by_date)
    weights: dict[str, float] = {}
    gross_value = cost_model.capital_rupees
    net_value = cost_model.capital_rupees
    total_cost = 0.0
    total_turnover = 0.0
    rebalances = 0
    previous_month: str | None = None
    curve: list[dict[str, object]] = []
    decisions: list[dict[str, object]] = []
    peak = net_value
    maximum_drawdown = 0.0

    for session_date in dates:
        month = session_date[:7]
        rebalance_due = month != previous_month
        previous_month = month
        session_cost = 0.0
        turnover = 0.0
        if rebalance_due:
            candidates: dict[str, dict[str, float]] = {}
            for symbol in by_date[session_date]:
                prior = [point for point in history[symbol] if str(point["date"]) < session_date]
                if len(prior) < lookback_sessions:
                    continue
                window = prior[-lookback_sessions:]
                liquidity_window = prior[-20:]
                average_turnover = statistics.fmean(
                    float(point["turnover"]) for point in liquidity_window
                )
                if average_turnover < minimum_average_turnover:
                    continue
                returns = [float(point["return"]) for point in window]
                momentum = math.prod(1.0 + value for value in returns) - 1.0
                volatility = statistics.pstdev(returns[-20:]) * math.sqrt(252)
                closes = [float(point["close"]) for point in window]
                drawdown = closes[-1] / max(closes) - 1.0
                candidates[symbol] = {
                    "momentum": momentum,
                    "volatility": volatility,
                    "drawdown": drawdown,
                    "average_turnover": average_turnover,
                }
            if len(candidates) >= selected_stocks:
                momentum_rank = _percentile_ranks(
                    {symbol: values["momentum"] for symbol, values in candidates.items()},
                    reverse=True,
                )
                volatility_rank = _percentile_ranks(
                    {symbol: values["volatility"] for symbol, values in candidates.items()}
                )
                drawdown_rank = _percentile_ranks(
                    {symbol: values["drawdown"] for symbol, values in candidates.items()},
                    reverse=True,
                )
                scores = {
                    symbol: 0.60 * momentum_rank[symbol]
                    + 0.25 * volatility_rank[symbol]
                    + 0.15 * drawdown_rank[symbol]
                    for symbol in candidates
                }
                ranked = sorted(scores, key=scores.get, reverse=True)
                selected = set(ranked[:selected_stocks])
                target = {symbol: 1.0 / selected_stocks for symbol in selected}
                buy_weight = sum(
                    max(target.get(symbol, 0.0) - weights.get(symbol, 0.0), 0.0)
                    for symbol in set(target) | set(weights)
                )
                sell_weight = sum(
                    max(weights.get(symbol, 0.0) - target.get(symbol, 0.0), 0.0)
                    for symbol in set(target) | set(weights)
                )
                sold_symbols = sum(symbol not in target for symbol in weights)
                session_cost = cost_model.estimate(
                    buy_notional=net_value * buy_weight,
                    sell_notional=net_value * sell_weight,
                    sold_symbols=sold_symbols,
                )
                net_value -= session_cost
                total_cost += session_cost
                turnover = buy_weight + sell_weight
                total_turnover += turnover
                rebalances += 1
                weights = target
                for rank, symbol in enumerate(ranked, start=1):
                    values = candidates[symbol]
                    decisions.append(
                        {
                            "rebalance_date": session_date,
                            "symbol": symbol,
                            "rank": rank,
                            "selected": symbol in selected,
                            "score": scores[symbol],
                            **values,
                        }
                    )

        returns = by_date[session_date]
        available = {symbol: weight for symbol, weight in weights.items() if symbol in returns}
        portfolio_return = sum(
            weight * float(returns[symbol]["return"]) for symbol, weight in available.items()
        )
        gross_value *= 1.0 + portfolio_return
        net_value *= 1.0 + portfolio_return
        if available and 1.0 + portfolio_return != 0:
            weights = {
                symbol: weight * (1.0 + float(returns[symbol]["return"]))
                / (1.0 + portfolio_return)
                for symbol, weight in available.items()
            }
        peak = max(peak, net_value)
        maximum_drawdown = min(maximum_drawdown, net_value / peak - 1.0)
        curve.append(
            {
                "session_date": session_date,
                "portfolio_return": portfolio_return,
                "gross_wealth": gross_value / cost_model.capital_rupees,
                "net_wealth": net_value / cost_model.capital_rupees,
                "transaction_cost": session_cost,
                "two_way_turnover": turnover,
                "rebalanced": bool(session_cost),
                "positions": len(weights),
            }
        )

    summary = StrategySummary(
        start_date=dates[0],
        end_date=dates[-1],
        sessions=len(dates),
        selected_stocks=selected_stocks,
        lookback_sessions=lookback_sessions,
        rebalance_events=rebalances,
        gross_return=gross_value / cost_model.capital_rupees - 1.0,
        net_return=net_value / cost_model.capital_rupees - 1.0,
        maximum_drawdown=maximum_drawdown,
        total_cost_rupees=total_cost,
        total_two_way_turnover=total_turnover,
        methodology="63-session momentum 60%, inverse 20-session volatility 25%, drawdown 15%",
    )
    output_root.mkdir(parents=True, exist_ok=True)
    with (output_root / f"{name}.curve.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(curve[0]))
        writer.writeheader()
        writer.writerows(curve)
    with (output_root / f"{name}.decisions.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(decisions[0]))
        writer.writeheader()
        writer.writerows(decisions)
    (output_root / f"{name}.summary.json").write_text(
        json.dumps(asdict(summary), indent=2), encoding="utf-8"
    )
    return summary
