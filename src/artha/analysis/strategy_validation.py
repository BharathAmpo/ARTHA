"""Calendar-period validation for walk-forward strategy curves."""

from __future__ import annotations

import csv
import json
import math
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class PeriodMetrics:
    period: str
    start_date: str
    end_date: str
    sessions: int
    strategy_return: float
    annualized_volatility: float
    maximum_drawdown: float
    positive_sessions: int
    transaction_cost_rupees: float
    turnover: float
    benchmark_return: float | None
    excess_return: float | None


def _metrics(
    period: str,
    rows: list[dict[str, str]],
    benchmark: dict[str, float],
) -> PeriodMetrics:
    returns = [float(row["portfolio_return"]) for row in rows]
    start_wealth = float(rows[0]["net_wealth"]) / (1.0 + returns[0])
    end_wealth = float(rows[-1]["net_wealth"])
    strategy_return = end_wealth / start_wealth - 1.0
    volatility = statistics.pstdev(returns) * math.sqrt(252) if len(returns) > 1 else 0.0
    peak = start_wealth
    drawdown = 0.0
    for row in rows:
        wealth = float(row["net_wealth"])
        peak = max(peak, wealth)
        drawdown = min(drawdown, wealth / peak - 1.0)
    benchmark_points = [
        benchmark[row["session_date"]]
        for row in rows
        if row["session_date"] in benchmark
    ]
    benchmark_return = None
    if len(benchmark_points) >= 2:
        benchmark_return = benchmark_points[-1] / benchmark_points[0] - 1.0
    return PeriodMetrics(
        period=period,
        start_date=rows[0]["session_date"],
        end_date=rows[-1]["session_date"],
        sessions=len(rows),
        strategy_return=strategy_return,
        annualized_volatility=volatility,
        maximum_drawdown=drawdown,
        positive_sessions=sum(value > 0 for value in returns),
        transaction_cost_rupees=sum(float(row["transaction_cost"]) for row in rows),
        turnover=sum(float(row["two_way_turnover"]) for row in rows),
        benchmark_return=benchmark_return,
        excess_return=(
            strategy_return - benchmark_return if benchmark_return is not None else None
        ),
    )


def build_strategy_validation(
    *,
    curve_path: Path,
    benchmarks_path: Path,
    output_root: Path,
    benchmark_name: str = "Nifty 500",
) -> tuple[Path, Path]:
    with curve_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"Strategy curve is empty: {curve_path}")
    with benchmarks_path.open(newline="", encoding="utf-8") as handle:
        benchmark = {
            row["session_date"]: float(row["close"])
            for row in csv.DictReader(handle)
            if row["index_name"] == benchmark_name
        }
    by_year: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_year.setdefault(row["session_date"][:4], []).append(row)
    periods = [_metrics(year, values, benchmark) for year, values in sorted(by_year.items())]
    periods.append(_metrics("FULL", rows, benchmark))

    output_root.mkdir(parents=True, exist_ok=True)
    json_path = output_root / "validation.json"
    markdown_path = output_root / "validation.md"
    json_path.write_text(
        json.dumps(
            {
                "benchmark": benchmark_name,
                "calendar_years": len(by_year),
                "warning": (
                    "Fewer than three calendar years; result is not robust."
                    if len(by_year) < 3
                    else None
                ),
                "periods": [asdict(period) for period in periods],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    lines = [
        "# Walk-forward strategy validation",
        "",
        f"Benchmark: {benchmark_name}",
        "",
        "| Period | Sessions | Strategy | Benchmark | Excess | Volatility | Max drawdown | Costs |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for period in periods:
        benchmark_text = (
            f"{period.benchmark_return:.2%}" if period.benchmark_return is not None else "n/a"
        )
        excess_text = f"{period.excess_return:.2%}" if period.excess_return is not None else "n/a"
        lines.append(
            f"| {period.period} | {period.sessions} | {period.strategy_return:.2%} | "
            f"{benchmark_text} | {excess_text} | {period.annualized_volatility:.2%} | "
            f"{period.maximum_drawdown:.2%} | Rs {period.transaction_cost_rupees:,.0f} |"
        )
    if len(by_year) < 3:
        lines.extend(
            ["", "> Warning: fewer than three calendar years are available; do not treat this as robust."]
        )
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, markdown_path
