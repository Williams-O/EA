"""Conservative OHLC backtester using bid candles and ask-side spread approximation."""
import math
from dataclasses import dataclass
from datetime import UTC, datetime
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
    spread_multiplier: float = 1.0

    def validate(self) -> None:
        values = (self.volume_lots, self.commission_per_lot_per_side,
                  self.swap_per_lot_per_day, self.slippage_price,
                  self.spread_multiplier)
        if any(not math.isfinite(value) for value in values):
            raise ValueError("Backtest costs must be finite.")
        if self.volume_lots <= 0 or self.commission_per_lot_per_side < 0:
            raise ValueError("Volume must be positive and commission cannot be negative.")
        if (
            self.swap_per_lot_per_day < 0
            or self.slippage_price < 0
            or self.spread_multiplier < 0
        ):
            raise ValueError("Swap, slippage and spread multiplier must be non-negative.")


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
class OpenPosition:
    """Unclosed exposure marked to the final executable-side close.

    Spread and slippage estimates are diagnostic breakdowns: both are already
    embedded in entry_price and mark_price. unrealized_net_profit therefore
    deducts only commission and accrued swap, avoiding double-counting.
    """
    direction: Literal["BUY", "SELL"]
    signal_time: datetime
    entry_time: datetime
    mark_time: datetime
    entry_price: float
    mark_price: float
    stop_price: float
    target_price: float
    unrealized_gross_profit: float
    estimated_exit_spread_cost: float
    estimated_round_trip_commission: float
    accrued_swap: float
    estimated_exit_slippage: float
    unrealized_net_profit: float


@dataclass(frozen=True, slots=True)
class EquityPoint:
    """Account equity marked at each evaluated candle close."""
    timestamp: datetime
    balance: float
    unrealized_net_profit: float
    equity: float
    peak_equity: float
    drawdown_cash: float
    drawdown_percent: float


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
    open_position: OpenPosition | None = None
    ending_equity: float | None = None
    equity_curve: tuple[EquityPoint, ...] = ()
    mark_to_market_max_drawdown_cash: float = 0.0
    mark_to_market_max_drawdown_percent: float = 0.0


def _cash_value(distance: float, specs: SymbolSpecifications, lots: float) -> float:
    return distance / specs.trade_tick_size * specs.trade_tick_value * lots


def _spread(
    bar: Candle, specs: SymbolSpecifications, multiplier: float = 1.0
) -> float:
    return bar.spread_points * specs.point * multiplier


def _entry_fill(
    direction: str, bar: Candle, specs: SymbolSpecifications,
    slippage: float, spread_multiplier: float = 1.0,
) -> tuple[float, float]:
    """BUY at ask; SELL at bid. Return actual fill and spread cost per lot."""
    spread = _spread(bar, specs, spread_multiplier)
    if direction == "BUY":
        return bar.open + spread + slippage, _cash_value(spread, specs, 1.0)
    return bar.open - slippage, 0.0


def _find_exit(
    direction: str, bars: list[Candle], start: int, stop: float,
    target: float, specs: SymbolSpecifications, slippage: float,
    spread_multiplier: float = 1.0,
) -> tuple[int, float, str, float, float] | None:
    """BUY exits at bid; SELL exits at ask. Stop wins same-bar ambiguity."""
    for index in range(start, len(bars)):
        bar = bars[index]
        spread = _spread(bar, specs, spread_multiplier)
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


