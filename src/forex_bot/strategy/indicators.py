"""Deterministic SMA-seeded EMA, Wilder RSI and Wilder ATR calculations."""

import math
from collections.abc import Sequence

from ..market_data.models import Candle


def ema(values: Sequence[float], period: int) -> list[float | None]:
    """Return an SMA-seeded EMA; values before the seed are unavailable."""
    if isinstance(period, bool) or not isinstance(period, int) or period <= 0:
        raise ValueError("EMA period must be a positive integer.")
    if any(not math.isfinite(float(value)) for value in values):
        raise ValueError("EMA input contains a non-finite value.")

    result: list[float | None] = [None] * len(values)
    if len(values) < period:
        return result

    alpha = 2.0 / (period + 1.0)
    current = sum(float(value) for value in values[:period]) / period
    result[period - 1] = current
    for index in range(period, len(values)):
        current = alpha * float(values[index]) + (1.0 - alpha) * current
        result[index] = current
    return result


def rsi_wilder(values: Sequence[float], period: int = 14) -> list[float | None]:
    """Calculate standard RSI using Wilder smoothing; first value appears at index=period."""
    if isinstance(period, bool) or not isinstance(period, int) or period <= 0:
        raise ValueError("RSI period must be a positive integer.")
    if any(not math.isfinite(float(value)) for value in values):
        raise ValueError("RSI input contains a non-finite value.")
    if len(values) <= period:
        return [None] * len(values)

    changes = [float(values[i]) - float(values[i - 1]) for i in range(1, len(values))]
    gains = [max(change, 0.0) for change in changes]
    losses = [max(-change, 0.0) for change in changes]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    result: list[float | None] = [None] * len(values)

    def to_rsi(gain: float, loss: float) -> float:
        if loss == 0:
            return 100.0 if gain > 0 else 50.0
        if gain == 0:
            return 0.0
        return 100.0 - (100.0 / (1.0 + gain / loss))

    result[period] = to_rsi(avg_gain, avg_loss)
    for index in range(period + 1, len(values)):
        change_index = index - 1
        avg_gain = ((avg_gain * (period - 1)) + gains[change_index]) / period
        avg_loss = ((avg_loss * (period - 1)) + losses[change_index]) / period
        result[index] = to_rsi(avg_gain, avg_loss)
    return result


def atr_wilder(candles: Sequence[Candle], period: int = 14) -> list[float | None]:
    """Calculate ATR with Wilder smoothing; first value appears at index=period-1."""
    if isinstance(period, bool) or not isinstance(period, int) or period <= 0:
        raise ValueError("ATR period must be a positive integer.")
    if len(candles) < period:
        return [None] * len(candles)

    true_ranges: list[float] = []
    previous_close: float | None = None
    for candle in candles:
        if previous_close is None:
            true_range = candle.high - candle.low
        else:
            true_range = max(
                candle.high - candle.low,
                abs(candle.high - previous_close),
                abs(candle.low - previous_close),
            )
        true_ranges.append(true_range)
        previous_close = candle.close

    result: list[float | None] = [None] * len(candles)
    current = sum(true_ranges[:period]) / period
    result[period - 1] = current
    for index in range(period, len(candles)):
        current = ((current * (period - 1)) + true_ranges[index]) / period
        result[index] = current
    return result
