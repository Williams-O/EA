"""Closed-candle XAUUSD EMA trend-momentum signal evaluation.

This module is research-only. It does not size positions or submit orders.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import math

from ..market_data.models import Candle
from ..market_data.validation import validate_candles
from .indicators import atr_wilder, ema, rsi_wilder


class SignalDirection(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    NO_TRADE = "NO_TRADE"


@dataclass(frozen=True, slots=True)
class StrategyConfig:
    fast_ema_period: int = 20
    slow_ema_period: int = 50
    trend_ema_period: int = 200
    rsi_period: int = 14
    atr_period: int = 14
    minimum_closed_bars: int = 300
    atr_stop_multiple: float = 1.5
    reward_risk_ratio: float = 2.0

    def validate(self) -> None:
        periods = (
            self.fast_ema_period, self.slow_ema_period, self.trend_ema_period,
            self.rsi_period, self.atr_period, self.minimum_closed_bars,
        )
        if any(isinstance(value, bool) or not isinstance(value, int) or value <= 0
               for value in periods):
            raise ValueError("All strategy periods and minimum history must be positive integers.")
        if self.fast_ema_period >= self.slow_ema_period:
            raise ValueError("Fast EMA period must be less than slow EMA period.")
        if self.minimum_closed_bars < max(
            self.fast_ema_period, self.slow_ema_period,
            self.trend_ema_period, self.rsi_period + 1, self.atr_period,
        ):
            raise ValueError("Minimum history is shorter than an indicator's warm-up.")
        if not math.isfinite(self.atr_stop_multiple) or self.atr_stop_multiple <= 0:
            raise ValueError("ATR stop multiple must be finite and positive.")
        if not math.isfinite(self.reward_risk_ratio) or self.reward_risk_ratio <= 0:
            raise ValueError("Reward/risk ratio must be finite and positive.")


@dataclass(frozen=True, slots=True)
class Signal:
    direction: SignalDirection
    candle_time: datetime | None
    reason: str
    ema_fast: float | None = None
    ema_slow: float | None = None
    ema_trend: float | None = None
    rsi: float | None = None
    atr: float | None = None
    risk_distance: float | None = None
    reward_distance: float | None = None


def evaluate_signal(
    closed_candles: Sequence[Candle],
    config: StrategyConfig = StrategyConfig(),
    *,
    max_age_seconds: float | None = None,
    now: datetime | None = None,
) -> Signal:
    """Evaluate completed candles; caller must exclude MT5 candle zero.

    For live evaluation, callers must supply a timeframe-appropriate age limit.
    Leave the age limit unset for historical/backtest evaluation.
    """
    config.validate()
    if len(closed_candles) < config.minimum_closed_bars:
        return Signal(
            SignalDirection.NO_TRADE, None,
            f"Insufficient closed candles: {len(closed_candles)}; "
            f"{config.minimum_closed_bars} required.",
        )
    try:
        candles = validate_candles(
            closed_candles, max_age_seconds=max_age_seconds, now=now,
        )
    except (TypeError, ValueError) as exc:
        return Signal(SignalDirection.NO_TRADE, None, f"Invalid candle data: {exc}")

    closes = [candle.close for candle in candles]
    fast = ema(closes, config.fast_ema_period)
    slow = ema(closes, config.slow_ema_period)
    trend = ema(closes, config.trend_ema_period)
    rsi = rsi_wilder(closes, config.rsi_period)
    atr = atr_wilder(candles, config.atr_period)

    last = len(candles) - 1
    previous = last - 1
    required = (fast[previous], fast[last], slow[previous], slow[last],
                trend[last], rsi[last], atr[last])
    if any(value is None or not math.isfinite(value) for value in required):
        return Signal(SignalDirection.NO_TRADE, candles[last].timestamp,
                      "Required indicator value is unavailable.")

    fast_prev, fast_now, slow_prev, slow_now, trend_now, rsi_now, atr_now = required
    direction = SignalDirection.NO_TRADE
    reason = "No fresh EMA crossover."

    if fast_prev <= slow_prev and fast_now > slow_now:
        if candles[last].close > trend_now and rsi_now > 50:
            direction = SignalDirection.BUY
            reason = "Bullish EMA crossover with price above EMA200 and RSI above 50."
        else:
            reason = "Bullish crossover rejected by EMA200 trend or RSI filter."
    elif fast_prev >= slow_prev and fast_now < slow_now:
        if candles[last].close < trend_now and rsi_now < 50:
            direction = SignalDirection.SELL
            reason = "Bearish EMA crossover with price below EMA200 and RSI below 50."
        else:
            reason = "Bearish crossover rejected by EMA200 trend or RSI filter."

    if direction is SignalDirection.NO_TRADE:
        return Signal(direction, candles[last].timestamp, reason,
                      fast_now, slow_now, trend_now, rsi_now, atr_now)

    risk_distance = config.atr_stop_multiple * atr_now
    return Signal(
        direction, candles[last].timestamp, reason,
        fast_now, slow_now, trend_now, rsi_now, atr_now,
        risk_distance, risk_distance * config.reward_risk_ratio,
    )
