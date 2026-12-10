from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.backtesting.engine import BacktestCosts, run_backtest
from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.strategy.signals import StrategyConfig


def candles(count=320):
    start = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(start + timedelta(minutes=5 * i), 2000.0, 2002.0, 1998.0,
               2000.0, 100, 20, 0)
        for i in range(count)
    ]


def specs():
    return SymbolSpecifications(
        symbol="XAUUSD.std", digits=2, point=0.01, trade_tick_size=0.01,
        trade_tick_value=1.0, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_stops_level=0,
        trade_freeze_level=0, currency_base="XAU", currency_profit="USD",
    )


def test_backtest_accepts_valid_history_and_returns_no_trades_for_flat_market():
    result = run_backtest(candles(), specs(), strategy=StrategyConfig(minimum_closed_bars=300))
    assert result.trades == ()
    assert result.net_profit == 0
    assert result.profit_factor is None


def test_backtest_rejects_volume_not_aligned_to_broker_step():
    with pytest.raises(ValueError, match="volume_step"):
        run_backtest(
            candles(), specs(), strategy=StrategyConfig(minimum_closed_bars=300),
            costs=BacktestCosts(volume_lots=0.015),
        )


def test_backtest_requires_warmup_plus_simulation_bars():
    with pytest.raises(ValueError, match="Not enough candles"):
        run_backtest(candles(301), specs(), strategy=StrategyConfig(minimum_closed_bars=300))


def test_backtest_rejects_invalid_chronology():
    data = candles()
    data[10] = data[9]
    with pytest.raises(ValueError, match="strictly increasing"):
        run_backtest(data, specs(), strategy=StrategyConfig(minimum_closed_bars=300))
