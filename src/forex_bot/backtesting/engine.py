"""Conservative event-driven OHLC backtester for the approved XAUUSD baseline."""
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


def _cash_value(price_distance: float, specs: SymbolSpecifications, lots: float) -> float:
    return (price_distance / specs.trade_tick_size) * specs.trade_tick_value * lots


def run_backtest(
    candles: list[Candle],
    specs: SymbolSpecifications,
    *,
    strategy: StrategyConfig | None = None,
    costs: BacktestCosts | None = None,
    starting_balance: float = 10_000.0,
) -> BacktestResult:
    """Simulate one position at a time; fixed volume only, no order execution.

    Signals use completed bars; entry is at the next bar open. Spread is approximated
    from each bar's recorded spread_points. If SL and TP are both touched in one bar,
    SL wins. Gaps through a stop fill at the worse bar open. This is not tick simulation.
    """
    strategy = strategy or StrategyConfig()
    costs = costs or BacktestCosts()
    strategy.validate()
    costs.validate()
    specs.validate()
    if starting_balance <= 0:
        raise ValueError("starting_balance must be positive.")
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
        entry_half_spread = entry_bar.spread_points * specs.point / 2.0
        raw_entry = entry_bar.open + entry_half_spread if direction == "BUY" else entry_bar.open - entry_half_spread
        entry = raw_entry + costs.slippage_price if direction == "BUY" else raw_entry - costs.slippage_price
        risk = strategy.atr_stop_multiple * float(atr[cur])
        stop = entry - risk if direction == "BUY" else entry + risk
        target = entry + risk * strategy.reward_risk_ratio if direction == "BUY" else entry - risk * strategy.reward_risk_ratio

        exit_index, exit_price, exit_reason = None, None, ""
        for j in range(index + 1, len(data)):
            bar = data[j]
            half_spread = bar.spread_points * specs.point / 2.0
            if direction == "BUY":
                executable_open, executable_high, executable_low = bar.open + half_spread, bar.high, bar.low - 2 * half_spread
                stop_hit, target_hit = executable_low <= stop, executable_high >= target
                if stop_hit:
                    exit_price, exit_reason = min(stop, executable_open) - costs.slippage_price, "STOP_LOSS"
                elif target_hit:
                    exit_price, exit_reason = target - costs.slippage_price, "TAKE_PROFIT"
            else:
                executable_open, executable_high, executable_low = bar.open - half_spread, bar.high + 2 * half_spread, bar.low
                stop_hit, target_hit = executable_high >= stop, executable_low <= target
                if stop_hit:
                    exit_price, exit_reason = max(stop, executable_open) + costs.slippage_price, "STOP_LOSS"
                elif target_hit:
                    exit_price, exit_reason = target + costs.slippage_price, "TAKE_PROFIT"
            if exit_price is not None:
                exit_index = j
                break
        if exit_index is None or exit_price is None:
            break

        exit_bar = data[exit_index]
        # Remove adverse slippage embedded in fills for gross P/L, then deduct it explicitly.
        gross_entry = entry - costs.slippage_price if direction == "BUY" else entry + costs.slippage_price
        gross_exit = exit_price + costs.slippage_price if direction == "BUY" else exit_price - costs.slippage_price
        price_move = gross_exit - gross_entry if direction == "BUY" else gross_entry - gross_exit
        gross = _cash_value(price_move, specs, costs.volume_lots)
        commission = 2 * costs.commission_per_lot_per_side * costs.volume_lots
        held_days = max(0, (exit_bar.timestamp.date() - entry_bar.timestamp.date()).days)
        swap = held_days * costs.swap_per_lot_per_day * costs.volume_lots
        slippage_cash = _cash_value(2 * costs.slippage_price, specs, costs.volume_lots)
        net = gross - commission - swap - slippage_cash
        initial_risk_cash = _cash_value(risk, specs, costs.volume_lots)
        trades.append(Trade(
            direction, data[index].timestamp, entry_bar.timestamp, exit_bar.timestamp,
            entry, exit_price, stop, target, exit_reason, gross, commission, swap,
            slippage_cash, net, initial_risk_cash,
        ))
        index = exit_index + 1

    wins = [t.net_profit for t in trades if t.net_profit > 0]
    losses = [-t.net_profit for t in trades if t.net_profit < 0]
    gross_profit = sum(t.gross_profit for t in trades)
    commission_total, swap_total = sum(t.commission for t in trades), sum(t.swap for t in trades)
    slippage_total, net_total = sum(t.slippage for t in trades), sum(t.net_profit for t in trades)
    gross_wins, gross_losses = sum(wins), sum(losses)
    factor = gross_wins / gross_losses if gross_losses else (float("inf") if gross_wins else None)
    balance, peak, max_dd_cash, max_dd_pct = starting_balance, starting_balance, 0.0, 0.0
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
        tuple(trades), starting_balance, starting_balance + net_total, gross_profit,
        commission_total, swap_total, slippage_total, net_total, factor,
        len(wins) / len(trades) * 100.0 if trades else 0.0,
        max_dd_cash, max_dd_pct,
        sum(t.r_multiple for t in trades) / len(trades) if trades else 0.0,
        max_streak,
    )
