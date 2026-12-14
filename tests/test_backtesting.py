from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.backtesting import engine
from forex_bot.backtesting.engine import (
    BacktestCosts,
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


def test_backtest_evaluation_window_requires_aware_exact_candle_timestamp():
    data = candles()
    config = StrategyConfig(minimum_closed_bars=300)
    with pytest.raises(ValueError, match="timezone-aware"):
        run_backtest(data, specs(), strategy=config,
                     evaluation_start_time=datetime(2024, 1, 2))
    with pytest.raises(ValueError, match="match a candle"):
        run_backtest(data, specs(), strategy=config,
                     evaluation_start_time=datetime(2025, 1, 1, tzinfo=UTC))


def test_backtest_accepts_split_evaluation_start_after_warmup():
    data = candles()
    result = run_backtest(
        data, specs(), strategy=StrategyConfig(minimum_closed_bars=300),
        evaluation_start_time=data[310].timestamp,
    )
    assert result.trades == ()



def test_unclosed_position_is_reported_and_marked_to_final_executable_price(monkeypatch):
    data = candles(320, spread=20, open_price=2000.0, high=2001.0,
                   low=1999.5, close=2000.5)
    count = len(data)

    def fake_ema(values, period):
        output = [1.0] * count
        if period == 20:
            output[300] = 2.0
        return output

    monkeypatch.setattr(engine, "ema", fake_ema)
    monkeypatch.setattr(engine, "rsi_wilder", lambda values, period: [60.0] * count)
    monkeypatch.setattr(engine, "atr_wilder", lambda values, period: [1.0] * count)
    monkeypatch.setattr(engine, "_find_exit", lambda *args, **kwargs: None)

    result = run_backtest(
        data, specs(),
        strategy=StrategyConfig(minimum_closed_bars=300),
        costs=BacktestCosts(volume_lots=0.01, commission_per_lot_per_side=3.0,
                           slippage_price=0.05),
    )

    assert result.trades == ()
    assert result.open_position is not None
    assert result.open_position.direction == "BUY"
    assert result.open_position.mark_time == data[-1].timestamp
    assert result.open_position.mark_price == pytest.approx(2000.45)
    # The executable prices already include entry/exit spread and slippage.
    # These fields are a diagnostic breakdown and must not be deducted again.
    assert result.open_position.unrealized_gross_profit == pytest.approx(0.20)
    assert result.open_position.estimated_exit_spread_cost == pytest.approx(0.20)
    assert result.open_position.estimated_round_trip_commission == pytest.approx(0.06)
    assert result.open_position.estimated_exit_slippage == pytest.approx(0.10)
    assert result.open_position.unrealized_net_profit == pytest.approx(0.14)
    assert result.ending_balance == pytest.approx(result.starting_balance)
    assert result.ending_equity == pytest.approx(
        result.ending_balance + result.open_position.unrealized_net_profit
    )



def test_mark_to_market_curve_captures_open_buy_floating_loss_and_final_equity(monkeypatch):
    data = candles(320, spread=20, open_price=2000.0, high=2001.0,
                   low=1998.0, close=1999.5)
    count = len(data)

    def fake_ema(values, period):
        output = [1.0] * count
        if period == 20:
            output[300] = 2.0
        return output

    monkeypatch.setattr(engine, "ema", fake_ema)
    monkeypatch.setattr(engine, "rsi_wilder", lambda values, period: [60.0] * count)
    monkeypatch.setattr(engine, "atr_wilder", lambda values, period: [1.0] * count)
    monkeypatch.setattr(engine, "_find_exit", lambda *args, **kwargs: None)
    result = run_backtest(
        data, specs(), strategy=StrategyConfig(minimum_closed_bars=300),
        costs=BacktestCosts(commission_per_lot_per_side=3.0, slippage_price=0.05),
    )

    assert len(result.equity_curve) == len(data) - 300
    assert result.equity_curve[1].unrealized_net_profit < 0
    assert result.mark_to_market_max_drawdown_cash > 0
    assert result.equity_curve[-1].equity == pytest.approx(result.ending_equity)
    assert result.equity_curve[-1].drawdown_cash == pytest.approx(
        result.mark_to_market_max_drawdown_cash
    )


def test_mark_to_market_open_sell_uses_ask_side_close(monkeypatch):
    data = candles(320, spread=20, open_price=2000.0, high=2001.0,
                   low=1999.0, close=2000.5)
    count = len(data)

    def fake_ema(values, period):
        output = [1.0] * count
        if period == 20:
            output = [2.0] * count
            output[300] = 0.5
        if period == 200:
            output = [2001.0] * count
        return output

    monkeypatch.setattr(engine, "ema", fake_ema)
    monkeypatch.setattr(engine, "rsi_wilder", lambda values, period: [40.0] * count)
    monkeypatch.setattr(engine, "atr_wilder", lambda values, period: [1.0] * count)
    monkeypatch.setattr(engine, "_find_exit", lambda *args, **kwargs: None)
    result = run_backtest(
        data, specs(), strategy=StrategyConfig(minimum_closed_bars=300),
        costs=BacktestCosts(slippage_price=0.05),
    )

    assert result.open_position is not None
    assert result.open_position.direction == "SELL"
    assert result.equity_curve[-1].unrealized_net_profit < 0
    assert result.open_position.mark_price == pytest.approx(
        data[-1].close + 0.20 + 0.05
    )


def test_flat_market_equity_curve_has_zero_drawdown():
    result = run_backtest(
        candles(), specs(), strategy=StrategyConfig(minimum_closed_bars=300)
    )
    assert result.equity_curve
    assert all(point.equity == pytest.approx(result.starting_balance)
               for point in result.equity_curve)
    assert result.mark_to_market_max_drawdown_cash == 0.0
    assert result.mark_to_market_max_drawdown_percent == 0.0



def test_mark_to_market_drawdown_recovers_after_profitable_close(monkeypatch):
    data = candles(320, spread=20, open_price=2000.0, high=2001.0,
                   low=1998.0, close=1999.5)
    data[303] = Candle(
        data[303].timestamp, 2000.0, 2002.0, 1999.0, 2001.5, 100, 20, 0
    )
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
        lambda *args, **kwargs: (303, 2001.0, "TAKE_PROFIT", 0.0, 0.0),
    )
    result = run_backtest(
        data, specs(), strategy=StrategyConfig(minimum_closed_bars=300),
        costs=BacktestCosts(slippage_price=0.05),
    )

    assert result.trades
    assert result.equity_curve[1].drawdown_cash > 0
    assert result.equity_curve[3].drawdown_cash == 0
    assert result.equity_curve[3].equity > result.starting_balance



