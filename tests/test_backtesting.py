from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.backtesting import engine as backtesting_engine
from forex_bot.backtesting.engine import (
    BacktestCosts,
    _end_of_data_exit,
    _entry_fill,
    _find_exit,
    run_backtest,
)
from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.strategy.signals import StrategyConfig


def candles(count=320, *, spread=20, open_price=2000.0, high=2002.0,
            low=1998.0, close=2000.0):
    start = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(start + timedelta(minutes=5 * i), open_price, high, low, close,
               100, spread, 0)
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


def test_buy_entry_pays_full_spread_and_adverse_slippage():
    fill, spread_cash = _entry_fill("BUY", candles(1)[0], specs(), 0.05)
    assert fill == pytest.approx(2000.25)
    assert spread_cash == pytest.approx(20.0)


def test_sell_entry_is_bid_and_has_no_entry_spread_charge():
    fill, spread_cash = _entry_fill("SELL", candles(1)[0], specs(), 0.05)
    assert fill == pytest.approx(1999.95)
    assert spread_cash == 0.0


def test_buy_exit_uses_bid_and_stop_wins_same_bar_tie():
    data = candles(3, high=2005.0, low=1990.0)
    result = _find_exit("BUY", data, 1, 1995.0, 2005.0, specs(), 0.0)
    assert result is not None
    assert result[0] == 1
    assert result[1] == pytest.approx(1995.0)
    assert result[2] == "STOP_LOSS"
    assert result[3] == 0.0


def test_sell_exit_uses_ask_including_full_bar_spread():
    data = candles(3, spread=20, high=2000.9, low=1999.0)
    result = _find_exit("SELL", data, 1, 2001.0, 1998.5, specs(), 0.0)
    assert result is not None
    assert result[0] == 1
    assert result[1] == pytest.approx(2001.0)
    assert result[2] == "STOP_LOSS"
    assert result[3] == pytest.approx(20.0)


def test_gaps_through_buy_stop_fill_at_worse_bid_open():
    data = candles(3, open_price=1990.0, high=1995.0, low=1988.0)
    result = _find_exit("BUY", data, 1, 1995.0, 2010.0, specs(), 0.0)
    assert result is not None
    assert result[1] == pytest.approx(1990.0)
    assert result[2] == "STOP_LOSS"


def test_cost_configuration_rejects_non_finite_values():
    with pytest.raises(ValueError, match="finite"):
        BacktestCosts(slippage_price=float("nan")).validate()


def test_backtest_does_not_use_pre_entry_movement_in_entry_bar_for_exit():
    # Signal is not generated in this flat fixture; exercise the execution boundary
    # directly: the entry bar's low/high must not be treated as post-entry history.
    data = candles(3, high=2002.0, low=1998.0)
    data[1] = Candle(data[1].timestamp, 2000.0, 2010.0, 1990.0, 2000.0, 100, 20, 0)
    result = _find_exit("BUY", data, 2, 1995.0, 2005.0, specs(), 0.0)
    assert result is None


@pytest.mark.parametrize(
    ("direction", "expected_price", "expected_spread"),
    [
        ("BUY", 2000.0, 0.0),
        ("SELL", 2000.2, 20.0),
    ],
)
def test_unclosed_position_is_liquidated_at_final_close(
    direction, expected_price, expected_spread
):
    bar = candles(1, spread=20)[0]
    result = _end_of_data_exit(direction, bar, 0, specs(), 0.0)
    assert result[0] == 0
    assert result[1] == pytest.approx(expected_price)
    assert result[2] == "END_OF_DATA"
    assert result[3] == pytest.approx(expected_spread)


@pytest.mark.parametrize("balance", [float("nan"), float("inf"), -float("inf"), 0.0, -1.0])
def test_backtest_rejects_non_finite_or_non_positive_starting_balance(balance):
    with pytest.raises(ValueError, match="finite and positive"):
        run_backtest(
            candles(), specs(),
            strategy=StrategyConfig(minimum_closed_bars=300),
            starting_balance=balance,
        )


