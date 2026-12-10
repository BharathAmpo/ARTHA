"""Official NSE daily price-index report adapter."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL_TEMPLATE = "https://nsearchives.nseindia.com/content/indices/ind_close_all_{date}.csv"


class IndexReportDownloadError(RuntimeError):
    """Raised when an official daily index report cannot be downloaded."""


class IndexReportValidationError(ValueError):
    """Raised when an official daily index report is invalid."""


@dataclass(frozen=True, slots=True)
class PriceIndexPoint:
    index_name: str
    session_date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal


class NseDailyIndexReportProvider:
    def __init__(self, *, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def url_for(session_date: date, *, month_first: bool = False) -> str:
        pattern = "%m%d%Y" if month_first else "%d%m%Y"
        return URL_TEMPLATE.format(date=session_date.strftime(pattern))

    def download(
        self, session_date: date, *, month_first: bool = False
    ) -> tuple[bytes, str]:
        url = self.url_for(session_date, month_first=month_first)
        request = Request(url, headers={"User-Agent": "ARTHA research/0.1"})
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                return response.read(), url
        except (HTTPError, URLError, TimeoutError) as exc:
            raise IndexReportDownloadError(
                f"Could not download index report for {session_date}: {exc}"
            ) from exc

    @staticmethod
    def parse(
        payload: bytes, *, expected_date: date, required_indices: set[str]
    ) -> tuple[PriceIndexPoint, ...]:
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
        required_fields = {
            "Index Name",
            "Index Date",
            "Open Index Value",
            "High Index Value",
            "Low Index Value",
            "Closing Index Value",
        }
        if reader.fieldnames is None or required_fields.difference(reader.fieldnames):
            raise IndexReportValidationError("Daily index report has an unexpected header")
        targets = {name.upper(): name for name in required_indices}
        points: list[PriceIndexPoint] = []
        for row in reader:
            name = row["Index Name"].strip()
            if name.upper() not in targets:
                continue
            try:
                raw_date = row["Index Date"].strip()
                date_candidates: set[date] = set()
                for pattern in ("%d-%m-%Y", "%m-%d-%Y"):
                    try:
                        date_candidates.add(datetime.strptime(raw_date, pattern).date())
                    except ValueError:
                        continue
                session_date = (
                    expected_date
                    if expected_date in date_candidates
                    else min(date_candidates)
                )
                point = PriceIndexPoint(
                    index_name=targets[name.upper()],
                    session_date=session_date,
                    open=Decimal(row["Open Index Value"].strip()),
                    high=Decimal(row["High Index Value"].strip()),
                    low=Decimal(row["Low Index Value"].strip()),
                    close=Decimal(row["Closing Index Value"].strip()),
                )
            except (ValueError, InvalidOperation) as exc:
                raise IndexReportValidationError(f"Invalid index record: {exc}") from exc
            if session_date != expected_date:
                raise IndexReportValidationError(
                    f"Index report date {session_date} != expected {expected_date}"
                )
            if point.low <= 0 or point.low > min(point.open, point.close, point.high):
                raise IndexReportValidationError(f"{point.index_name}: invalid low")
            if point.high < max(point.open, point.close, point.low):
                raise IndexReportValidationError(f"{point.index_name}: invalid high")
            points.append(point)
        found = {point.index_name for point in points}
        missing = required_indices.difference(found)
        if missing:
            raise IndexReportValidationError(f"Missing indices: {sorted(missing)}")
        return tuple(sorted(points, key=lambda point: point.index_name))


def fetch_price_benchmarks(
    *,
    sessions: tuple[date, ...],
    index_names: set[str],
    raw_root: Path,
    output_path: Path,
    provider: NseDailyIndexReportProvider | None = None,
) -> Path:
    provider = provider or NseDailyIndexReportProvider()
    all_points: list[PriceIndexPoint] = []
    for session_date in sessions:
        session_root = raw_root / session_date.isoformat()
        source_path = session_root / "source.csv"
        if source_path.exists():
            payload = source_path.read_bytes()
        else:
            payload, _ = provider.download(session_date)
            session_root.mkdir(parents=True, exist_ok=True)
            source_path.write_bytes(payload)
        try:
            points = provider.parse(
                payload, expected_date=session_date, required_indices=index_names
            )
        except IndexReportValidationError:
            primary_url = provider.url_for(session_date)
            alternate_url = provider.url_for(session_date, month_first=True)
            if primary_url == alternate_url:
                raise
            payload, _ = provider.download(session_date, month_first=True)
            points = provider.parse(
                payload, expected_date=session_date, required_indices=index_names
            )
            source_path.write_bytes(payload)
        all_points.extend(points)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["index_name", "session_date", "open", "high", "low", "close", "benchmark_type"],
        )
        writer.writeheader()
        for point in sorted(all_points, key=lambda item: (item.index_name, item.session_date)):
            writer.writerow(
                {
                    "index_name": point.index_name,
                    "session_date": point.session_date,
                    "open": point.open,
                    "high": point.high,
                    "low": point.low,
                    "close": point.close,
                    "benchmark_type": "price_index",
                }
            )
    return output_path

