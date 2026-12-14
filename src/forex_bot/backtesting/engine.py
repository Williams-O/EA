"""Conservative OHLC backtester using bid candles and ask-side spread approximation."""
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from ..market_data.models import Candle, SymbolSpecifications
from ..market_data.validation import validate_candles
from ..strategy.indicators import atr_wilder, ema, rsi_wilder
from ..strategy.signals import StrategyConfig


@dataclass(frozen=True, slots=True)
class BacktestCosts:
    volume_lots: float = 0.01
    commission_per_lot_per_side: float = 0.0
    swap_per_lot_per_day: float = 0.0
    slippage_price: float = 0.0

    def validate(self) -> None:
        values = (self.volume_lots, self.commission_per_lot_per_side,
                  self.swap_per_lot_per_day, self.slippage_price)
        if any(not math.isfinite(value) for value in values):
            raise ValueError("Backtest costs must be finite.")
        if self.volume_lots <= 0 or self.commission_per_lot_per_side < 0:
            raise ValueError("Volume must be positive and commission cannot be negative.")
        if self.swap_per_lot_per_day < 0 or self.slippage_price < 0:
            raise ValueError("Swap cost and slippage must be non-negative.")


@dataclass(frozen=True, slots=True)
class Trade:
    direction: Literal["BUY", "SELL"]
    signal_time: datetime
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    stop_price: float
    target_price: float
    exit_reason: str
    gross_profit: float
    spread_cost: float
    commission: float
    swap: float
    slippage: float
    net_profit: float
    initial_risk_cash: float

    @property
    def r_multiple(self) -> float:
        return self.net_profit / self.initial_risk_cash if self.initial_risk_cash > 0 else 0.0


@dataclass(frozen=True, slots=True)
class BacktestResult:
    trades: tuple[Trade, ...]
    starting_balance: float
    ending_balance: float
    gross_profit: float
    spread_cost: float
    commission: float
    swap: float
    slippage: float
    net_profit: float
    profit_factor: float | None
    win_rate_percent: float
    max_drawdown_cash: float
    max_drawdown_percent: float
    expectancy_r: float
    max_consecutive_losses: int


def _cash_value(distance: float, specs: SymbolSpecifications, lots: float) -> float:
    return distance / specs.trade_tick_size * specs.trade_tick_value * lots


def _spread(bar: Candle, specs: SymbolSpecifications) -> float:
    return bar.spread_points * specs.point


def _entry_fill(direction: str, bar: Candle, specs: SymbolSpecifications,
                slippage: float) -> tuple[float, float]:
    """BUY at ask; SELL at bid. Return actual fill and spread cost per lot."""
    spread = _spread(bar, specs)
    if direction == "BUY":
        return bar.open + spread + slippage, _cash_value(spread, specs, 1.0)
    return bar.open - slippage, 0.0


def _find_exit(direction: str, bars: list[Candle], start: int, stop: float,
               target: float, specs: SymbolSpecifications, slippage: float
               ) -> tuple[int, float, str, float, float] | None:
    """BUY exits at bid; SELL exits at ask. Stop wins same-bar ambiguity."""
    for index in range(start, len(bars)):
        bar = bars[index]
        spread = _spread(bar, specs)
        if direction == "BUY":
            # Bid OHLC: a long position is liquidated directly at bid.
            stop_hit, target_hit = bar.low <= stop, bar.high >= target
            if stop_hit:
                reference, reason = min(stop, bar.open), "STOP_LOSS"
            elif target_hit:
                reference, reason = target, "TAKE_PROFIT"
            else:
                continue
            fill = reference - slippage
            exit_spread_cost = 0.0
        else:
            # Ask OHLC is approximated by bid OHLC plus the bar's spread.
            ask_open, ask_high, ask_low = bar.open + spread, bar.high + spread, bar.low + spread
            stop_hit, target_hit = ask_high >= stop, ask_low <= target
            if stop_hit:
                reference, reason = max(stop, ask_open), "STOP_LOSS"
            elif target_hit:
                reference, reason = target, "TAKE_PROFIT"
            else:
                continue
            fill = reference + slippage
            exit_spread_cost = _cash_value(spread, specs, 1.0)
        return (index, fill, reason, exit_spread_cost,
                _cash_value(2.0 * slippage, specs, 1.0))
    return None


def _end_of_data_exit(direction: str, bar: Candle, index: int,
                      specs: SymbolSpecifications, slippage: float
                      ) -> tuple[int, float, str, float, float]:
    """Liquidate an unclosed position at the final completed bar close."""
    spread = _spread(bar, specs)
    if direction == "BUY":
        fill = bar.close - slippage  # Long positions close against bid.
        spread_cost = 0.0
    else:
        fill = bar.close + spread + slippage  # Short positions close against ask.
        spread_cost = _cash_value(spread, specs, 1.0)
    return (index, fill, "END_OF_DATA", spread_cost,
            _cash_value(2.0 * slippage, specs, 1.0))


