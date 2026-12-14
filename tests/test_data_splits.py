from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.backtesting.splits import SplitConfig, split_chronologically
from forex_bot.market_data.models import Candle


def make_candles(count=100):
    start = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(start + timedelta(minutes=5 * i), 2000, 2001, 1999, 2000, 100)
        for i in range(count)
    ]


def test_splits_are_chronological_non_overlapping_and_cover_all_bars():
    result = split_chronologically(make_candles())
    assert len(result.development.candles) == 60
    assert len(result.validation.candles) == 20
    assert len(result.out_of_sample.candles) == 20
    assert result.development.end_index == result.validation.start_index
    assert result.validation.end_index == result.out_of_sample.start_index
    assert result.development.end_time < result.validation.start_time
    assert result.validation.warmup_candles == result.development.candles
    assert result.out_of_sample.warmup_candles == (
        result.development.candles + result.validation.candles
    )
    assert result.validation.end_time < result.out_of_sample.start_time
    assert sum(map(len, (
        result.development.candles,
        result.validation.candles,
        result.out_of_sample.candles,
    ))) == 100


def test_split_rejects_fractions_that_do_not_sum_to_one():
    with pytest.raises(ValueError, match="sum to 1.0"):
        split_chronologically(make_candles(), SplitConfig(0.7, 0.2, 0.2))


def test_split_rejects_insufficient_data():
    with pytest.raises(ValueError, match="Insufficient candles"):
        split_chronologically(make_candles(10), SplitConfig(minimum_bars_per_split=4))


def test_split_rejects_duplicate_timestamps():
    data = make_candles()
    data[50] = data[49]
    with pytest.raises(ValueError, match="strictly increasing"):
        split_chronologically(data)


def test_warmup_bars_must_be_non_negative_integer():
    with pytest.raises(ValueError, match="warmup_bars"):
        split_chronologically(make_candles(), SplitConfig(warmup_bars=-1))
