"""Build a browser-readable dashboard snapshot from validated outputs."""

from __future__ import annotations

import csv
import json
from pathlib import Path


def _read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_dashboard_snapshot(
    *,
    summary_path: Path,
    equity_curve_path: Path,
    momentum_path: Path,
    quality_path: Path,
    benchmarks_path: Path,
    cost_summary_paths: list[Path],
    output_path: Path,
    strategy_summary_path: Path | None = None,
    strategy_curve_path: Path | None = None,
    strategy_decisions_path: Path | None = None,
) -> Path:
    summary = _read_json(summary_path)
    quality = _read_json(quality_path)
    with equity_curve_path.open(newline="", encoding="utf-8") as handle:
        equity = list(csv.DictReader(handle))
    with momentum_path.open(newline="", encoding="utf-8") as handle:
        momentum = list(csv.DictReader(handle))
    with benchmarks_path.open(newline="", encoding="utf-8") as handle:
        benchmark_rows = list(csv.DictReader(handle))

    benchmark_series: dict[str, list[dict[str, object]]] = {}
    for row in benchmark_rows:
        benchmark_series.setdefault(row["index_name"], []).append(
            {"date": row["session_date"], "value": float(row["close"])}
        )
    normalized_benchmarks: dict[str, list[dict[str, object]]] = {}
    for name, points in benchmark_series.items():
        points.sort(key=lambda point: str(point["date"]))
        baseline_start = str(summary["start_date"])
        prior_points = [point for point in points if str(point["date"]) < baseline_start]
        base_point = prior_points[-1] if prior_points else points[0]
        base = float(base_point["value"])
        normalized_benchmarks[name] = [
            {"date": point["date"], "wealth": float(point["value"]) / base}
            for point in points
            if str(point["date"]) >= baseline_start
        ]

    payload = {
        "generated_from": "ARTHA local research outputs",
        "summary": summary,
        "quality": quality,
        "equity_curve": [
            {
                "date": row["session_date"],
                "return": float(row["equal_weight_return"]),
                "wealth": float(row["wealth_index"]),
            }
            for row in equity
        ],
        "benchmarks": normalized_benchmarks,
        "benchmark_type": "price_index",
        "leaders": [
            {"symbol": row["symbol"], "return": float(row["period_return"])}
            for row in momentum[:5]
        ],
        "laggards": [
            {"symbol": row["symbol"], "return": float(row["period_return"])}
            for row in momentum[-5:]
        ],
        "model": {"status": "not_trained", "stage": "benchmark_validation"},
        "cost_scenarios": {
            path.name.removesuffix(".summary.json"): _read_json(path)
            for path in cost_summary_paths
        },
    }
    if strategy_summary_path and strategy_curve_path and strategy_decisions_path:
        with strategy_curve_path.open(newline="", encoding="utf-8") as handle:
            strategy_curve = list(csv.DictReader(handle))
        with strategy_decisions_path.open(newline="", encoding="utf-8") as handle:
            decisions = list(csv.DictReader(handle))
        latest_rebalance = max(row["rebalance_date"] for row in decisions)
        latest_selected = sorted(
            (
                row for row in decisions
                if row["rebalance_date"] == latest_rebalance and row["selected"] == "True"
            ),
            key=lambda row: int(row["rank"]),
        )
        payload["strategy"] = {
            "summary": _read_json(strategy_summary_path),
            "curve": [
                {
                    "date": row["session_date"],
                    "wealth": float(row["net_wealth"]),
                    "return": float(row["portfolio_return"]),
                }
                for row in strategy_curve
            ],
            "latest_rebalance": latest_rebalance,
            "latest_selection": [
                {"symbol": row["symbol"], "rank": int(row["rank"]), "score": float(row["score"])}
                for row in latest_selected
            ],
        }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path

