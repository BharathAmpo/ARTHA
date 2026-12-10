import json

import pytest

from artha.benchmarks.nifty_indices import (
    BenchmarkValidationError,
    NiftyIndicesTriProvider,
)


def test_tri_response_is_double_decoded_and_sorted():
    records = [
        {"Index Name": "NIFTY 50", "Date": "03 Nov 2026", "TotalReturnsIndex": "201", "NTR_Value": "191"},
        {"Index Name": "NIFTY 50", "Date": "02 Nov 2026", "TotalReturnsIndex": "200", "NTR_Value": "190"},
    ]
    payload = json.dumps({"d": json.dumps(records)}).encode()

    points = NiftyIndicesTriProvider.parse(payload, expected_name="NIFTY 50")

    assert [point.session_date.isoformat() for point in points] == ["2026-11-02", "2026-11-03"]
    assert float(points[1].tri) == pytest.approx(201)


def test_empty_tri_response_is_rejected():
    with pytest.raises(BenchmarkValidationError, match="No TRI data"):
        NiftyIndicesTriProvider.parse(b'{"d":"[]"}', expected_name="NIFTY 50")

