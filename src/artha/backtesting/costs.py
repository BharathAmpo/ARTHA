"""Configurable Indian cash-equity delivery transaction costs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DeliveryCostModel:
    profile_name: str
    capital_rupees: float
    brokerage_rate: float
    stt_buy_rate: float
    stt_sell_rate: float
    exchange_transaction_rate: float
    sebi_turnover_rate: float
    gst_rate: float
    stamp_duty_buy_rate: float
    dp_charge_per_sold_symbol: float
    slippage_buy_rate: float
    slippage_sell_rate: float

    @classmethod
    def from_json(cls, path: Path) -> DeliveryCostModel:
        payload = json.loads(path.read_text(encoding="utf-8"))
        fields = cls.__dataclass_fields__
        return cls(**{name: payload[name] for name in fields})

    @property
    def buy_rate(self) -> float:
        service_base = (
            self.brokerage_rate
            + self.exchange_transaction_rate
            + self.sebi_turnover_rate
        )
        return (
            service_base
            + self.gst_rate * service_base
            + self.stt_buy_rate
            + self.stamp_duty_buy_rate
            + self.slippage_buy_rate
        )

    @property
    def sell_rate(self) -> float:
        service_base = (
            self.brokerage_rate
            + self.exchange_transaction_rate
            + self.sebi_turnover_rate
        )
        return (
            service_base
            + self.gst_rate * service_base
            + self.stt_sell_rate
            + self.slippage_sell_rate
        )

    def estimate(
        self,
        *,
        buy_notional: float,
        sell_notional: float,
        sold_symbols: int,
    ) -> float:
        if buy_notional < 0 or sell_notional < 0 or sold_symbols < 0:
            raise ValueError("Notionals and symbol count must be non-negative")
        return (
            buy_notional * self.buy_rate
            + sell_notional * self.sell_rate
            + sold_symbols * self.dp_charge_per_sold_symbol
        )

