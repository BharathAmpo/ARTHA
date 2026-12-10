import csv
from datetime import date
from pathlib import Path

from artha.market_data.backfill import load_universe_symbols, planned_sessions, weekdays


def test_weekdays_exclude_weekends():
    result = weekdays(date(2026, 11, 1), date(2026, 11, 8))

    assert result == (
        date(2026, 11, 2),
        date(2026, 11, 3),
        date(2026, 11, 4),
        date(2026, 11, 5),
        date(2026, 11, 6),
    )


def test_load_universe_symbols(tmp_path: Path):
    path = tmp_path / "universe.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["symbol"])
        writer.writeheader()
        writer.writerow({"symbol": "INFY"})
        writer.writerow({"symbol": "RELIANCE"})

    assert load_universe_symbols(path) == frozenset({"INFY", "RELIANCE"})


def test_session_exceptions_add_special_session_and_remove_holiday(tmp_path: Path):
    path = tmp_path / "exceptions.csv"
    path.write_text(
        "date,is_open,reason\n"
        "2026-11-08,true,special Sunday\n"
        "2026-11-10,false,holiday\n",
        encoding="utf-8",
    )

    result = planned_sessions(date(2026, 11, 8), date(2026, 11, 10), path)

    assert result == (date(2026, 11, 8), date(2026, 11, 9))

