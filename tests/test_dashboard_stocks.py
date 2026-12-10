import json
from pathlib import Path

from artha.dashboard.stocks import build_stock_explorer_data


def test_stock_explorer_writes_index_and_symbol_candles(tmp_path: Path):
    features = tmp_path / "features.csv"
    features.write_text(
        "symbol,session_date,series,open,high,low,close,adjusted_open,adjusted_high,"
        "adjusted_low,adjusted_close,volume,adjusted_volume,return_1d,"
        "corporate_action_on_session\n"
        "A&B,2026-01-01,EQ,10,12,9,11,5,6,4.5,5.5,100,200,0.10,bonus:1:1\n",
        encoding="utf-8",
    )

    assert build_stock_explorer_data(features_path=features, output_root=tmp_path / "stocks") == 1
    index = json.loads((tmp_path / "stocks" / "index.json").read_text(encoding="utf-8"))
    detail = json.loads(
        (tmp_path / "stocks" / index[0]["file"]).read_text(encoding="utf-8")
    )

    assert index[0]["symbol"] == "A&B"
    assert detail["candles"][0]["adjusted"][-1] == 5.5
    assert detail["candles"][0]["action"] == "bonus:1:1"
