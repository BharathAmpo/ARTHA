"""Provider-independent validation for canonical candles."""

from __future__ import annotations

from artha.market_data.models import DailyCandle


class MarketDataValidationError(ValueError):
    """Raised when source data cannot satisfy the canonical contract."""


def validate_candle(candle: DailyCandle) -> None:
    if not candle.symbol.strip():
        raise MarketDataValidationError("symbol must not be empty")
    if candle.volume < 0:
        raise MarketDataValidationError(f"{candle.symbol}: volume must be non-negative")
    if candle.trades is not None and candle.trades < 0:
        raise MarketDataValidationError(f"{candle.symbol}: trades must be non-negative")
    prices = (
        candle.open,
        candle.high,
        candle.low,
        candle.close,
        candle.previous_close,
    )
    if any(price <= 0 for price in prices):
        raise MarketDataValidationError(f"{candle.symbol}: prices must be positive")
    if candle.high < max(candle.open, candle.close, candle.low):
        raise MarketDataValidationError(f"{candle.symbol}: high is below another OHLC value")
    if candle.low > min(candle.open, candle.close, candle.high):
        raise MarketDataValidationError(f"{candle.symbol}: low is above another OHLC value")

