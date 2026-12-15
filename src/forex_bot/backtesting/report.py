"""Structured performance summaries for reproducible backtest runs."""

import math
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta

from .engine import BacktestResult


@dataclass(frozen=True, slots=True)
class PerformanceReport:
    trade_count: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate_percent: float
    average_win_cash: float
    average_loss_cash: float
    payoff_ratio: float | None
    profit_factor: float | None
    expectancy_cash_per_trade: float
    expectancy_r: float
    net_profit: float
    gross_profit: float
    spread_cost: float
    commission: float
    swap: float
    slippage: float
    realized_max_drawdown_cash: float
    realized_max_drawdown_percent: float
    mark_to_market_max_drawdown_cash: float
    mark_to_market_max_drawdown_percent: float
    max_consecutive_wins: int
    max_consecutive_losses: int
    average_holding_hours: float
    market_exposure_percent: float
    open_position_at_end: bool
    unrealized_net_profit: float
    ending_equity: float
    daily_sharpe: float | None


def build_performance_report(
    result: BacktestResult,
    *,
    period_start: datetime,
    period_end: datetime,
) -> PerformanceReport:
    """Summarize closed-trade results over an explicit UTC test window.

    Daily Sharpe is based on daily realized equity returns, with zero-return
    days included. It is omitted when fewer than two daily observations exist
    or daily volatility is zero. It is not a substitute for mark-to-market
    intraday risk statistics. The report separately exposes closed-trade realized drawdown
    and bar-close mark-to-market drawdown; the latter is based on executable-side
    candle-close marks and remains an OHLC approximation.
    """
    if period_start.tzinfo is None or period_end.tzinfo is None:
        raise ValueError("Report period timestamps must be timezone-aware.")
    start, end = period_start.astimezone(UTC), period_end.astimezone(UTC)
    if end <= start:
        raise ValueError("period_end must be later than period_start.")

    trades = result.trades
    wins = [trade.net_profit for trade in trades if trade.net_profit > 0]
    losses = [-trade.net_profit for trade in trades if trade.net_profit < 0]
    breakeven = sum(trade.net_profit == 0 for trade in trades)
    average_win = sum(wins) / len(wins) if wins else 0.0
    average_loss = sum(losses) / len(losses) if losses else 0.0
    payoff = average_win / average_loss if average_loss else None

    streak_wins = streak_losses = max_wins = max_losses = 0
    for trade in trades:
        if trade.net_profit > 0:
            streak_wins += 1
            streak_losses = 0
        elif trade.net_profit < 0:
            streak_losses += 1
            streak_wins = 0
        else:
            streak_wins = streak_losses = 0
        max_wins = max(max_wins, streak_wins)
        max_losses = max(max_losses, streak_losses)

    holding_seconds = sum(
        max(0.0, (trade.exit_time - trade.entry_time).total_seconds())
        for trade in trades
    )
    exposure = min(1.0, holding_seconds / (end - start).total_seconds()) * 100.0

    days = (end.date() - start.date()).days + 1
    daily_pnl = {start.date() + timedelta(days=i): 0.0 for i in range(days)}
    for trade in trades:
        exit_day = trade.exit_time.astimezone(UTC).date()
        if exit_day in daily_pnl:
            daily_pnl[exit_day] += trade.net_profit
    balance = result.starting_balance
    returns = []
    for day in sorted(daily_pnl):
        if balance <= 0:
            break
        pnl = daily_pnl[day]
        returns.append(pnl / balance)
        balance += pnl
    sharpe = None
    if len(returns) >= 2:
        mean = sum(returns) / len(returns)
        variance = sum((value - mean) ** 2 for value in returns) / (len(returns) - 1)
        deviation = math.sqrt(variance)
        if deviation > 0:
            sharpe = mean / deviation * math.sqrt(252.0)

    return PerformanceReport(
        trade_count=len(trades),
        winning_trades=len(wins),
        losing_trades=len(losses),
        breakeven_trades=breakeven,
        win_rate_percent=result.win_rate_percent,
        average_win_cash=average_win,
        average_loss_cash=average_loss,
        payoff_ratio=payoff,
        profit_factor=result.profit_factor,
        expectancy_cash_per_trade=result.net_profit / len(trades) if trades else 0.0,
        expectancy_r=result.expectancy_r,
        net_profit=result.net_profit,
        gross_profit=result.gross_profit,
        spread_cost=result.spread_cost,
        commission=result.commission,
        swap=result.swap,
        slippage=result.slippage,
        realized_max_drawdown_cash=result.max_drawdown_cash,
        realized_max_drawdown_percent=result.max_drawdown_percent,
        mark_to_market_max_drawdown_cash=result.mark_to_market_max_drawdown_cash,
        mark_to_market_max_drawdown_percent=result.mark_to_market_max_drawdown_percent,
        max_consecutive_wins=max_wins,
        max_consecutive_losses=max(max_losses, result.max_consecutive_losses),
        average_holding_hours=holding_seconds / len(trades) / 3600.0 if trades else 0.0,
        market_exposure_percent=exposure,
        open_position_at_end=result.open_position is not None,
        unrealized_net_profit=(
            result.open_position.unrealized_net_profit
            if result.open_position is not None else 0.0
        ),
        ending_equity=(
            result.ending_equity if result.ending_equity is not None else result.ending_balance
        ),
        daily_sharpe=sharpe,
    )


def report_to_dict(report: PerformanceReport) -> dict[str, object]:
    """Return a JSON-serializable mapping; non-finite PF is represented as null."""
    values = asdict(report)
    factor = values["profit_factor"]
    if isinstance(factor, float) and not math.isfinite(factor):
        values["profit_factor"] = None
    return values
