from pathlib import Path

from artha.analysis.strategy_validation import build_strategy_validation


def test_strategy_validation_splits_calendar_years(tmp_path: Path):
    curve = tmp_path / "curve.csv"
    curve.write_text(
        "session_date,portfolio_return,gross_wealth,net_wealth,transaction_cost,two_way_turnover,rebalanced,positions\n"
        "2025-12-31,0.01,1.01,1.01,100,1,True,25\n"
        "2026-01-02,0.02,1.0302,1.0302,0,0,False,25\n",
        encoding="utf-8",
    )
    benchmarks = tmp_path / "benchmarks.csv"
    benchmarks.write_text(
        "index_name,session_date,close\n"
        "Nifty 500,2025-12-31,100\n"
        "Nifty 500,2026-01-02,101\n",
        encoding="utf-8",
    )
    json_path, markdown_path = build_strategy_validation(
        curve_path=curve, benchmarks_path=benchmarks, output_root=tmp_path / "out"
    )
    assert '"calendar_years": 2' in json_path.read_text(encoding="utf-8")
    assert "fewer than three calendar years" in markdown_path.read_text(encoding="utf-8")
