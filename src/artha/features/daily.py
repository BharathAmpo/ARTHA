"""Leakage-safe daily candle features and quality reporting."""

from __future__ import annotations

import csv
import json
import math
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True, slots=True)
class QualityReport:
    input_rows: int
    output_rows: int
    symbols: int
    sessions: int
    duplicate_symbol_sessions: int
    missing_numeric_values: int
    zero_volume_rows: int
    extreme_return_rows: int
    series_changes: int
    first_session: str
    last_session: str

    def write(self, output_root: Path, stem: str) -> tuple[Path, Path]:
        output_root.mkdir(parents=True, exist_ok=True)
        json_path = output_root / f"{stem}.quality.json"
        markdown_path = output_root / f"{stem}.quality.md"
        json_path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        markdown_path.write_text(
            "\n".join(
                [
                    f"# Data quality report — {stem}",
                    "",
                    f"- Input rows: {self.input_rows:,}",
                    f"- Output rows: {self.output_rows:,}",
                    f"- Symbols: {self.symbols:,}",
                    f"- Trading sessions: {self.sessions:,}",
                    f"- Date range: {self.first_session} to {self.last_session}",
                    f"- Duplicate symbol/session rows: {self.duplicate_symbol_sessions:,}",
                    f"- Missing numeric values: {self.missing_numeric_values:,}",
                    f"- Zero-volume rows: {self.zero_volume_rows:,}",
                    f"- Absolute daily returns above 20%: {self.extreme_return_rows:,}",
                    f"- Trading-series changes: {self.series_changes:,}",
                    "",
                    "Extreme returns require corporate-action or source-data review before modeling.",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        return json_path, markdown_path


FEATURE_FIELDS = [
    "return_1d",
    "log_return_1d",
    "overnight_gap",
    "intraday_return",
    "range_pct",
    "volume_change_1d",
    "volatility_5d_annualized",
    "close_to_sma_5d",
    "drawdown_to_date",
]


def _optional_ratio(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None


def build_daily_features(input_path: Path, output_path: Path) -> QualityReport:
    with input_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"Input dataset is empty: {input_path}")

    required = {
        "symbol",
        "series",
        "session_date",
        "open",
        "high",
        "low",
        "close",
        "previous_close",
        "volume",
    }
    missing_fields = required.difference(rows[0])
    if missing_fields:
        raise ValueError(f"Input dataset missing fields: {sorted(missing_fields)}")

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    seen: set[tuple[str, str]] = set()
    duplicate_count = 0
    missing_numeric = 0
    zero_volume = 0
    for row in rows:
        key = (row["symbol"], row["session_date"])
        if key in seen:
            duplicate_count += 1
        seen.add(key)
        grouped[row["symbol"]].append(row)
        for field in ("open", "high", "low", "close", "previous_close", "volume"):
            if row[field].strip() == "":
                missing_numeric += 1
        if float(row["volume"] or 0) == 0:
            zero_volume += 1

    output_rows: list[dict[str, object]] = []
    extreme_returns = 0
    series_changes = 0
    use_adjusted = "adjusted_close" in rows[0]
    for symbol in sorted(grouped):
        history = sorted(grouped[symbol], key=lambda row: row["session_date"])
        closes: list[float] = []
        returns: list[float] = []
        volumes: list[float] = []
        running_peak = 0.0
        previous_series: str | None = None
        for row in history:
            prefix = "adjusted_" if use_adjusted else ""
            open_price = float(row[f"{prefix}open"])
            high = float(row[f"{prefix}high"])
            low = float(row[f"{prefix}low"])
            close = float(row[f"{prefix}close"])
            previous_close = float(row[f"{prefix}previous_close"])
            volume = float(row[f"{prefix}volume"])
            daily_return = _optional_ratio(close - previous_close, previous_close)
            log_return = math.log(close / previous_close) if previous_close else None
            overnight_gap = _optional_ratio(open_price - previous_close, previous_close)
            intraday_return = _optional_ratio(close - open_price, open_price)
            range_pct = _optional_ratio(high - low, previous_close)
            volume_change = (
                _optional_ratio(volume - volumes[-1], volumes[-1]) if volumes else None
            )
            if daily_return is not None and abs(daily_return) > 0.20:
                extreme_returns += 1
            if previous_series is not None and row["series"] != previous_series:
                series_changes += 1

            closes.append(close)
            if daily_return is not None:
                returns.append(daily_return)
            volumes.append(volume)
            running_peak = max(running_peak, close)
            sma_5 = statistics.fmean(closes[-5:]) if len(closes) >= 5 else None
            volatility_5 = (
                statistics.stdev(returns[-5:]) * math.sqrt(252)
                if len(returns) >= 5
                else None
            )
            enriched: dict[str, object] = dict(row)
            enriched.update(
                {
                    "return_1d": daily_return,
                    "log_return_1d": log_return,
                    "overnight_gap": overnight_gap,
                    "intraday_return": intraday_return,
                    "range_pct": range_pct,
                    "volume_change_1d": volume_change,
                    "volatility_5d_annualized": volatility_5,
                    "close_to_sma_5d": (
                        _optional_ratio(close - sma_5, sma_5) if sma_5 is not None else None
                    ),
                    "drawdown_to_date": _optional_ratio(close - running_peak, running_peak),
                }
            )
            output_rows.append(enriched)
            previous_series = row["series"]

    output_rows.sort(key=lambda row: (str(row["session_date"]), str(row["symbol"])))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0]) + FEATURE_FIELDS
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)

    sessions = sorted({date.fromisoformat(row["session_date"]) for row in rows})
    return QualityReport(
        input_rows=len(rows),
        output_rows=len(output_rows),
        symbols=len(grouped),
        sessions=len(sessions),
        duplicate_symbol_sessions=duplicate_count,
        missing_numeric_values=missing_numeric,
        zero_volume_rows=zero_volume,
        extreme_return_rows=extreme_returns,
        series_changes=series_changes,
        first_session=sessions[0].isoformat(),
        last_session=sessions[-1].isoformat(),
    )

