import csv

from artha.universe.press_release import (
    _effective_date,
    merge_release_ledgers,
    parse_nifty500_section,
)


def test_effective_date_can_be_read_from_release_body():
    assert _effective_date("Changes shall become effective from March 31, 2021") is not None
    assert _effective_date("Changes shall become effective from March 31, 2021").isoformat() == "2021-03-31"


def test_parse_nifty500_section():
    text = """
    1) Nifty Next 50
    2) Nifty 500
    The following companies are being excluded:
    Sr. No. Company Name Symbol
    1 Old Company Ltd. OLD
    2 Ampersand Company Ltd. M&M
    The following companies are being included:
    Sr. No. Company Name Symbol
    1 New Company Ltd. NEW
    2 Hyphen Company Ltd. NEW-ONE
    3) Nifty 100
    """
    removed, added = parse_nifty500_section(text)
    assert removed == ["OLD", "M&M"]
    assert added == ["NEW", "NEW-ONE"]


def test_parse_nifty500_index_heading_used_by_older_releases():
    text = """
    1) NIFTY 50 Index
    2) NIFTY 500 Index
    The following company is being excluded:
    1 Old Company Ltd. OLD
    The following company is being included:
    1 New Company Ltd. NEW
    3) NIFTY MIDCAP 100 Index
    """
    removed, added = parse_nifty500_section(text)
    assert removed == ["OLD"]
    assert added == ["NEW"]


def test_parse_older_release_using_scrip_wording():
    text = """
    4) Nifty 500 Index
    The following scrips are being excluded:
    1 Old Company Ltd. OLD
    The following scrips are being included:
    1 New Company Ltd. NEW
    5) Nifty Midcap 150 Index
    """
    removed, added = parse_nifty500_section(text)
    assert removed == ["OLD"]
    assert added == ["NEW"]


def test_parse_release_allows_legitimate_security_count_change():
    text = """
    2) Nifty 500 Index
    The following companies are being excluded:
    1 Old Company Ltd. OLD
    The following companies are being included:
    1 New Company Ltd. NEW
    2 DVR Company Ltd. NEWDVR
    3) Nifty 100 Index
    """
    removed, added = parse_nifty500_section(text)
    assert removed == ["OLD"]
    assert added == ["NEW", "NEWDVR"]


def test_parse_skips_nifty500_criteria_heading_before_replacements():
    text = """
    1) NIFTY 500
    Parameter Existing Criteria Revised Criteria
    Eligible universe Companies should rank within top 800
    2) NIFTY 100
    Parameter Existing Criteria Revised Criteria
    2. Replacements on account of semi-annual review of indices
    a) NIFTY 50
    The following companies are being excluded:
    1 Wrong Old Ltd. WRONGOLD
    The following companies are being included:
    1 Wrong New Ltd. WRONGNEW
    b) NIFTY 500
    The following companies are being excluded:
    1 Correct Old Ltd. OLD
    The following companies are being included:
    1 Correct New Ltd. NEW
    c) NIFTY 100
    """
    removed, added = parse_nifty500_section(text)
    assert removed == ["OLD"]
    assert added == ["NEW"]


def test_parse_combines_multiple_nifty500_replacement_sections():
    text = """
    A. Corporate action
    1) NIFTY 500
    The following company is being excluded:
    1 First Old Ltd. OLD1
    The following company is being included:
    1 First New Ltd. NEW1
    2) NIFTY 100
    B. Portfolio concentration
    1) NIFTY 500
    The following company is being excluded:
    1 Second Old Ltd. OLD2
    The following company is being included:
    1 Second New Ltd. NEW2
    2) NIFTY Smallcap 250
    """
    removed, added = parse_nifty500_section(text)
    assert removed == ["OLD1", "OLD2"]
    assert added == ["NEW1", "NEW2"]


def test_merge_release_ledgers_sorts_and_deduplicates(tmp_path):
    releases = tmp_path / "releases"
    releases.mkdir()
    header = "effective_date,removed_symbol,added_symbol,source_url\n"
    row = "2023-01-02,OLD,NEW,https://example.test/release.pdf\n"
    (releases / "b.csv").write_text(header + row, encoding="utf-8")
    (releases / "a.csv").write_text(header + row, encoding="utf-8")

    output = merge_release_ledgers(
        release_directory=releases,
        included_paths=(),
        output_path=tmp_path / "ledger.csv",
    )

    with output.open(newline="", encoding="utf-8") as handle:
        assert list(csv.DictReader(handle)) == [
            {
                "effective_date": "2023-01-02",
                "removed_symbol": "OLD",
                "added_symbol": "NEW",
                "source_url": "https://example.test/release.pdf",
            }
        ]
