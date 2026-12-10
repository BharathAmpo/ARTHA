import csv
from pathlib import Path

from artha.backtesting.costs import DeliveryCostModel
from artha.backtesting.momentum_strategy import run_walk_forward_strategy


def test_walk_forward_strategy_waits_for_lookback(tmp_path: Path):
    features = tmp_path / "features.csv"
    fields = [
        "symbol",
        "session_date",
        "return_1d",
        "adjusted_close",
        "adjusted_volume",
    ]
    with features.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for day in range(1, 7):
            for symbol, daily_return in (("FAST", 0.02), ("SLOW", 0.001)):
                writer.writerow(
                    {
                        "symbol": symbol,
                        "session_date": f"2026-0{1 if day <= 3 else 2}-{day:02d}",
                        "return_1d": daily_return,
                        "adjusted_close": 100,
                        "adjusted_volume": 1_000_000,
                    }
                )
    model = DeliveryCostModel(
        "test", 1_000_000, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    )
    summary = run_walk_forward_strategy(
        features_path=features,
        cost_model=model,
        output_root=tmp_path / "out",
        selected_stocks=1,
        lookback_sessions=3,
        minimum_average_turnover=0,
    )
    assert summary.rebalance_events == 1
    decisions = (tmp_path / "out" / "momentum_25_monthly.decisions.csv").read_text()
    assert "FAST,1,True" in decisions
