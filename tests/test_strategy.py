from datetime import datetime, timedelta, timezone

import pytest

from forex_bot.market_data.models import Candle
from forex_bot.strategy.indicators import atr_wilder, ema, rsi_wilder
from forex_bot.strategy.signals import (
    SignalDirection, StrategyConfig, evaluate_signal,
)


def make_candles(closes):
    result = []
    for index, close in enumerate(closes):
        previous = closes[index - 1] if index else close
        result.append(Candle(
            timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=index),
            open=float(previous), high=float(max(previous, close) + 1),
            low=float(min(previous, close) - 1), close=float(close),
            tick_volume=100,
        ))
    return result


def config():
    return StrategyConfig(minimum_closed_bars=300)


def test_ema_seed_and_smoothing():
    values = ema([10.0, 12.0, 12.0], 2)
    assert values[0] == 10.0
    assert values[1] == pytest.approx(11.3333333333)
    assert values[2] == pytest.approx(11.7777777778)


def test_rsi_wilder_flat_and_rising_series():
    flat = rsi_wilder([10.0] * 20, 14)
    rising = rsi_wilder([float(i) for i in range(20)], 14)
    assert flat[14] == 50.0
    assert rising[14] == 100.0


def test_atr_wilder_first_value():
    candles = make_candles([100.0 + i for i in range(20)])
    values = atr_wilder(candles, 14)
    assert values[12] is None
    assert values[13] is not None
    assert values[13] > 0


def test_insufficient_history_returns_no_trade():
    result = evaluate_signal(make_candles([2000.0 + i for i in range(100)]), config())
    assert result.direction is SignalDirection.NO_TRADE
    assert "Insufficient" in result.reason


def test_no_fresh_crossover_returns_no_trade():
    closes = [2000.0 + i * 0.1 for i in range(320)]
    result = evaluate_signal(make_candles(closes), config())
    assert result.direction is SignalDirection.NO_TRADE
    assert result.candle_time is not None


def test_invalid_history_fails_closed():
    candles = make_candles([2000.0 + i * 0.1 for i in range(320)])
    candles[-1] = Candle(
        timestamp=candles[-2].timestamp,
        open=2000, high=2001, low=1999, close=2000, tick_volume=1,
    )
    result = evaluate_signal(candles, config())
    assert result.direction is SignalDirection.NO_TRADE
    assert "Invalid candle data" in result.reason


def test_config_rejects_fast_ema_not_faster_than_slow():
    with pytest.raises(ValueError):
        StrategyConfig(fast_ema_period=50, slow_ema_period=20).validate()