def run_backtest(candles: list[Candle], specs: SymbolSpecifications, *,
                 strategy: StrategyConfig | None = None,
                 costs: BacktestCosts | None = None,
                 starting_balance: float = 10_000.0) -> BacktestResult:
    """Simulate one position at a time from bid OHLC and bar-level spread.

    Entry: BUY at ask, SELL at bid. Exit: BUY at bid, SELL at ask. Gross P&L
    is reported before spread, slippage, commission and swap; net P&L deducts
    each cost exactly once. Spread/slippage are embedded in fills and also
    itemized for reporting. Swap remains a simplified calendar-day estimate.
    This is an OHLC approximation, not tick-level execution simulation.
    """
    strategy, costs = strategy or StrategyConfig(), costs or BacktestCosts()
    strategy.validate()
    costs.validate()
    specs.validate()
    if not math.isfinite(starting_balance) or starting_balance <= 0:
        raise ValueError("starting_balance must be finite and positive.")
    if costs.volume_lots < specs.volume_min or costs.volume_lots > specs.volume_max:
        raise ValueError("Backtest volume is outside broker minimum/maximum.")
    steps = costs.volume_lots / specs.volume_step
    if abs(steps - round(steps)) > 1e-8:
        raise ValueError("Backtest volume is not aligned to broker volume_step.")
    data = validate_candles(candles)
    if len(data) < strategy.minimum_closed_bars + 2:
        raise ValueError("Not enough candles for warm-up plus entry/exit simulation.")

    closes = [c.close for c in data]
    fast, slow = ema(closes, strategy.fast_ema_period), ema(closes, strategy.slow_ema_period)
    trend, rsi = ema(closes, strategy.trend_ema_period), rsi_wilder(closes, strategy.rsi_period)
    atr = atr_wilder(data, strategy.atr_period)
    trades: list[Trade] = []
    index = strategy.minimum_closed_bars

    while index < len(data) - 1:
        prev, cur = index - 1, index
        values = (fast[prev], fast[cur], slow[prev], slow[cur], trend[cur], rsi[cur], atr[cur])
        if any(value is None for value in values):
            index += 1
            continue
        direction: str | None = None
        if fast[prev] <= slow[prev] and fast[cur] > slow[cur] and closes[cur] > trend[cur] and rsi[cur] > 50:
            direction = "BUY"
        elif fast[prev] >= slow[prev] and fast[cur] < slow[cur] and closes[cur] < trend[cur] and rsi[cur] < 50:
            direction = "SELL"
        if direction is None:
            index += 1
            continue

        entry_bar = data[index + 1]
        entry, entry_spread_per_lot = _entry_fill(direction, entry_bar, specs, costs.slippage_price)
        risk = strategy.atr_stop_multiple * float(atr[cur])
        stop = entry - risk if direction == "BUY" else entry + risk
        target = entry + risk * strategy.reward_risk_ratio if direction == "BUY" else entry - risk * strategy.reward_risk_ratio
        # Do not inspect the entry candle for exits: its OHLC includes price movement
        # that may have happened before the next-bar-open entry. Begin on the following bar.
        found = _find_exit(direction, data, index + 2, stop, target, specs, costs.slippage_price)
        if found is None:
            # Do not silently discard a live position at the end of the sample.
            # Mark it as liquidated at the final completed bar close, using the
            # executable side and configured adverse slippage.
            found = _end_of_data_exit(
                direction, data[-1], len(data) - 1, specs, costs.slippage_price,
            )
        exit_index, exit_price, reason, exit_spread_per_lot, slip_per_lot = found

        price_move = exit_price - entry if direction == "BUY" else entry - exit_price
        filled_pnl = _cash_value(price_move, specs, costs.volume_lots)
        spread_cash = (entry_spread_per_lot + exit_spread_per_lot) * costs.volume_lots
        slippage_cash = slip_per_lot * costs.volume_lots
        # Executable fills already include spread and slippage. Add those
        # amounts back to obtain pre-cost gross P&L, then deduct every cost
        # once below so the reported P&L bridge reconciles exactly.
        gross = filled_pnl + spread_cash + slippage_cash
        commission = 2.0 * costs.commission_per_lot_per_side * costs.volume_lots
        held_days = max(0, (data[exit_index].timestamp.date() - entry_bar.timestamp.date()).days)
        swap = held_days * costs.swap_per_lot_per_day * costs.volume_lots
        net = gross - spread_cash - slippage_cash - commission - swap
        risk_cash = _cash_value(risk, specs, costs.volume_lots)
        trades.append(Trade(
            direction, data[index].timestamp, entry_bar.timestamp, data[exit_index].timestamp,
            entry, exit_price, stop, target, reason, gross, spread_cash, commission,
            swap, slippage_cash, net, risk_cash,
        ))
        index = exit_index + 1

    wins = [t.net_profit for t in trades if t.net_profit > 0]
    losses = [-t.net_profit for t in trades if t.net_profit < 0]
    gross_total = sum(t.gross_profit for t in trades)
    spread_total = sum(t.spread_cost for t in trades)
    commission_total = sum(t.commission for t in trades)
    swap_total = sum(t.swap for t in trades)
    slippage_total = sum(t.slippage for t in trades)
    net_total = sum(t.net_profit for t in trades)
    factor = sum(wins) / sum(losses) if losses else (float("inf") if wins else None)
    balance = peak = starting_balance
    max_dd_cash = max_dd_pct = 0.0
    streak = max_streak = 0
    for trade in trades:
        balance += trade.net_profit
        peak = max(peak, balance)
        drawdown = peak - balance
        max_dd_cash = max(max_dd_cash, drawdown)
        max_dd_pct = max(max_dd_pct, drawdown / peak * 100.0 if peak else 0.0)
        streak = streak + 1 if trade.net_profit < 0 else 0
        max_streak = max(max_streak, streak)
    return BacktestResult(
        tuple(trades), starting_balance, starting_balance + net_total, gross_total,
        spread_total, commission_total, swap_total, slippage_total, net_total, factor,
        len(wins) / len(trades) * 100.0 if trades else 0.0,
        max_dd_cash, max_dd_pct,
        sum(t.r_multiple for t in trades) / len(trades) if trades else 0.0,
        max_streak,
    )
