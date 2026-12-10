"""Resumable end-of-day backfill and universe extraction."""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

from artha.market_data.models import DailyMarketSnapshot
from artha.market_data.providers.nse_bhavcopy import (
    MarketDataDownloadError,
    NseBhavcopyProvider,
    ReportDateMismatchError,
)
from artha.universe.history import memberships_by_session


class InsufficientStorageError(RuntimeError):
    """Raised when the configured storage safety floor would be breached."""


@dataclass(frozen=True, slots=True)
class BackfillManifest:
    start_date: str
    end_date: str
    completed: tuple[str, ...]
    skipped_existing: tuple[str, ...]
    unavailable: tuple[str, ...]
    failed: tuple[str, ...]
    full_market_rows: int
    universe_rows: int
    universe_symbols: int
    missing_symbols_by_session: dict[str, tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class RawBackfillManifest:
    start_date: str
    end_date: str
    completed: tuple[str, ...]
    skipped_existing: tuple[str, ...]
    unavailable: tuple[str, ...]
    failed: tuple[str, ...]
    candles: int


def weekdays(start_date: date, end_date: date) -> tuple[date, ...]:
    if end_date < start_date:
        raise ValueError("end_date must be on or after start_date")
    days: list[date] = []
    current = start_date
    while current <= end_date:
        if current.weekday() < 5:
            days.append(current)
        current += timedelta(days=1)
    return tuple(days)


def planned_sessions(
    start_date: date, end_date: date, exceptions_path: Path | None = None
) -> tuple[date, ...]:
    sessions = set(weekdays(start_date, end_date))
    if exceptions_path is not None and exceptions_path.exists():
        with exceptions_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                session_date = date.fromisoformat(row["date"])
                if not start_date <= session_date <= end_date:
                    continue
                if row["is_open"].strip().lower() == "true":
                    sessions.add(session_date)
                else:
                    sessions.discard(session_date)
    return tuple(sorted(sessions))


def backfill_raw_reports(
    *,
    start_date: date,
    end_date: date,
    raw_root: Path,
    session_exceptions_path: Path | None = None,
    provider: NseBhavcopyProvider | None = None,
) -> tuple[RawBackfillManifest, Path]:
    """Download validated full-market reports without applying a universe."""
    provider = provider or NseBhavcopyProvider()
    raw_root.mkdir(parents=True, exist_ok=True)
    completed: list[str] = []
    skipped: list[str] = []
    unavailable: list[str] = []
    failed: list[str] = []
    candles = 0
    for session_date in planned_sessions(start_date, end_date, session_exceptions_path):
        target_dir = raw_root / session_date.isoformat()
        canonical_path = target_dir / "equity_daily.csv"
        if canonical_path.exists():
            skipped.append(session_date.isoformat())
            continue
        try:
            payload, url = provider.download(session_date)
            snapshot = provider.parse(
                payload, expected_date=session_date, source_url=url
            )
            target_dir.mkdir(parents=True, exist_ok=True)
            (target_dir / "source.csv").write_bytes(payload)
            snapshot.write_csv(raw_root)
            completed.append(session_date.isoformat())
            candles += len(snapshot.candles)
        except (MarketDataDownloadError, ReportDateMismatchError):
            unavailable.append(session_date.isoformat())
        except (OSError, ValueError, csv.Error):
            failed.append(session_date.isoformat())
    manifest = RawBackfillManifest(
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        completed=tuple(completed),
        skipped_existing=tuple(skipped),
        unavailable=tuple(unavailable),
        failed=tuple(failed),
        candles=candles,
    )
    manifest_path = raw_root / f"raw_{start_date}_to_{end_date}.manifest.json"
    manifest_path.write_text(json.dumps(asdict(manifest), indent=2), encoding="utf-8")
    return manifest, manifest_path


def load_universe_symbols(path: Path) -> frozenset[str]:
    with path.open(newline="", encoding="utf-8") as handle:
        symbols = frozenset(row["symbol"].strip() for row in csv.DictReader(handle))
    if not symbols:
        raise ValueError(f"Universe file is empty: {path}")
    return symbols


def load_universe_series(path: Path) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as handle:
        return {
            row["symbol"].strip(): row.get("series", "EQ").strip() or "EQ"
            for row in csv.DictReader(handle)
        }


class MonthlyEodBackfill:
    def __init__(
        self,
        *,
        provider: NseBhavcopyProvider | None = None,
        minimum_free_bytes: int = 2 * 1024**3,
    ) -> None:
        self.provider = provider or NseBhavcopyProvider()
        self.minimum_free_bytes = minimum_free_bytes

    def run(
        self,
        *,
        start_date: date,
        end_date: date,
        universe_path: Path,
        raw_root: Path,
        processed_root: Path,
        session_exceptions_path: Path | None = None,
        dataset_name: str | None = None,
        membership_changes_path: Path | None = None,
    ) -> tuple[BackfillManifest, Path]:
        raw_root.mkdir(parents=True, exist_ok=True)
        processed_root.mkdir(parents=True, exist_ok=True)
        free_bytes = shutil.disk_usage(raw_root).free
        if free_bytes < self.minimum_free_bytes:
            raise InsufficientStorageError(
                f"Only {free_bytes / 1024**3:.1f} GB free; "
                f"at least {self.minimum_free_bytes / 1024**3:.1f} GB is required"
            )

        symbols = load_universe_symbols(universe_path)
        preferred_series = load_universe_series(universe_path)
        completed: list[str] = []
        skipped: list[str] = []
        unavailable: list[str] = []
        failed: list[str] = []
        snapshots: list[DailyMarketSnapshot] = []
        full_market_rows = 0

        planned = planned_sessions(
            start_date, end_date, session_exceptions_path
        )
        memberships = (
            memberships_by_session(
                current_symbols=symbols,
                sessions=planned,
                changes_path=membership_changes_path,
            )
            if membership_changes_path is not None
            else {session: symbols for session in planned}
        )
        for session_date in planned:
            target_dir = raw_root / session_date.isoformat()
            canonical_path = target_dir / "equity_daily.csv"
            try:
                if canonical_path.exists():
                    source_path = target_dir / "source.csv"
                    if source_path.exists():
                        snapshot = self.provider.parse(
                            source_path.read_bytes(),
                            expected_date=session_date,
                            source_url="local-source-cache",
                        )
                        snapshot.write_csv(raw_root)
                    else:
                        snapshot = self._read_canonical(canonical_path, session_date)
                    skipped.append(session_date.isoformat())
                else:
                    payload, url = self.provider.download(session_date)
                    snapshot = self.provider.parse(
                        payload, expected_date=session_date, source_url=url
                    )
                    target_dir.mkdir(parents=True, exist_ok=True)
                    (target_dir / "source.csv").write_bytes(payload)
                    snapshot.write_csv(raw_root)
                    completed.append(session_date.isoformat())
                snapshots.append(snapshot)
                full_market_rows += len(snapshot.candles)
            except (MarketDataDownloadError, ReportDateMismatchError):
                unavailable.append(session_date.isoformat())
            except (OSError, ValueError, csv.Error):
                failed.append(session_date.isoformat())

        stem = dataset_name or f"{start_date:%Y-%m}"
        output = processed_root / f"{stem}.csv"
        universe_rows = self._write_universe_rows(
            output, snapshots, memberships, preferred_series
        )
        manifest = BackfillManifest(
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat(),
            completed=tuple(completed),
            skipped_existing=tuple(skipped),
            unavailable=tuple(unavailable),
            failed=tuple(failed),
            full_market_rows=full_market_rows,
            universe_rows=universe_rows,
            universe_symbols=len(symbols),
            missing_symbols_by_session={
                snapshot.session_date.isoformat(): tuple(
                    sorted(
                        memberships[snapshot.session_date].difference(
                            candle.symbol for candle in snapshot.candles
                        )
                    )
                )
                for snapshot in snapshots
                if memberships[snapshot.session_date].difference(
                    candle.symbol for candle in snapshot.candles
                )
            },
        )
        manifest_path = processed_root / f"{stem}.manifest.json"
        manifest_path.write_text(json.dumps(asdict(manifest), indent=2), encoding="utf-8")
        return manifest, output

    @staticmethod
    def _read_canonical(path: Path, session_date: date) -> DailyMarketSnapshot:
        from decimal import Decimal

        from artha.market_data.models import DailyCandle, utc_now

        with path.open(newline="", encoding="utf-8") as handle:
            candles = tuple(
                DailyCandle(
                    exchange=row["exchange"],
                    symbol=row["symbol"],
                    series=row["series"],
                    session_date=date.fromisoformat(row["session_date"]),
                    open=Decimal(row["open"]),
                    high=Decimal(row["high"]),
                    low=Decimal(row["low"]),
                    close=Decimal(row["close"]),
                    previous_close=Decimal(row["previous_close"]),
                    volume=int(row["volume"]),
                    trades=int(row["trades"]) if row["trades"] else None,
                    source=row["source"],
                )
                for row in csv.DictReader(handle)
            )
        return DailyMarketSnapshot(
            exchange="NSE",
            session_date=session_date,
            source="NSE_FULL_BHAVDATA",
            source_url="local-cache",
            collected_at=utc_now(),
            candles=candles,
        )

    @staticmethod
    def _write_universe_rows(
        output: Path,
        snapshots: list[DailyMarketSnapshot],
        memberships: dict[date, frozenset[str]],
        preferred_series: dict[str, str],
    ) -> int:
        fields = [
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
        count = 0
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for snapshot in sorted(snapshots, key=lambda item: item.session_date):
                symbols = memberships[snapshot.session_date]
                by_symbol: dict[str, list[object]] = {}
                for candle in snapshot.candles:
                    if candle.symbol in symbols:
                        by_symbol.setdefault(candle.symbol, []).append(candle)
                for symbol in sorted(by_symbol):
                    priority = [preferred_series.get(symbol, "EQ"), "EQ", "BE", "BZ", "RR", "IV"]
                    rank = {series: index for index, series in enumerate(dict.fromkeys(priority))}
                    candidates = [
                        candle for candle in by_symbol[symbol] if candle.series in rank
                    ]
                    if not candidates:
                        continue
                    candle = min(candidates, key=lambda item: rank[item.series])
                    writer.writerow({field: getattr(candle, field) for field in fields})
                    count += 1
        return count

