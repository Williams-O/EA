from datetime import UTC, datetime, timedelta

from forex_bot.market_data.archive import archive_historical_run
from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.market_data.spread_analysis import analyze_archive_spreads


def _archive_with_spreads(directory, spreads):
    start = datetime(2025, 2, 1, tzinfo=UTC)
    candles = [
        Candle(
            start + timedelta(minutes=5 * index),
            2700.0 + index, 2701.0 + index, 2699.0 + index, 2700.5 + index,
            100 + index, spread, 0,
        )
        for index, spread in enumerate(spreads)
    ]
    specs = SymbolSpecifications(
        symbol="XAUUSD.std", digits=2, point=0.01, trade_tick_size=0.01,
        trade_tick_value=1.0, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_stops_level=0,
        trade_freeze_level=0, currency_base="XAU", currency_profit="USD",
        currency_margin="USD",
    )
    return archive_historical_run(
        directory,
        symbol="XAUUSD.std",
        timeframe="M5",
        start=start,
        end=start + timedelta(days=1),
        candles=candles,
        specs=specs,
        account_context={
            "broker": "Lirunex Ltd", "server": "Lirunex-Demo", "account_currency": "USD",
        },
        code_revision="abc123",
    )


def test_spread_analysis_reports_distribution_and_zero_runs(tmp_path):
    artifacts = _archive_with_spreads(tmp_path, [0, 0, 10, 20, 0, 0, 0, 30])
    report = analyze_archive_spreads(artifacts["manifest"])

    assert report["valid_archive"] is True
    assert report["candle_count"] == 8
    assert report["zero_spread_bars"] == 5
    assert report["zero_spread_percent"] == 62.5
    assert report["positive_spread_bars"] == 3
    assert report["positive_spread_min_points"] == 10
    assert report["positive_spread_median_points"] == 20
    assert report["positive_spread_max_points"] == 30
    assert report["zero_spread_run_count"] == 2
    assert report["longest_zero_spread_run_bars"] == 3
    assert report["median_zero_spread_run_bars"] == 2.5
    assert report["utc_hourly_spread_rates"]["0"]["zero_spread_percent"] == 62.5


def test_spread_analysis_handles_all_zero_spread_without_fake_statistics(tmp_path):
    artifacts = _archive_with_spreads(tmp_path, [0, 0, 0])
    report = analyze_archive_spreads(artifacts["manifest"])

    assert report["positive_spread_bars"] == 0
    assert report["positive_spread_median_points"] is None
    assert report["positive_spread_p95_points"] is None
    assert report["longest_zero_spread_run_bars"] == 3
