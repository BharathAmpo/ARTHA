from datetime import date
from pathlib import Path

from artha.benchmarks.nse_daily_indices import NseDailyIndexReportProvider

FIXTURE = Path(__file__).parent / "fixtures" / "nse_indices_sample.csv"


def test_daily_index_report_extracts_required_benchmarks():
    points = NseDailyIndexReportProvider.parse(
        FIXTURE.read_bytes(),
        expected_date=date(2026, 11, 30),
        required_indices={"Nifty 50", "Nifty Midcap 100", "Nifty Smallcap 100"},
    )

    assert len(points) == 3
    assert points[0].index_name == "Nifty 50"
    assert float(points[0].close) == 26150.55


def test_older_archive_month_first_fallback_url():
    session = date(2023, 4, 6)
    assert NseDailyIndexReportProvider.url_for(session).endswith("06042023.csv")
    assert NseDailyIndexReportProvider.url_for(session, month_first=True).endswith(
        "04062023.csv"
    )


def test_ambiguous_archive_date_is_matched_to_expected_session():
    payload = FIXTURE.read_text(encoding="utf-8").replace("30-11-2026", "04-06-2023")
    points = NseDailyIndexReportProvider.parse(
        payload.encode(),
        expected_date=date(2023, 4, 6),
        required_indices={"Nifty 50", "Nifty Midcap 100", "Nifty Smallcap 100"},
    )
    assert {point.session_date for point in points} == {date(2023, 4, 6)}
