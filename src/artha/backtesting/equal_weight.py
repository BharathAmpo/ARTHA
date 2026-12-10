"""Equal-weight portfolio simulation with explicit rebalancing costs."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from artha.backtesting.costs import DeliveryCostModel
from artha.market_data.backfill import load_universe_symbols
from artha.universe.history import memberships_by_session


@dataclass(frozen=True, slots=True)
class CostAwareSummary:
    start_date: str
    end_date: str
    sessions: int
    symbols: int
    source_symbols: int
    excluded_incomplete_symbols: int
    universe_method: str
    membership_change_events: int
    rebalance_every_sessions: int | None
    starting_capital: float
    ending_value_gross: float
    ending_value_net: float
    gross_return: float
    net_return: float
    total_cost_rupees: float
    total_cost_return_drag: float
    total_two_way_turnover: float
    rebalance_events: int


def simulate_equal_weight(
    *,
    features_path: Path,
    cost_model: DeliveryCostModel,
    output_root: Path,
    name: str,
    rebalance_every_sessions: int | None,
    universe_path: Path | None = None,
    membership_changes_path: Path | None = None,
) -> CostAwareSummary:
    with features_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"Feature dataset is empty: {features_path}")
    by_date: dict[str, dict[str, float]] = {}
    for row in rows:
        by_date.setdefault(row["session_date"], {})[row["symbol"]] = float(row["return_1d"])
    dates = sorted(by_date)
    if universe_path is not None and membership_changes_path is not None:
        membership = memberships_by_session(
            current_symbols=load_universe_symbols(universe_path),
            sessions=tuple(date.fromisoformat(day) for day in dates),
            changes_path=membership_changes_path,
        )
        by_date = {
            day: {
                symbol: by_date[day].get(symbol, 0.0)
                for symbol in membership[date.fromisoformat(day)]
            }
            for day in dates
        }
    source_symbols = {symbol for returns in by_date.values() for symbol in returns}
    if not source_symbols:
        raise ValueError("No symbols are available for simulation")
    if rebalance_every_sessions is not None and rebalance_every_sessions <= 0:
        raise ValueError("Rebalance interval must be positive or None")

    first_symbols = sorted(by_date[dates[0]])
    target_weight = 1.0 / len(first_symbols)
    weights = {symbol: target_weight for symbol in first_symbols}
    gross_value = cost_model.capital_rupees
    initial_cost = cost_model.estimate(
        buy_notional=cost_model.capital_rupees,
        sell_notional=0,
        sold_symbols=0,
    )
    net_value = cost_model.capital_rupees - initial_cost
    total_cost = initial_cost
    total_turnover = 1.0
    rebalance_events = 1
    membership_change_events = 0
    curve: list[dict[str, object]] = []

    for index, session_date in enumerate(dates, start=1):
        returns = by_date[session_date]
        active_symbols = sorted(returns)
        session_cost = 0.0
        turnover = 0.0
        if set(active_symbols) != set(weights):
            target_weight = 1.0 / len(active_symbols)
            buy_weight = sum(
                max(target_weight - weights.get(symbol, 0.0), 0.0)
                for symbol in active_symbols
            )
            sell_weight = sum(
                max(weight - (target_weight if symbol in returns else 0.0), 0.0)
                for symbol, weight in weights.items()
            )
            sold_symbols = sum(
                weight > (target_weight if symbol in returns else 0.0)
                for symbol, weight in weights.items()
            )
            session_cost = cost_model.estimate(
                buy_notional=net_value * buy_weight,
                sell_notional=net_value * sell_weight,
                sold_symbols=sold_symbols,
            )
            net_value -= session_cost
            turnover = buy_weight + sell_weight
            total_turnover += turnover
            total_cost += session_cost
            rebalance_events += 1
            membership_change_events += 1
            weights = {symbol: target_weight for symbol in active_symbols}
        portfolio_return = sum(weights[symbol] * returns[symbol] for symbol in active_symbols)
        gross_value *= 1.0 + portfolio_return
        net_value *= 1.0 + portfolio_return
        post_return_weights = {
            symbol: weights[symbol] * (1.0 + returns[symbol]) / (1.0 + portfolio_return)
            for symbol in active_symbols
        }
        rebalance_due = (
            rebalance_every_sessions is not None
            and index % rebalance_every_sessions == 0
            and index < len(dates)
        )
        if rebalance_due:
            target_weight = 1.0 / len(active_symbols)
            buy_weight = sum(
                max(target_weight - post_return_weights[symbol], 0.0)
                for symbol in active_symbols
            )
            sell_weight = sum(
                max(post_return_weights[symbol] - target_weight, 0.0)
                for symbol in active_symbols
            )
            sold_symbols = sum(
                post_return_weights[symbol] > target_weight for symbol in active_symbols
            )
            rebalance_cost = cost_model.estimate(
                buy_notional=net_value * buy_weight,
                sell_notional=net_value * sell_weight,
                sold_symbols=sold_symbols,
            )
            net_value -= rebalance_cost
            session_cost += rebalance_cost
            rebalance_turnover = buy_weight + sell_weight
            turnover += rebalance_turnover
            total_turnover += rebalance_turnover
            total_cost += rebalance_cost
            rebalance_events += 1
            weights = {symbol: target_weight for symbol in active_symbols}
        else:
            weights = post_return_weights
        curve.append(
            {
                "session_date": session_date,
                "portfolio_return": portfolio_return,
                "gross_value": gross_value,
                "net_value": net_value,
                "two_way_turnover": turnover,
                "transaction_cost": session_cost,
                "rebalanced": rebalance_due,
            }
        )

    summary = CostAwareSummary(
        start_date=dates[0],
        end_date=dates[-1],
        sessions=len(dates),
        symbols=max(len(values) for values in by_date.values()),
        source_symbols=len(source_symbols),
        excluded_incomplete_symbols=0,
        universe_method="point_in_time_available_universe",
        membership_change_events=membership_change_events,
        rebalance_every_sessions=rebalance_every_sessions,
        starting_capital=cost_model.capital_rupees,
        ending_value_gross=gross_value,
        ending_value_net=net_value,
        gross_return=gross_value / cost_model.capital_rupees - 1.0,
        net_return=net_value / cost_model.capital_rupees - 1.0,
        total_cost_rupees=total_cost,
        total_cost_return_drag=(gross_value - net_value) / cost_model.capital_rupees,
        total_two_way_turnover=total_turnover,
        rebalance_events=rebalance_events,
    )
    output_root.mkdir(parents=True, exist_ok=True)
    with (output_root / f"{name}.curve.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(curve[0]))
        writer.writeheader()
        writer.writerows(curve)
    (output_root / f"{name}.summary.json").write_text(
        json.dumps(asdict(summary), indent=2), encoding="utf-8"
    )
    return summary