@pytest.mark.parametrize(
    ("direction", "fast_value", "trend_value", "rsi_value", "exit_high", "exit_low",
     "expected_entry", "expected_exit"),
    [
        ("BUY", 2001.0, 1990.0, 60.0, 2007.0, 1999.0, 2000.2, 2006.2),
        ("SELL", 1999.0, 2010.0, 40.0, 2001.0, 1993.5, 2000.0, 1994.0),
    ],
)
def test_signal_to_entry_to_exit_uses_next_bar_and_correct_price_side(
    monkeypatch, direction, fast_value, trend_value, rsi_value,
    exit_high, exit_low, expected_entry, expected_exit,
):
    data = candles(303, high=2002.0, low=1998.0)
    # Deliberately make the entry candle's range cross both protective levels.
    # It must not be used because the entry occurs at that candle's open.
    data[301] = Candle(
        data[301].timestamp, 2000.0, 2010.0, 1990.0, 2000.0, 100, 20, 0,
    )
    data[302] = Candle(
        data[302].timestamp, 2000.0, exit_high, exit_low, 2000.0, 100, 20, 0,
    )

    def controlled_ema(values, period):
        result = [2000.0] * len(values)
        if period == 20:
            result[300] = fast_value
        elif period == 50:
            result[300] = 2000.0
        elif period == 200:
            result[300] = trend_value
        return result

    def controlled_rsi(values, period):
        result = [50.0] * len(values)
        result[300] = rsi_value
        return result

    def controlled_atr(values, period):
        return [2.0] * len(values)

    monkeypatch.setattr(backtesting_engine, "ema", controlled_ema)
    monkeypatch.setattr(backtesting_engine, "rsi_wilder", controlled_rsi)
    monkeypatch.setattr(backtesting_engine, "atr_wilder", controlled_atr)

    result = run_backtest(
        data, specs(), strategy=StrategyConfig(minimum_closed_bars=300),
    )

    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.direction == direction
    assert trade.signal_time == data[300].timestamp
    assert trade.entry_time == data[301].timestamp
    assert trade.exit_time == data[302].timestamp
    assert trade.entry_price == pytest.approx(expected_entry)
    assert trade.exit_price == pytest.approx(expected_exit)
    assert trade.exit_reason == "TAKE_PROFIT"



@pytest.mark.parametrize(
    ("direction", "fast_value", "trend_value", "rsi_value", "exit_high", "exit_low"),
    [
        ("BUY", 2001.0, 1990.0, 60.0, 2007.0, 1999.0),
        ("SELL", 1999.0, 2010.0, 40.0, 2001.0, 1993.5),
    ],
)
def test_reported_gross_and_costs_reconcile_to_net_pnl(
    monkeypatch, direction, fast_value, trend_value, rsi_value, exit_high, exit_low,
):
    data = candles(303, high=2002.0, low=1998.0)
    data[301] = Candle(data[301].timestamp, 2000.0, 2010.0, 1990.0, 2000.0, 100, 20, 0)
    data[302] = Candle(
        data[302].timestamp, 2000.0, exit_high, exit_low, 2000.0, 100, 20, 0,
    )

    def controlled_ema(values, period):
        result = [2000.0] * len(values)
        if period == 20:
            result[300] = fast_value
        elif period == 50:
            result[300] = 2000.0
        elif period == 200:
            result[300] = trend_value
        return result

    monkeypatch.setattr(backtesting_engine, "ema", controlled_ema)
    monkeypatch.setattr(
        backtesting_engine, "rsi_wilder",
        lambda values, period: [rsi_value if i == 300 else 50.0 for i in range(len(values))],
    )
    monkeypatch.setattr(backtesting_engine, "atr_wilder", lambda values, period: [2.0] * len(values))

    result = run_backtest(
        data, specs(), strategy=StrategyConfig(minimum_closed_bars=300),
        costs=BacktestCosts(
            volume_lots=0.01, commission_per_lot_per_side=3.5,
            swap_per_lot_per_day=0.0, slippage_price=0.05,
        ),
    )
    assert len(result.trades) == 1
    trade = result.trades[0]
    # Independent expected values for both directions:
    # 0.20 spread + 0.10 round-trip slippage + 0.07 round-trip commission.
    # Frictionless price movement is 6.25; executable P&L is 5.95;
    # net P&L after all costs is 5.88.
    assert trade.gross_profit == pytest.approx(6.25)
    assert trade.spread_cost == pytest.approx(0.20)
    assert trade.slippage == pytest.approx(0.10)
    assert trade.commission == pytest.approx(0.07)
    assert trade.swap == pytest.approx(0.0)
    assert trade.net_profit == pytest.approx(5.88)

    assert result.gross_profit == pytest.approx(6.25)
    assert result.spread_cost == pytest.approx(0.20)
    assert result.slippage == pytest.approx(0.10)
    assert result.commission == pytest.approx(0.07)
    assert result.swap == pytest.approx(0.0)
    assert result.net_profit == pytest.approx(5.88)
    assert result.ending_balance == pytest.approx(10_005.88)
    total_costs = trade.spread_cost + trade.slippage + trade.commission + trade.swap
    assert trade.gross_profit - total_costs == pytest.approx(trade.net_profit)
