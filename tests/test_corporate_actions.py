import csv
from pathlib import Path

import pytest

from artha.corporate_actions.adjust import adjust_candles


def test_one_for_one_bonus_adjusts_history_and_ex_date_previous_close(tmp_path: Path):
    input_path = tmp_path / "candles.csv"
    actions_path = tmp_path / "actions.csv"
    output_path = tmp_path / "adjusted.csv"
    input_path.write_text(
        "symbol,session_date,open,high,low,close,previous_close,volume\n"
        "TEST,2026-11-03,100,110,95,104,98,1000\n"
        "TEST,2026-11-04,52,55,50,54,104,2500\n",
        encoding="utf-8",
    )
    actions_path.write_text(
        "symbol,action_type,ex_date,announced_date,ratio_new,ratio_existing,source_url\n"
        "TEST,bonus,2026-11-04,2026-10-01,1,1,official\n",
        encoding="utf-8",
    )

    assert adjust_candles(input_path, actions_path, output_path) == 2
    rows = list(csv.DictReader(output_path.open(encoding="utf-8")))

    assert float(rows[0]["adjusted_close"]) == pytest.approx(52)
    assert float(rows[0]["adjusted_volume"]) == pytest.approx(2000)
    assert float(rows[1]["adjusted_close"]) == pytest.approx(54)
    assert float(rows[1]["adjusted_previous_close"]) == pytest.approx(52)
    assert rows[1]["corporate_action_on_session"] == "bonus:1:1"

