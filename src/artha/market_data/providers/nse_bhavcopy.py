"""Adapter for NSE's official full daily equity report."""

from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from openpyxl import load_workbook

from artha.market_data.models import DailyCandle, DailyMarketSnapshot, utc_now
from artha.market_data.validation import MarketDataValidationError, validate_candle

SOURCE = "NSE_FULL_BHAVDATA"
URL_TEMPLATE = "https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{date}.csv"
LEGACY_URL_TEMPLATE = (
    "https://archives.nseindia.com/content/historical/EQUITIES/"
    "{year}/{month}/cm{day}{month}{year}bhav.csv.zip"
)


class MarketDataDownloadError(RuntimeError):
    """Raised when an exchange report cannot be downloaded."""


class ReportDateMismatchError(MarketDataValidationError):
    """Raised when an endpoint serves a report for a different session."""


class NseBhavcopyProvider:
    def __init__(self, *, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def url_for(session_date: date) -> str:
        if session_date < date(2022, 1, 1):
            return LEGACY_URL_TEMPLATE.format(
                year=session_date.strftime("%Y"),
                month=session_date.strftime("%b").upper(),
                day=session_date.strftime("%d"),
            )
        return URL_TEMPLATE.format(date=session_date.strftime("%d%m%Y"))

    def fetch(self, session_date: date) -> DailyMarketSnapshot:
        payload, url = self.download(session_date)
        return self.parse(payload, expected_date=session_date, source_url=url)

    def download(self, session_date: date) -> tuple[bytes, str]:
        url = self.url_for(session_date)
        request = Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ARTHA/0.1",
                "Referer": "https://www.nseindia.com/",
                "Accept": "text/csv,application/zip,application/octet-stream,*/*",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                payload = response.read()
        except (HTTPError, URLError, TimeoutError) as exc:
            raise MarketDataDownloadError(
                f"Could not download NSE report for {session_date}: {exc}"
            ) from exc
        return payload, url

    @staticmethod
    def parse(
        payload: bytes, *, expected_date: date, source_url: str = "fixture"
    ) -> DailyMarketSnapshot:
        if payload.startswith(b"PK\x03\x04"):
            try:
                with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                    csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
                    if len(csv_names) == 1:
                        payload = archive.read(csv_names[0])
                    elif "[Content_Types].xml" in archive.namelist():
                        workbook = load_workbook(io.BytesIO(payload), read_only=True, data_only=True)
                        sheet = workbook.active
                        output = io.StringIO()
                        writer = csv.writer(output)
                        for row in sheet.iter_rows(values_only=True):
                            writer.writerow(["" if value is None else value for value in row])
                        payload = output.getvalue().encode("utf-8")
                    else:
                        raise MarketDataValidationError(
                            f"Expected one CSV in NSE archive, found {len(csv_names)}"
                        )
            except zipfile.BadZipFile as exc:
                raise MarketDataValidationError("Invalid NSE ZIP archive") from exc
        text = payload.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text), skipinitialspace=True)
        if reader.fieldnames is None:
            raise MarketDataValidationError("NSE report has no header")
        reader.fieldnames = [field.strip() for field in reader.fieldnames]
        aliases = {
            "DATE1": "TIMESTAMP",
            "PREV_CLOSE": "PREVCLOSE",
            "OPEN_PRICE": "OPEN",
            "HIGH_PRICE": "HIGH",
            "LOW_PRICE": "LOW",
            "CLOSE_PRICE": "CLOSE",
            "TTL_TRD_QNTY": "TOTTRDQTY",
            "NO_OF_TRADES": "TOTALTRADES",
        }
        available = set(reader.fieldnames)
        canonical_fields = available | {
            canonical for canonical, legacy in aliases.items() if legacy in available
        }
        required = {
            "SYMBOL",
            "SERIES",
            "DATE1",
            "PREV_CLOSE",
            "OPEN_PRICE",
            "HIGH_PRICE",
            "LOW_PRICE",
            "CLOSE_PRICE",
            "TTL_TRD_QNTY",
        }
        missing = required.difference(canonical_fields)
        if missing:
            raise MarketDataValidationError(f"NSE report missing fields: {sorted(missing)}")

        candles: list[DailyCandle] = []
        for line_number, raw_row in enumerate(reader, start=2):
            row = {key.strip(): (value or "").strip() for key, value in raw_row.items()}
            for canonical, legacy in aliases.items():
                if canonical not in row and legacy in row:
                    row[canonical] = row[legacy]
            # T0 is an auxiliary same-day settlement series. It can repeat an EQ
            # symbol and NSE occasionally publishes rounded OHLC values that do
            # not contain its close, so it is not a valid research candle.
            if row["SERIES"] == "T0":
                continue
            try:
                row_date = datetime.strptime(row["DATE1"], "%d-%b-%Y").date()
                candle = DailyCandle(
                    exchange="NSE",
                    symbol=row["SYMBOL"],
                    series=row["SERIES"],
                    session_date=row_date,
                    open=Decimal(row["OPEN_PRICE"]),
                    high=Decimal(row["HIGH_PRICE"]),
                    low=Decimal(row["LOW_PRICE"]),
                    close=Decimal(row["CLOSE_PRICE"]),
                    previous_close=Decimal(row["PREV_CLOSE"]),
                    volume=int(row["TTL_TRD_QNTY"]),
                    trades=int(row["NO_OF_TRADES"]) if row.get("NO_OF_TRADES") else None,
                    source=SOURCE,
                )
            except (InvalidOperation, ValueError) as exc:
                raise ReportDateMismatchError(
                    f"Invalid NSE value on line {line_number}: {exc}"
                ) from exc
            if row_date != expected_date:
                raise ReportDateMismatchError(
                    f"{candle.symbol}: report date {row_date} != expected {expected_date}"
                )
            validate_candle(candle)
            candles.append(candle)

        if not candles:
            raise MarketDataValidationError("NSE report contains no valid candles")
        candles.sort(key=lambda candle: candle.symbol)
        return DailyMarketSnapshot(
            exchange="NSE",
            session_date=expected_date,
            source=SOURCE,
            source_url=source_url,
            collected_at=utc_now(),
            candles=tuple(candles),
        )

