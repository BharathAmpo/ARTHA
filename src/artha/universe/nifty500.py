"""Official Nifty 500 constituent snapshot adapter."""

from __future__ import annotations

import csv
import io
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from artha.market_data.models import utc_now
from artha.universe.models import IndexConstituent, UniverseSnapshot

SOURCE_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"


class UniverseDownloadError(RuntimeError):
    """Raised when the official universe file cannot be downloaded."""


class UniverseValidationError(ValueError):
    """Raised when a universe snapshot violates its expected contract."""


class Nifty500UniverseProvider:
    def __init__(self, *, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

    def fetch(self) -> UniverseSnapshot:
        request = Request(SOURCE_URL, headers={"User-Agent": "ARTHA research/0.1"})
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                payload = response.read()
        except (HTTPError, URLError, TimeoutError) as exc:
            raise UniverseDownloadError(f"Could not download Nifty 500 universe: {exc}") from exc
        return self.parse(payload, effective_date=date.today(), source_url=SOURCE_URL)

    @staticmethod
    def parse(
        payload: bytes, *, effective_date: date, source_url: str = "fixture"
    ) -> UniverseSnapshot:
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
        required = {"Company Name", "Industry", "Symbol", "Series", "ISIN Code"}
        if reader.fieldnames is None:
            raise UniverseValidationError("Nifty 500 file has no header")
        missing = required.difference(reader.fieldnames)
        if missing:
            raise UniverseValidationError(f"Nifty 500 file missing fields: {sorted(missing)}")

        constituents = tuple(
            sorted(
                (
                    IndexConstituent(
                        symbol=row["Symbol"].strip(),
                        company_name=row["Company Name"].strip(),
                        industry=row["Industry"].strip(),
                        series=row["Series"].strip(),
                        isin=row["ISIN Code"].strip(),
                    )
                    for row in reader
                ),
                key=lambda item: item.symbol,
            )
        )
        if len(constituents) < 490 or len(constituents) > 510:
            raise UniverseValidationError(
                f"Expected approximately 500 constituents, received {len(constituents)}"
            )
        symbols = [item.symbol for item in constituents]
        if len(symbols) != len(set(symbols)):
            raise UniverseValidationError("Nifty 500 file contains duplicate symbols")
        if any(not item.symbol or not item.isin for item in constituents):
            raise UniverseValidationError("Every constituent must have a symbol and ISIN")
        return UniverseSnapshot(
            index_name="NIFTY 500",
            effective_date=effective_date,
            source_url=source_url,
            collected_at=utc_now(),
            constituents=constituents,
        )

