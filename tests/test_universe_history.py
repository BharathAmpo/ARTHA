from datetime import date
from pathlib import Path

from artha.universe.history import (
    build_membership_intervals,
    memberships_by_session,
    write_membership_intervals,
)


def test_membership_is_reconstructed_backwards(tmp_path: Path):
    changes = tmp_path / "changes.csv"
    changes.write_text(
        "effective_date,removed_symbol,added_symbol,source_url\n"
        "2026-03-30,OLD,NEW,official\n",
        encoding="utf-8",
    )

    result = memberships_by_session(
        current_symbols=frozenset({"A", "NEW"}),
        sessions=(date(2026, 3, 27), date(2026, 3, 30)),
        changes_path=changes,
    )

    assert result[date(2026, 3, 27)] == frozenset({"A", "OLD"})
    assert result[date(2026, 3, 30)] == frozenset({"A", "NEW"})


def test_membership_intervals_expose_entry_and_exit_dates(tmp_path: Path):
    changes = tmp_path / "changes.csv"
    changes.write_text(
        "effective_date,removed_symbol,added_symbol,source_url\n"
        "2026-03-30,OLD,NEW,official\n",
        encoding="utf-8",
    )

    intervals = build_membership_intervals(
        current_symbols=frozenset({"A", "NEW"}),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        changes_path=changes,
    )

    old = next(item for item in intervals if item.symbol == "OLD")
    new = next(item for item in intervals if item.symbol == "NEW")
    assert old.entry_date == date(2026, 1, 1)
    assert old.exit_date == date(2026, 3, 30)
    assert old.contains(date(2026, 3, 27))
    assert not old.contains(date(2026, 3, 30))
    assert new.entry_date == date(2026, 3, 30)
    assert new.exit_date is None

    output = write_membership_intervals(intervals, tmp_path / "history.csv")
    assert "OLD,2026-01-01,2026-03-30" in output.read_text(encoding="utf-8")


def test_membership_allows_independent_addition_for_dvr_security(tmp_path: Path):
    changes = tmp_path / "changes.csv"
    changes.write_text(
        "effective_date,removed_symbol,added_symbol,source_url\n"
        "2026-03-30,,NEWDVR,official\n",
        encoding="utf-8",
    )
    result = memberships_by_session(
        current_symbols=frozenset({"A", "NEWDVR"}),
        sessions=(date(2026, 3, 27), date(2026, 3, 30)),
        changes_path=changes,
    )
    assert result[date(2026, 3, 27)] == frozenset({"A"})
    assert result[date(2026, 3, 30)] == frozenset({"A", "NEWDVR"})
