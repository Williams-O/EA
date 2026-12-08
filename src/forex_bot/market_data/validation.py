"""Fail-closed validation for normalized OHLCV candles."""
import math
from collections.abc import Sequence
from datetime import datetime, timezone

from .models import Candle


def validate_candles(
    candles: Sequence[Candle], *, max_age_seconds: float | None = None,
    now: datetime | None = None,
) -> list[Candle]:
    """Validate chronological candles and return them unchanged in UTC order."""
    if not candles:
        raise ValueError("No candles received.")
    previous: datetime | None = None
    for index, candle in enumerate(candles):
        if candle.timestamp.tzinfo is None or candle.timestamp.utcoffset() is None:
            raise ValueError(f"Candle {index} has a naive timestamp.")
        if previous is not None and candle.timestamp <= previous:
            raise ValueError("Candle timestamps must be strictly increasing (no duplicates).")
        previous = candle.timestamp
        prices = (candle.open, candle.high, candle.low, candle.close)
        if not all(math.isfinite(value) and value > 0 for value in prices):
            raise ValueError(f"Candle {index} contains a non-finite or non-positive price.")
        if candle.high < max(candle.open, candle.close, candle.low):
            raise ValueError(f"Candle {index} has an invalid high price.")
        if candle.low > min(candle.open, candle.close, candle.high):
            raise ValueError(f"Candle {index} has an invalid low price.")
        if min(candle.tick_volume, candle.spread_points, candle.real_volume) < 0:
            raise ValueError(f"Candle {index} contains negative volume or spread.")
    if max_age_seconds is not None:
        if max_age_seconds <= 0:
            raise ValueError("max_age_seconds must be positive.")
        reference = now or datetime.now(timezone.utc)
        if reference.tzinfo is None or reference.utcoffset() is None:
            raise ValueError("now must be timezone-aware.")
        age = (reference.astimezone(timezone.utc) - candles[-1].timestamp).total_seconds()
        if age < 0 or age > max_age_seconds:
            raise ValueError(f"Latest candle is stale or future-dated (age={age:.1f}s).")
    return list(candles)