def test_closed_trade_cost_reconciliation_does_not_double_deduct_spread_or_slippage(
    monkeypatch,
):
    data = candles(320, spread=20, open_price=2000.0, high=2001.0,
                   low=1999.5, close=2000.5)
    count = len(data)

    def fake_ema(values, period):
        output = [1.0] * count
        if period == 20:
            output[300] = 2.0
        return output

    monkeypatch.setattr(engine, "ema", fake_ema)
    monkeypatch.setattr(engine, "rsi_wilder", lambda values, period: [60.0] * count)
    monkeypatch.setattr(engine, "atr_wilder", lambda values, period: [1.0] * count)
    # The exit fill is already the executable bid after adverse exit slippage.
    # The final two values are diagnostic spread/slippage cash per lot.
    monkeypatch.setattr(
        engine, "_find_exit",
        lambda *args, **kwargs: (302, 2001.0, "TAKE_PROFIT", 0.0, 10.0),
    )

    result = run_backtest(
        data, specs(), strategy=StrategyConfig(minimum_closed_bars=300),
        costs=BacktestCosts(
            volume_lots=0.01, commission_per_lot_per_side=3.0,
            swap_per_lot_per_day=5.0, slippage_price=0.05,
        ),
    )

    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.entry_price == pytest.approx(2000.25)
    assert trade.gross_profit == pytest.approx(0.75)
    assert trade.spread_cost == pytest.approx(0.20)
    assert trade.slippage == pytest.approx(0.10)
    assert trade.commission == pytest.approx(0.06)
    assert trade.swap == 0.0
    assert trade.net_profit == pytest.approx(
        trade.gross_profit - trade.commission - trade.swap
    )
    assert trade.net_profit != pytest.approx(
        trade.gross_profit - trade.spread_cost - trade.slippage - trade.commission
    )
    assert result.ending_balance == pytest.approx(
        result.starting_balance + trade.net_profit
    )
    assert result.equity_curve[-1].balance == pytest.approx(result.ending_balance)



def test_buy_take_profit_exit_uses_bid_and_adverse_slippage():
    data = candles(3, high=2005.0, low=1999.0)
    result = _find_exit("BUY", data, 1, 1990.0, 2004.0, specs(), 0.05)
    assert result is not None
    assert result[1] == pytest.approx(2003.95)
    assert result[2] == "TAKE_PROFIT"
    assert result[3] == 0.0
    assert result[4] == pytest.approx(10.0)


def test_sell_take_profit_exit_uses_ask_and_adverse_slippage():
    data = candles(3, spread=20, high=2001.0, low=1999.0)
    result = _find_exit("SELL", data, 1, 2010.0, 1999.5, specs(), 0.05)
    assert result is not None
    assert result[1] == pytest.approx(1999.55)
    assert result[2] == "TAKE_PROFIT"
    assert result[3] == pytest.approx(20.0)
    assert result[4] == pytest.approx(10.0)


def test_gap_through_sell_stop_fills_at_worse_ask_open():
    data = candles(3, spread=20, open_price=2001.5, high=2003.0,
                   low=2001.0, close=2002.0)
    result = _find_exit("SELL", data, 1, 2001.5, 1990.0, specs(), 0.05)
    assert result is not None
    assert result[1] == pytest.approx(2001.75)
    assert result[2] == "STOP_LOSS"
    assert result[3] == pytest.approx(20.0)
    assert result[4] == pytest.approx(10.0)



def test_spread_multiplier_scales_buy_entry_fill_and_diagnostic_cost():
    fill, spread_cash = _entry_fill(
        "BUY", candles(1)[0], specs(), 0.05, spread_multiplier=2.0
    )
    assert fill == pytest.approx(2000.45)
    assert spread_cash == pytest.approx(40.0)


def test_spread_multiplier_scales_sell_ask_exit():
    data = candles(3, spread=20, high=2000.9, low=1999.0)
    result = _find_exit(
        "SELL", data, 1, 2001.1, 1998.5, specs(), 0.05,
        spread_multiplier=2.0,
    )
    assert result is not None
    assert result[1] == pytest.approx(2001.15)
    assert result[2] == "STOP_LOSS"
    assert result[3] == pytest.approx(40.0)


def test_cost_configuration_rejects_negative_spread_multiplier():
    with pytest.raises(ValueError, match="spread multiplier"):
        BacktestCosts(spread_multiplier=-0.1).validate()