def _build_equity_curve(
    data: list[Candle], start_index: int, trades: list[Trade],
    open_position: OpenPosition | None, starting_balance: float,
    specs: SymbolSpecifications, costs: BacktestCosts,
) -> tuple[EquityPoint, ...]:
    """Mark account equity at each evaluated bar close without look-ahead."""
    points: list[EquityPoint] = []
    peak = starting_balance
    for bar in data[start_index:]:
        balance = starting_balance + sum(
            trade.net_profit for trade in trades if trade.exit_time <= bar.timestamp
        )
        floating = 0.0
        active_direction = None
        entry_price = 0.0
        entry_time = None
        commission = swap = 0.0
        if (
            open_position is not None
            and open_position.entry_time <= bar.timestamp
            and not any(t.entry_time <= bar.timestamp < t.exit_time for t in trades)
        ):
            active_direction = open_position.direction
            entry_price = open_position.entry_price
            entry_time = open_position.entry_time
            commission = open_position.estimated_round_trip_commission
        if active_direction is None:
            active = next(
                (t for t in trades if t.entry_time <= bar.timestamp < t.exit_time),
                None,
            )
            if active is not None:
                active_direction = active.direction
                entry_price = active.entry_price
                entry_time = active.entry_time
                commission = active.commission
        if active_direction is not None and entry_time is not None:
            spread = _spread(bar, specs, costs.spread_multiplier)
            mark = (
                bar.close - costs.slippage_price
                if active_direction == "BUY"
                else bar.close + spread + costs.slippage_price
            )
            move = mark - entry_price if active_direction == "BUY" else entry_price - mark
            gross = _cash_value(move, specs, costs.volume_lots)
            held_days = max(0, (bar.timestamp.date() - entry_time.date()).days)
            swap = held_days * costs.swap_per_lot_per_day * costs.volume_lots
            floating = gross - commission - swap
        equity = balance + floating
        peak = max(peak, equity)
        drawdown = max(0.0, peak - equity)
        points.append(EquityPoint(
            bar.timestamp, balance, floating, equity, peak, drawdown,
            drawdown / peak * 100.0 if peak > 0 else 0.0,
        ))
    return tuple(points)


