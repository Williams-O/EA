from datetime import datetime, timedelta, timezone

import pytest

from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.market_data.validation import validate_candles


def candle(minute: int, **overrides) -> Candle:
    values = dict(
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=minute),
        open=2000.0, high=2002.0, low=1998.0, close=2001.0,
        tick_volume=100, spread_points=20, real_volume=0,
    )
    values.update(overrides)
    return Candle(**values)


def test_valid_candles_are_accepted_and_utc_normalized():
    result = validate_candles([candle(0), candle(1)])
    assert len(result) == 2
    assert result[0].timestamp.utcoffset() == timedelta(0)


def test_empty_history_is_rejected():
    with pytest.raises(ValueError, match="No candles"):
        validate_candles([])


def test_duplicate_or_out_of_order_timestamps_are_rejected():
    with pytest.raises(ValueError, match="strictly increasing"):
        validate_candles([candle(1), candle(1)])
    with pytest.raises(ValueError, match="strictly increasing"):
        validate_candles([candle(2), candle(1)])


def test_invalid_ohlc_is_rejected():
    with pytest.raises(ValueError, match="high"):
        validate_candles([candle(0, high=1999.0)])
    with pytest.raises(ValueError, match="low"):
        validate_candles([candle(0, low=2001.5)])


def test_non_positive_price_is_rejected():
    with pytest.raises(ValueError, match="non-finite or non-positive"):
        validate_candles([candle(0, close=0.0)])


def test_stale_candle_is_rejected():
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    with pytest.raises(ValueError, match="stale"):
        validate_candles([candle(0)], max_age_seconds=60, now=now)


def test_symbol_specifications_require_real_positive_values():
    specs = SymbolSpecifications(
        symbol="XAUUSD", digits=2, point=0.01, trade_tick_size=0.01,
        trade_tick_value=1.0, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_stops_level=0,
        trade_freeze_level=0,
    )
    specs.validate()
    with pytest.raises(ValueError, match="trade_tick_value"):
        SymbolSpecifications(
            symbol="XAUUSD", digits=2, point=0.01, trade_tick_size=0.01,
            trade_tick_value=0, trade_contract_size=100, volume_min=0.01,
            volume_max=100, volume_step=0.01, trade_stops_level=0,
            trade_freeze_level=0,
        ).validate()
