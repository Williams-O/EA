from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.backtesting import engine
from forex_bot.backtesting.engine import BacktestCosts
from forex_bot.backtesting.scenarios import BacktestScenario, run_cost_scenarios
from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.strategy.signals import StrategyConfig


def _candles(count=320):
    start = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(
            start + timedelta(minutes=5 * index),
            2000.0, 2001.0, 1999.5, 2000.5, 100, 20, 0,
        )
        for index in range(count)
    ]


def _specs():
    return SymbolSpecifications(
        symbol="XAUUSD.std", digits=2, point=0.01, trade_tick_size=0.01,
        trade_tick_value=1.0, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_stops_level=0,
        trade_freeze_level=0, currency_base="XAU", currency_profit="USD",
    )


def test_cost_scenarios_keep_same_strategy_and_history_but_scale_spread(monkeypatch):
    data = _candles()
    count = len(data)

    def fake_ema(values, period):
        output = [1.0] * count
        if period == 20:
            output[300] = 2.0
        return output

    monkeypatch.setattr(engine, "ema", fake_ema)
    monkeypatch.setattr(engine, "rsi_wilder", lambda values, period: [60.0] * count)
    monkeypatch.setattr(engine, "atr_wilder", lambda values, period: [1.0] * count)
    monkeypatch.setattr(
        engine, "_find_exit",
        lambda *args, **kwargs: (302, 2001.0, "TAKE_PROFIT", 0.0, 0.0),
    )

    scenarios = (
        BacktestScenario("base", BacktestCosts(spread_multiplier=1.0)),
        BacktestScenario("wide-spread", BacktestCosts(spread_multiplier=2.0)),
    )
    results = run_cost_scenarios(
        data, _specs(), scenarios,
        strategy=StrategyConfig(minimum_closed_bars=300),
    )

    assert [item.name for item in results] == ["base", "wide-spread"]
    assert all(len(item.result.trades) == 1 for item in results)
    assert results[0].result.trades[0].spread_cost == pytest.approx(0.20)
    assert results[1].result.trades[0].spread_cost == pytest.approx(0.40)
    assert results[1].result.net_profit < results[0].result.net_profit


def test_cost_scenarios_require_unique_non_empty_names():
    data = _candles()
    with pytest.raises(ValueError, match="unique"):
        run_cost_scenarios(
            data, _specs(),
            (
                BacktestScenario("base", BacktestCosts()),
                BacktestScenario("base", BacktestCosts(spread_multiplier=2.0)),
            ),
            strategy=StrategyConfig(minimum_closed_bars=300),
        )
    with pytest.raises(ValueError, match="non-empty"):
        run_cost_scenarios(
            data, _specs(), (BacktestScenario(" ", BacktestCosts()),),
            strategy=StrategyConfig(minimum_closed_bars=300),
        )
    with pytest.raises(ValueError, match="At least one"):
        run_cost_scenarios(data, _specs(), ())
