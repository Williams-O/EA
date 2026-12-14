from datetime import UTC, datetime, timedelta

from forex_bot.backtesting.engine import BacktestResult, Trade
from forex_bot.backtesting.report import build_performance_report, report_to_dict


def trade(entry_day, exit_day, pnl):
    start = datetime(2024, 1, entry_day, tzinfo=UTC)
    end = datetime(2024, 1, exit_day, tzinfo=UTC)
    return Trade(
        direction="BUY", signal_time=start, entry_time=start, exit_time=end,
        entry_price=2000, exit_price=2001, stop_price=1998, target_price=2004,
        exit_reason="TAKE_PROFIT", gross_profit=pnl, spread_cost=1,
        commission=0.5, swap=0, slippage=0.2, net_profit=pnl,
        initial_risk_cash=10,
    )


def result(trades):
    net = sum(item.net_profit for item in trades)
    wins = sum(item.net_profit for item in trades if item.net_profit > 0)
    losses = -sum(item.net_profit for item in trades if item.net_profit < 0)
    return BacktestResult(
        trades=tuple(trades), starting_balance=1000, ending_balance=1000 + net,
        gross_profit=net, spread_cost=len(trades), commission=0.5 * len(trades),
        swap=0, slippage=0.2 * len(trades), net_profit=net,
        profit_factor=wins / losses if losses else (float("inf") if wins else None),
        win_rate_percent=(sum(t.net_profit > 0 for t in trades) / len(trades) * 100)
        if trades else 0,
        max_drawdown_cash=5, max_drawdown_percent=0.5, expectancy_r=0.1,
        max_consecutive_losses=1,
    )


def test_report_handles_empty_results_without_division_errors():
    report = build_performance_report(
        result([]),
        period_start=datetime(2024, 1, 1, tzinfo=UTC),
        period_end=datetime(2024, 1, 10, tzinfo=UTC),
    )
    assert report.trade_count == 0
    assert report.payoff_ratio is None
    assert report.daily_sharpe is None
    assert report.market_exposure_percent == 0


def test_report_calculates_outcomes_and_exposure():
    report = build_performance_report(
        result([trade(1, 2, 20), trade(3, 4, -10)]),
        period_start=datetime(2024, 1, 1, tzinfo=UTC),
        period_end=datetime(2024, 1, 10, tzinfo=UTC),
    )
    assert report.trade_count == 2
    assert report.winning_trades == 1
    assert report.losing_trades == 1
    assert report.payoff_ratio == 2
    assert report.max_consecutive_wins == 1
    assert report.max_consecutive_losses == 1
    assert report.market_exposure_percent > 0
    assert report.daily_sharpe is not None


def test_report_serialization_removes_infinite_profit_factor():
    report = build_performance_report(
        result([trade(1, 2, 20)]),
        period_start=datetime(2024, 1, 1, tzinfo=UTC),
        period_end=datetime(2024, 1, 10, tzinfo=UTC),
    )
    assert report_to_dict(report)["profit_factor"] is None
