import json

from artha.corporate_actions.ledger import classify_purpose, normalize_actions


def test_purpose_classification_extracts_adjustments_and_cash():
    assert classify_purpose("Bonus 1:1")[:3] == ("bonus", "1", "1")
    assert classify_purpose("Face Value Split From Rs 10 Per Share To Rs 2 Per Share")[:3] == (
        "split",
        "5",
        "1",
    )
    assert classify_purpose("Face Value Split From Rs 5 Per Share To Re 1 Per Share")[:3] == (
        "split",
        "5",
        "1",
    )
    assert classify_purpose("Interim Dividend - Rs 2.50 Per Share") == (
        "dividend",
        "",
        "",
        "2.50",
    )
    assert classify_purpose("Scheme Of Arrangement - Bonus NCRPS 4:1")[0] == "other"


def test_normalization_filters_to_eq_universe_and_enriches_announcement():
    payload = json.dumps(
        [
            {
                "symbol": "TEST",
                "series": "EQ",
                "subject": "Bonus 1:1",
                "exDate": "04-Nov-2026",
                "recDate": "04-Nov-2026",
                "isin": "INE000000001",
                "comp": "Test Limited",
                "faceVal": "10",
            },
            {"symbol": "OUTSIDE", "series": "EQ", "subject": "Bonus 1:1"},
            {"symbol": "TEST", "series": "BE", "subject": "Bonus 1:1"},
        ]
    ).encode()

    rows = normalize_actions(
        payload,
        universe_symbols=frozenset({"TEST"}),
        source_url="official",
        retrieved_at="2026-12-08T00:00:00+00:00",
        known_announcements={
            ("TEST", "bonus", "2026-11-04"): ("2026-10-01", "announcement")
        },
    )

    assert len(rows) == 1
    assert rows[0]["ratio_new"] == "1"
    assert rows[0]["announced_date"] == "2026-10-01"
    assert rows[0]["announcement_source_url"] == "announcement"
