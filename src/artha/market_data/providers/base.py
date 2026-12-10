"""Provider contract for exchange daily data."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from artha.market_data.models import DailyMarketSnapshot


class DailyMarketDataProvider(Protocol):
    def fetch(self, session_date: date) -> DailyMarketSnapshot: ...

