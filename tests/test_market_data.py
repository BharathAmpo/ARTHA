import io
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from artha.market_data.models import DailyCandle
from artha.market_data.providers.nse_bhavcopy import NseBhavcopyProvider


def test_legacy_bhavcopy_zip_columns_are_normalized():
    import io
    import zipfile
    from datetime import date

    csv_data = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,"
        "TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN\n"
        "RELIANCE,EQ,960.00,970.00,955.00,965.00,965.00,958.00,1000,"
        "965000,01-DEC-2015,100,INE002A01018\n"
    )
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("cm01DEC2015bhav.csv", csv_data)

    snapshot = NseBhavcopyProvider.parse(
        payload.getvalue(),
        expected_date=date(2015, 12, 1),
        source_url="fixture.zip",
    )

    assert len(snapshot.candles) == 1
    assert snapshot.candles[0].symbol == "RELIANCE"
    assert snapshot.candles[0].volume == 1000
from artha.market_data.validation import MarketDataValidationError, validate_candle

FIXTURE = Path(__file__).parent / "fixtures" / "nse_full_bhavdata.csv"


def test_nse_report_is_mapped_to_canonical_candles():
    snapshot = NseBhavcopyProvider.parse(
        FIXTURE.read_bytes(), expected_date=date(2026, 12, 4)
    )

    assert [candle.symbol for candle in snapshot.candles] == ["INFY", "RELIANCE", "SAMPLEBE"]
    assert snapshot.candles[1].close == Decimal("1520.00")
    assert snapshot.candles[1].volume == 1_000_000
    assert snapshot.candles[2].series == "BE"


def test_zipped_nse_report_is_mapped_to_canonical_candles():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("report.csv", FIXTURE.read_bytes())

    snapshot = NseBhavcopyProvider.parse(
        buffer.getvalue(), expected_date=date(2026, 12, 4)
    )

    assert [candle.symbol for candle in snapshot.candles] == ["INFY", "RELIANCE", "SAMPLEBE"]


def test_invalid_ohlc_is_rejected():
    candle = DailyCandle(
        exchange="NSE",
        symbol="BROKEN",
        series="EQ",
        session_date=date(2026, 12, 4),
        open=Decimal(100),
        high=Decimal(99),
        low=Decimal(90),
        close=Decimal(95),
        previous_close=Decimal(94),
        volume=10,
        trades=1,
        source="TEST",
    )

    with pytest.raises(MarketDataValidationError, match="high"):
        validate_candle(candle)


def test_t0_settlement_rows_are_ignored():
    payload = FIXTURE.read_text(encoding="utf-8").rstrip() + (
        "\nINFY, T0, 04-Dec-2026, 1600.00, 1600.00, 1600.00, 1600.00, "
        "1601.00, 1601.00, 1600.00, 10, 0.01, 1, 1, 10.00\n"
    )

    snapshot = NseBhavcopyProvider.parse(
        payload.encode(), expected_date=date(2026, 12, 4)
    )

    assert [candle.symbol for candle in snapshot.candles].count("INFY") == 1

