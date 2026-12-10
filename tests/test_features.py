import csv
from pathlib import Path

import pytest

from artha.features.daily import build_daily_features


def test_daily_candle_features(tmp_path: Path):
    input_path = tmp_path / "input.csv"
    output_path = tmp_path / "features.csv"
    fieldnames = [
        "exchange",
        "symbol",
        "series",
        "session_date",
        "open",
        "high",
        "low",
        "close",
        "previous_close",
        "volume",
        "trades",
        "source",
    ]
    with input_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for day, close, volume in (("2026-11-02", 102, 100), ("2026-11-03", 105, 150)):
            writer.writerow(
                {
                    "exchange": "NSE",
                    "symbol": "TEST",
                    "series": "EQ",
                    "session_date": day,
                    "open": 100,
                    "high": 106,
                    "low": 99,
                    "close": close,
                    "previous_close": 100 if day.endswith("02") else 102,
                    "volume": volume,
                    "trades": 10,
                    "source": "TEST",
                }
            )

    report = build_daily_features(input_path, output_path)
    rows = list(csv.DictReader(output_path.open(encoding="utf-8")))

    assert report.output_rows == 2
    assert report.symbols == 1
    assert float(rows[0]["return_1d"]) == pytest.approx(0.02)
    assert float(rows[1]["volume_change_1d"]) == pytest.approx(0.5)
    assert rows[0]["volatility_5d_annualized"] == ""

