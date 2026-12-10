from datetime import date
from pathlib import Path

from artha.market_data.backfill import backfill_raw_reports


def test_raw_backfill_skips_existing_canonical_report(tmp_path: Path):
    target = tmp_path / "2026-01-02"
    target.mkdir()
    (target / "equity_daily.csv").write_text("cached", encoding="utf-8")
    manifest, path = backfill_raw_reports(
        start_date=date(2026, 1, 2), end_date=date(2026, 1, 2), raw_root=tmp_path
    )
    assert manifest.skipped_existing == ("2026-01-02",)
    assert manifest.completed == ()
    assert path.exists()
