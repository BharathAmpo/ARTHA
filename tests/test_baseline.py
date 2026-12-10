import csv
from pathlib import Path

import pytest

from artha.analysis.baseline import build_baseline


def test_equal_weight_baseline(tmp_path: Path):
    input_path = tmp_path / "features.csv"
    output_root = tmp_path / "output"
    with input_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["session_date", "symbol", "return_1d"])
        writer.writeheader()
        writer.writerows(
            [
                {"session_date": "2026-11-02", "symbol": "A", "return_1d": 0.10},
                {"session_date": "2026-11-02", "symbol": "B", "return_1d": 0.00},
                {"session_date": "2026-11-03", "symbol": "A", "return_1d": 0.00},
                {"session_date": "2026-11-03", "symbol": "B", "return_1d": -0.10},
            ]
        )

    summary = build_baseline(input_path, output_root, "test")

    assert summary.sessions == 2
    assert summary.symbols == 2
    assert summary.cumulative_return == pytest.approx((1.05 * 0.95) - 1)
    assert (output_root / "test.equity_curve.csv").exists()
    assert (output_root / "test.momentum.csv").exists()
    assert (output_root / "test.report.md").exists()

