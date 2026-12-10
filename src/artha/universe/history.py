"""Point-in-time Nifty 500 membership reconstructed from official changes."""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True, slots=True)
class MembershipInterval:
    """A half-open period during which a symbol belongs to the index."""

    symbol: str
    entry_date: date
    exit_date: date | None

    def contains(self, session: date) -> bool:
        return self.entry_date <= session and (
            self.exit_date is None or session < self.exit_date
        )


def load_membership_changes(path: Path) -> dict[date, tuple[set[str], set[str]]]:
    grouped: dict[date, tuple[set[str], set[str]]] = {}
    removed: dict[date, set[str]] = defaultdict(set)
    added: dict[date, set[str]] = defaultdict(set)
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            effective = date.fromisoformat(row["effective_date"])
            removed_symbol = row["removed_symbol"].strip()
            added_symbol = row["added_symbol"].strip()
            if removed_symbol:
                removed[effective].add(removed_symbol)
            if added_symbol:
                added[effective].add(added_symbol)
    for effective in removed.keys() | added.keys():
        grouped[effective] = (removed[effective], added[effective])
    return grouped


def memberships_by_session(
    *,
    current_symbols: frozenset[str],
    sessions: tuple[date, ...],
    changes_path: Path,
) -> dict[date, frozenset[str]]:
    changes = load_membership_changes(changes_path)
    result: dict[date, frozenset[str]] = {}
    for session in sessions:
        members = set(current_symbols)
        for effective in sorted(changes, reverse=True):
            if session < effective:
                removed, added = changes[effective]
                members.difference_update(added)
                members.update(removed)
        result[session] = frozenset(members)
    return result


def build_membership_intervals(
    *,
    current_symbols: frozenset[str],
    start_date: date,
    end_date: date,
    changes_path: Path,
) -> tuple[MembershipInterval, ...]:
    """Build auditable [entry, exit) intervals from an official change ledger.

    ``current_symbols`` must represent the index after all change events through
    ``end_date``. Symbols already present at ``start_date`` are bounded by the
    requested research window; their true pre-window entry date is intentionally
    not inferred.
    """
    if end_date < start_date:
        raise ValueError("end_date must be on or after start_date")
    changes = load_membership_changes(changes_path)
    future_changes = [event for event in changes if event > end_date]
    if future_changes:
        raise ValueError(
            "current_symbols must be a snapshot after every included change; "
            f"found change after end_date: {min(future_changes)}"
        )

    initial = memberships_by_session(
        current_symbols=current_symbols,
        sessions=(start_date,),
        changes_path=changes_path,
    )[start_date]
    active = set(initial)
    opened = {symbol: start_date for symbol in initial}
    intervals: list[MembershipInterval] = []

    for effective in sorted(changes):
        if not start_date < effective <= end_date:
            continue
        removed, added = changes[effective]
        for symbol in sorted(removed):
            if symbol not in active:
                raise ValueError(f"{effective}: cannot remove inactive symbol {symbol}")
            intervals.append(MembershipInterval(symbol, opened.pop(symbol), effective))
            active.remove(symbol)
        for symbol in sorted(added):
            if symbol in active:
                raise ValueError(f"{effective}: cannot add active symbol {symbol}")
            active.add(symbol)
            opened[symbol] = effective

    if active != set(current_symbols):
        missing = sorted(set(current_symbols).difference(active))
        extra = sorted(active.difference(current_symbols))
        raise ValueError(f"reconstructed final membership mismatch; missing={missing}, extra={extra}")
    intervals.extend(
        MembershipInterval(symbol, opened[symbol], None) for symbol in sorted(active)
    )
    return tuple(sorted(intervals, key=lambda item: (item.symbol, item.entry_date)))


def write_membership_intervals(
    intervals: tuple[MembershipInterval, ...], output: Path
) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["symbol", "entry_date", "exit_date"])
        writer.writeheader()
        for interval in intervals:
            writer.writerow(
                {
                    "symbol": interval.symbol,
                    "entry_date": interval.entry_date.isoformat(),
                    "exit_date": interval.exit_date.isoformat() if interval.exit_date else "",
                }
            )
    return output