def run_backtest(candles: list[Candle], specs: SymbolSpecifications, *,
                 strategy: StrategyConfig | None = None,
                 costs: BacktestCosts | None = None,
                 starting_balance: float = 10_000.0,
                 evaluation_start_time: datetime | None = None) -> BacktestResult:
    """Simulate one position at a time from bid OHLC and bar-level spread.

    Entry: BUY at ask, SELL at bid. Exit: BUY at bid, SELL at ask. Spread and
    slippage are embedded in executable fills and reported separately, not
    deducted twice. Commission and simplified calendar-day swap are deducted.
    Open-position marks use the same executable-side convention and adverse
    slippage. This is an OHLC approximation, not tick-level execution.
    """
    strategy, costs = strategy or StrategyConfig(), costs or BacktestCosts()
    strategy.validate()
    costs.validate()
    specs.validate()
    if not starting_balance > 0:
        raise ValueError("starting_balance must be positive.")
    if costs.volume_lots < specs.volume_min or costs.volume_lots > specs.volume_max:
        raise ValueError("Backtest volume is outside broker minimum/maximum.")
    steps = costs.volume_lots / specs.volume_step
    if abs(steps - round(steps)) > 1e-8:
        raise ValueError("Backtest volume is not aligned to broker volume_step.")
    data = validate_candles(candles)
    evaluation_index = strategy.minimum_closed_bars
    if evaluation_start_time is not None:
        if evaluation_start_time.tzinfo is None or evaluation_start_time.utcoffset() is None:
            raise ValueError("evaluation_start_time must be timezone-aware.")
        target_time = evaluation_start_time.astimezone(UTC)
        matching = [i for i, candle in enumerate(data) if candle.timestamp == target_time]
        if not matching:
            raise ValueError("evaluation_start_time must match a candle in the supplied data.")
        evaluation_index = matching[0]
    if len(data) < strategy.minimum_closed_bars + 2:
        raise ValueError("Not enough candles for warm-up plus entry/exit simulation.")

    closes = [c.close for c in data]
    fast, slow = ema(closes, strategy.fast_ema_period), ema(closes, strategy.slow_ema_period)
    trend, rsi = ema(closes, strategy.trend_ema_period), rsi_wilder(closes, strategy.rsi_period)
    atr = atr_wilder(data, strategy.atr_period)
    trades: list[Trade] = []
    open_position: OpenPosition | None = None
    index = max(strategy.minimum_closed_bars, evaluation_index)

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
        entry, entry_spread_per_lot = _entry_fill(
            direction, entry_bar, specs, costs.slippage_price, costs.spread_multiplier
        )
        risk = strategy.atr_stop_multiple * float(atr[cur])
        stop = entry - risk if direction == "BUY" else entry + risk
        target = entry + risk * strategy.reward_risk_ratio if direction == "BUY" else entry - risk * strategy.reward_risk_ratio
        found = _find_exit(
            direction, data, index + 1, stop, target, specs,
            costs.slippage_price, costs.spread_multiplier,
        )
        if found is None:
            # Do not silently discard a position still open at the end of history.
            final_bar = data[-1]
            final_spread = _spread(final_bar, specs, costs.spread_multiplier)
            if direction == "BUY":
                mark_price = final_bar.close - costs.slippage_price
                exit_spread_per_lot = 0.0
            else:
                mark_price = final_bar.close + final_spread + costs.slippage_price
                exit_spread_per_lot = _cash_value(final_spread, specs, 1.0)
            mark_move = mark_price - entry if direction == "BUY" else entry - mark_price
            unrealized_gross = _cash_value(mark_move, specs, costs.volume_lots)
            estimated_spread = (entry_spread_per_lot + exit_spread_per_lot) * costs.volume_lots
            estimated_commission = 2.0 * costs.commission_per_lot_per_side * costs.volume_lots
            held_days = max(0, (final_bar.timestamp.date() - entry_bar.timestamp.date()).days)
            accrued_swap = held_days * costs.swap_per_lot_per_day * costs.volume_lots
            estimated_slippage = 2.0 * _cash_value(costs.slippage_price, specs, costs.volume_lots)
            open_position = OpenPosition(
                direction, data[index].timestamp, entry_bar.timestamp, final_bar.timestamp,
                entry, mark_price, stop, target, unrealized_gross, estimated_spread,
                estimated_commission, accrued_swap, estimated_slippage,
                unrealized_gross - estimated_commission - accrued_swap,
            )
            break
        exit_index, exit_price, reason, exit_spread_per_lot, slip_per_lot = found

        price_move = exit_price - entry if direction == "BUY" else entry - exit_price
        gross = _cash_value(price_move, specs, costs.volume_lots)
        spread_cash = (entry_spread_per_lot + exit_spread_per_lot) * costs.volume_lots
        slippage_cash = slip_per_lot * costs.volume_lots
        commission = 2.0 * costs.commission_per_lot_per_side * costs.volume_lots
        held_days = max(0, (data[exit_index].timestamp.date() - entry_bar.timestamp.date()).days)
        swap = held_days * costs.swap_per_lot_per_day * costs.volume_lots
        net = gross - commission - swap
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
    equity_curve = _build_equity_curve(
        data, max(strategy.minimum_closed_bars, evaluation_index), trades,
        open_position, starting_balance, specs, costs,
    )
    mtm_dd_cash = max((point.drawdown_cash for point in equity_curve), default=0.0)
    mtm_dd_percent = max((point.drawdown_percent for point in equity_curve), default=0.0)
    return BacktestResult(
        tuple(trades), starting_balance, starting_balance + net_total, gross_total,
        spread_total, commission_total, swap_total, slippage_total, net_total, factor,
        len(wins) / len(trades) * 100.0 if trades else 0.0,
        max_dd_cash, max_dd_pct,
        sum(t.r_multiple for t in trades) / len(trades) if trades else 0.0,
        max_streak,
        open_position,
        starting_balance + net_total + (
            open_position.unrealized_net_profit if open_position is not None else 0.0
        ),
        equity_curve,
        mtm_dd_cash,
        mtm_dd_percent,
    )
