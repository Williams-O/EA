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


def test_ema_uses_sma_seed_and_smoothing():
    values = ema([10.0, 12.0, 14.0, 12.0], 2)
    assert values[0] is None
    assert values[1] == 11.0
    assert values[2] == pytest.approx(13.0)
    assert values[3] == pytest.approx(12.3333333333)


def test_ema_returns_unavailable_values_until_seed():
    assert ema([10.0, 12.0], 3) == [None, None]


def test_ema_rejects_non_finite_values():
    with pytest.raises(ValueError, match="non-finite"):
        ema([10.0, float("nan")], 2)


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


def test_stale_latest_candle_fails_closed():
    candles = make_candles([2000.0 + i * 0.1 for i in range(320)])
    result = evaluate_signal(
        candles, config(), max_age_seconds=60,
        now=candles[-1].timestamp + timedelta(minutes=2),
    )
    assert result.direction is SignalDirection.NO_TRADE
    assert "stale" in result.reason


def test_config_rejects_fast_ema_not_faster_than_slow():
    with pytest.raises(ValueError):
        StrategyConfig(fast_ema_period=50, slow_ema_period=20).validate()


def test_buy_signal_requires_fresh_bullish_cross_and_filters(monkeypatch):
    import forex_bot.strategy.signals as module

    candles = make_candles([2000.0 + i * 0.1 for i in range(300)])
    monkeypatch.setattr(module, "ema", lambda values, period: (
        [1.0] * 298 + ([10.0, 12.0] if period == 20 else
                       [11.0, 11.0] if period == 50 else [9.0, 9.0])
    ))
    monkeypatch.setattr(module, "rsi_wilder", lambda values, period: [60.0] * len(values))
    monkeypatch.setattr(module, "atr_wilder", lambda values, period: [2.0] * len(values))
    result = module.evaluate_signal(candles, config())
    assert result.direction is SignalDirection.BUY
    assert result.risk_distance == pytest.approx(3.0)
    assert result.reward_distance == pytest.approx(6.0)


def test_sell_signal_requires_fresh_bearish_cross_and_filters(monkeypatch):
    import forex_bot.strategy.signals as module

    candles = make_candles([2000.0 + i * 0.1 for i in range(300)])
    monkeypatch.setattr(module, "ema", lambda values, period: (
        [1.0] * 298 + ([12.0, 10.0] if period == 20 else
                       [11.0, 11.0] if period == 50 else [3000.0, 3000.0])
    ))
    monkeypatch.setattr(module, "rsi_wilder", lambda values, period: [40.0] * len(values))
    monkeypatch.setattr(module, "atr_wilder", lambda values, period: [2.0] * len(values))
    result = module.evaluate_signal(candles, config())
    assert result.direction is SignalDirection.SELL
    assert result.risk_distance == pytest.approx(3.0)
    assert result.reward_distance == pytest.approx(6.0)
