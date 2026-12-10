"""Canonical models for dated index-constituent snapshots."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class IndexConstituent:
    symbol: str
    company_name: str
    industry: str
    series: str
    isin: str


@dataclass(frozen=True, slots=True)
class UniverseSnapshot:
    index_name: str
    effective_date: date
    source_url: str
    collected_at: datetime
    constituents: tuple[IndexConstituent, ...]

    def write_csv(self, root: Path) -> Path:
        root.mkdir(parents=True, exist_ok=True)
        target = root / f"{self.effective_date.isoformat()}.csv"
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["symbol", "company_name", "industry", "series", "isin"],
            )
            writer.writeheader()
            for item in self.constituents:
                writer.writerow(
                    {
                        "symbol": item.symbol,
                        "company_name": item.company_name,
                        "industry": item.industry,
                        "series": item.series,
                        "isin": item.isin,
                    }
                )
        return target

