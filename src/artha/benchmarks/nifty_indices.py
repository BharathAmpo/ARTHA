"""Client for official NSE Indices total-return histories."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

TRI_URL = "https://www.niftyindices.com/Backpage.aspx/getTotalReturnIndexString"


class BenchmarkDownloadError(RuntimeError):
    """Raised when official benchmark history cannot be downloaded."""


class BenchmarkValidationError(ValueError):
    """Raised when benchmark data violates the expected schema."""


@dataclass(frozen=True, slots=True)
class BenchmarkPoint:
    index_name: str
    session_date: date
    tri: Decimal
    ntr: Decimal | None


class NiftyIndicesTriProvider:
    def __init__(self, *, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

    def fetch(self, index_name: str, start_date: date, end_date: date) -> tuple[BenchmarkPoint, ...]:
        if end_date < start_date:
            raise ValueError("end_date must be on or after start_date")
        if (end_date - start_date).days > 365:
            raise ValueError("NSE Indices requests must not exceed 365 days")
        inner = (
            "{'name':'"
            + index_name.upper()
            + "','startDate':'"
            + start_date.strftime("%d %b %Y")
            + "','endDate':'"
            + end_date.strftime("%d %b %Y")
            + "','indexName':'"
            + index_name.upper()
            + "'}"
        )
        payload = json.dumps({"cinfo": inner}).encode()
        request = Request(
            TRI_URL,
            data=payload,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Referer": "https://www.niftyindices.com/reports/historical-data",
                "Origin": "https://www.niftyindices.com",
                "User-Agent": "Mozilla/5.0 ARTHA research/0.1",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                body = response.read()
        except (HTTPError, URLError, TimeoutError) as exc:
            raise BenchmarkDownloadError(f"Could not download {index_name}: {exc}") from exc
        return self.parse(body, expected_name=index_name)

    @staticmethod
    def parse(payload: bytes, *, expected_name: str) -> tuple[BenchmarkPoint, ...]:
        try:
            outer = json.loads(payload.decode("utf-8-sig"))
            inner = outer.get("d", "[]")
            records = json.loads(inner) if isinstance(inner, str) and inner != "false" else inner
        except (UnicodeError, json.JSONDecodeError, AttributeError) as exc:
            raise BenchmarkValidationError(f"Invalid NSE Indices response: {exc}") from exc
        if not records:
            raise BenchmarkValidationError(f"No TRI data returned for {expected_name}")
        points: list[BenchmarkPoint] = []
        for record in records:
            try:
                name = record["Index Name"].strip()
                point = BenchmarkPoint(
                    index_name=name,
                    session_date=datetime.strptime(record["Date"].strip(), "%d %b %Y").date(),
                    tri=Decimal(record["TotalReturnsIndex"].strip()),
                    ntr=(Decimal(record["NTR_Value"].strip()) if record.get("NTR_Value", "").strip() else None),
                )
            except (KeyError, ValueError, InvalidOperation) as exc:
                raise BenchmarkValidationError(f"Invalid TRI record: {exc}") from exc
            if name.upper() != expected_name.upper():
                raise BenchmarkValidationError(f"Expected {expected_name}, received {name}")
            points.append(point)
        points.sort(key=lambda point: point.session_date)
        if len({point.session_date for point in points}) != len(points):
            raise BenchmarkValidationError(f"Duplicate dates returned for {expected_name}")
        return tuple(points)


def write_benchmarks(
    histories: dict[str, tuple[BenchmarkPoint, ...]], output_path: Path
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["index_name", "session_date", "tri", "ntr"])
        writer.writeheader()
        for index_name in sorted(histories):
            for point in histories[index_name]:
                writer.writerow(
                    {
                        "index_name": point.index_name,
                        "session_date": point.session_date,
                        "tri": point.tri,
                        "ntr": point.ntr if point.ntr is not None else "",
                    }
                )
    return output_path

