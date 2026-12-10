import csv
from pathlib import Path

import pytest

from artha.backtesting.costs import DeliveryCostModel
from artha.backtesting.equal_weight import simulate_equal_weight


def test_delivery_cost_model_applies_buy_sell_and_dp_charges():
    model = DeliveryCostModel(
        profile_name="test",
        capital_rupees=100_000,
        brokerage_rate=0,
        stt_buy_rate=0.001,
        stt_sell_rate=0.001,
        exchange_transaction_rate=0,
        sebi_turnover_rate=0,
        gst_rate=0.18,
        stamp_duty_buy_rate=0.00015,
        dp_charge_per_sold_symbol=15,
        slippage_buy_rate=0,
        slippage_sell_rate=0,
    )

    assert model.estimate(buy_notional=10_000, sell_notional=5_000, sold_symbols=2) == pytest.approx(46.5)


def test_cost_aware_equal_weight_simulation(tmp_path: Path):
    features = tmp_path / "features.csv"
    with features.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["session_date", "symbol", "return_1d"])
        writer.writeheader()
        writer.writerows(
            [
                {"session_date": "2026-11-02", "symbol": "A", "return_1d": 0.10},
                {"session_date": "2026-11-02", "symbol": "B", "return_1d": 0.00},
                {"session_date": "2026-11-03", "symbol": "A", "return_1d": 0.00},
                {"session_date": "2026-11-03", "symbol": "B", "return_1d": 0.00},
            ]
        )
    model = DeliveryCostModel(
        profile_name="test",
        capital_rupees=100_000,
        brokerage_rate=0,
        stt_buy_rate=0.001,
        stt_sell_rate=0.001,
        exchange_transaction_rate=0,
        sebi_turnover_rate=0,
        gst_rate=0,
        stamp_duty_buy_rate=0,
        dp_charge_per_sold_symbol=0,
        slippage_buy_rate=0,
        slippage_sell_rate=0,
    )

    summary = simulate_equal_weight(
        features_path=features,
        cost_model=model,
        output_root=tmp_path,
        name="test",
        rebalance_every_sessions=None,
    )

    assert summary.gross_return == pytest.approx(0.05)
    assert summary.net_return == pytest.approx(0.04895)
    assert summary.total_cost_rupees == pytest.approx(100)


def test_cost_simulation_handles_point_in_time_membership_change(tmp_path: Path):
    features = tmp_path / "features.csv"
    features.write_text(
        "session_date,symbol,return_1d\n"
        "2026-01-01,A,0.01\n"
        "2026-01-02,A,0.01\n"
        "2026-01-02,NEW,0.20\n",
        encoding="utf-8",
    )
    model = DeliveryCostModel(
        profile_name="test",
        capital_rupees=100_000,
        brokerage_rate=0,
        stt_buy_rate=0,
        stt_sell_rate=0,
        exchange_transaction_rate=0,
        sebi_turnover_rate=0,
        gst_rate=0,
        stamp_duty_buy_rate=0,
        dp_charge_per_sold_symbol=0,
        slippage_buy_rate=0,
        slippage_sell_rate=0,
    )

    summary = simulate_equal_weight(
        features_path=features,
        cost_model=model,
        output_root=tmp_path,
        name="stable",
        rebalance_every_sessions=None,
    )

    assert summary.symbols == 2
    assert summary.source_symbols == 2
    assert summary.excluded_incomplete_symbols == 0
    assert summary.membership_change_events == 1

