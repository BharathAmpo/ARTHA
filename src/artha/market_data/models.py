"""Canonical market-data models used across provider boundaries."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DailyCandle:
    exchange: str
    symbol: str
    series: str
    session_date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    previous_close: Decimal
    volume: int
    trades: int | None
    source: str


@dataclass(frozen=True, slots=True)
class DailyMarketSnapshot:
    exchange: str
    session_date: date
    source: str
    source_url: str
    collected_at: datetime
    candles: tuple[DailyCandle, ...]

    def write_csv(self, root: Path) -> Path:
        target_dir = root / self.session_date.isoformat()
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / "equity_daily.csv"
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
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for candle in self.candles:
                writer.writerow({field: getattr(candle, field) for field in fields})
        return target


def utc_now() -> datetime:
    return datetime.now(UTC)

