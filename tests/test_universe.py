from datetime import date
from pathlib import Path

import pytest

from artha.universe.nifty500 import Nifty500UniverseProvider, UniverseValidationError

FIXTURE = Path(__file__).parent / "fixtures" / "nifty500_sample.csv"


def test_universe_rejects_an_incomplete_constituent_set():
    with pytest.raises(UniverseValidationError, match="approximately 500"):
        Nifty500UniverseProvider.parse(
            FIXTURE.read_bytes(), effective_date=date(2026, 12, 8)
        )


def test_universe_accepts_500_unique_constituents():
    header = "Company Name,Industry,Symbol,Series,ISIN Code\n"
    rows = "".join(
        f"Company {number},Industry,S{number:03d},EQ,INE{number:09d}\n"
        for number in range(500)
    )

    snapshot = Nifty500UniverseProvider.parse(
        (header + rows).encode(), effective_date=date(2026, 12, 8)
    )

    assert len(snapshot.constituents) == 500
    assert snapshot.constituents[0].symbol == "S000"

