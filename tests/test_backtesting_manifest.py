from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.backtesting.engine import BacktestCosts
from forex_bot.backtesting.manifest import (
    assess_data_quality,
    build_run_manifest,
    candle_data_sha256,
    manifest_to_json,
)
from forex_bot.backtesting.splits import SplitConfig, split_chronologically
from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.strategy.signals import StrategyConfig


def _candles(count=20):
    start = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(start + timedelta(minutes=5 * i), 2000.0, 2001.0, 1999.0,
               2000.5, 100, 20, 10)
        for i in range(count)
    ]


def _specs():
    return SymbolSpecifications(
        symbol="XAUUSD.std", digits=2, point=0.01, trade_tick_size=0.01,
        trade_tick_value=1.0, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_stops_level=0,
        trade_freeze_level=0, currency_base="XAU", currency_profit="USD",
    )


def _manifest(data, **overrides):
    args = {
        "broker": "Lirunex", "server": "Lirunex-Demo",
        "account_currency": "USD", "timeframe": "M5",
        "strategy": StrategyConfig(),
        "costs": BacktestCosts(spread_multiplier=1.0),
        "starting_balance": 10000.0, "code_revision": "abc123",
        "expected_bar_seconds": 300,
    }
    args.update(overrides)
    return build_run_manifest(data, _specs(), **args)


def test_candle_hash_is_stable_and_changes_when_any_candle_changes():
    data = _candles()
    assert candle_data_sha256(data) == candle_data_sha256(tuple(data))
    changed = list(data)
    changed[4] = replace(changed[4], close=changed[4].close + 0.01)
    assert candle_data_sha256(data) != candle_data_sha256(changed)


def test_manifest_hash_is_reproducible_and_sensitive_to_costs_strategy_and_data():
    data = _candles()
    baseline = _manifest(data)
    assert baseline.manifest_sha256 == _manifest(data).manifest_sha256
    assert baseline.data_sha256 == candle_data_sha256(data)
    assert baseline.manifest_sha256 != _manifest(
        data, costs=BacktestCosts(spread_multiplier=1.5)
    ).manifest_sha256
    assert baseline.manifest_sha256 != _manifest(
        data, strategy=StrategyConfig(minimum_closed_bars=301)
    ).manifest_sha256
    changed = list(data)
    changed[0] = replace(changed[0], open=2000.1)
    assert baseline.manifest_sha256 != _manifest(changed).manifest_sha256


def test_manifest_records_exact_split_boundaries_and_warmup():
    data = _candles(30)
    config = SplitConfig(
        development_fraction=0.6, validation_fraction=0.2,
        out_of_sample_fraction=0.2, warmup_bars=4,
    )
    splits = split_chronologically(data, config)
    manifest = _manifest(data, split_config=config, splits=splits)
    assert manifest.split_boundaries["development"]["start_index"] == 0
    assert manifest.split_boundaries["development"]["end_index_exclusive"] == 18
    assert manifest.split_boundaries["validation"]["start_index"] == 18
    assert manifest.split_boundaries["validation"]["warmup_bar_count"] == 4
    assert manifest.split_boundaries["out_of_sample"]["start_utc"] == (
        data[24].timestamp.isoformat(timespec="microseconds")
    )


def test_quality_report_counts_gaps_zero_volume_and_zero_spread():
    data = _candles(5)
    data[1] = replace(data[1], tick_volume=0, spread_points=0)
    data[3:] = [replace(c, timestamp=c.timestamp + timedelta(minutes=10)) for c in data[3:]]
    report = assess_data_quality(data, expected_bar_seconds=300)
    assert report.candle_count == 5
    assert report.missing_tick_volume_bars == 1
    assert report.zero_spread_bars == 1
    assert report.gap_count == 1
    assert report.estimated_missing_bars == 2
    assert report.weekday_only_gaps == 1
    assert report.weekday_only_estimated_bars == 2
    assert report.calendar_weekend_overlap_gaps == 0


def test_quality_rejects_duplicate_out_of_order_and_invalid_ohlc():
    data = _candles()
    data[5] = replace(data[5], timestamp=data[4].timestamp)
    with pytest.raises(ValueError, match="strictly increasing"):
        assess_data_quality(data, expected_bar_seconds=300)
    data = _candles()
    data[3] = replace(data[3], high=1998.0)
    with pytest.raises(ValueError, match="invalid high"):
        assess_data_quality(data)


def test_manifest_requires_explicit_broker_context_and_split_config():
    data = _candles()
    with pytest.raises(ValueError, match="explicitly supplied"):
        _manifest(data, broker=" ")
    config = SplitConfig()
    splits = split_chronologically(_candles(30), config)
    with pytest.raises(ValueError, match="split_config"):
        _manifest(_candles(30), splits=splits)


def test_manifest_json_is_stable_and_contains_hashes():
    manifest = _manifest(_candles())
    serialized = manifest_to_json(manifest)
    assert serialized == manifest_to_json(manifest)
    assert manifest.manifest_sha256 in serialized
    assert manifest.data_sha256 in serialized



def test_quality_separates_weekend_overlapping_gaps_from_weekday_only_gaps():
    friday = datetime(2024, 1, 5, 23, 45, tzinfo=UTC)
    data = [
        Candle(friday, 2000.0, 2001.0, 1999.0, 2000.5, 100, 20, 10),
        Candle(friday + timedelta(days=3, minutes=15), 2000.0, 2001.0,
               1999.0, 2000.5, 100, 20, 10),
    ]
    report = assess_data_quality(data, expected_bar_seconds=900)
    assert report.gap_count == 1
    assert report.calendar_weekend_overlap_gaps == 1
    assert report.calendar_weekend_overlap_estimated_bars == report.estimated_missing_bars
    assert report.weekday_only_gaps == 0
    assert report.weekday_only_estimated_bars == 0
