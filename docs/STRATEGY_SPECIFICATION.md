# XAUUSD EMA Trend-Momentum Strategy — Specification v1.0

## 1. Purpose and status

This document defines the first research strategy for the XAUUSD Expert Advisor. It is a deterministic signal specification, not evidence of profitability and not authorization for live trading. The first implementation target is a Python research/signal engine. The native MQL5 EA will receive a separate implementation only after the Python rules and tests are stable.

**Execution status:** signal research only. No order placement, position management or live-trading enablement is included in this phase.

## 2. Instrument and timeframe

- Instrument: the broker-verified gold symbol selected by the MT5 chart (for example, XAUUSD or a broker suffix variant).
- Platform target: MetaTrader 5 / MQL5.
- Python's role: research, historical data processing, signal verification and backtesting.
- Timeframe: the selected chart/data timeframe. Test M5, M15, H1 and H4 independently; do not combine timeframes implicitly.
- Broker price and contract specifications must come from the connected broker. Do not assume universal point, pip, tick, contract or lot conventions.

## 3. Indicators

All indicators use the candle **Close** unless otherwise stated:

| Indicator | Parameters | Method |
|---|---:|---|
| Fast EMA | 20 | Exponential moving average |
| Slow EMA | 50 | Exponential moving average |
| Trend EMA | 200 | Exponential moving average |
| RSI | 14 | Wilder's smoothed gain/loss (standard RSI) |
| ATR | 14 | Wilder's smoothed true range |

Indicator inputs must be chronological and consist only of completed candles. EMA initialization uses an SMA seed over the first N closing prices, followed by the standard recursive EMA formula; EMA values before the seed are unavailable. RSI and ATR use Wilder smoothing as defined above. The initial minimum history requirement is **300 closed candles**. Indicator values are unavailable until their respective warm-up requirements are met; the strategy must return NO_TRADE when required values are unavailable.

For live signal evaluation, the caller must supply a timeframe-appropriate maximum candle age and current timezone-aware timestamp. Historical/backtest evaluation deliberately omits this live-age gate because historical candles are expected to be old. A live caller that does not configure the freshness gate is not considered production-ready.

## 4. Candle indexing and signal timing

- Candle 0 in MT5 terminology is the currently forming candle and must never confirm a signal.
- Candle 1 is the most recently completed candle (the signal candle).
- Candle 2 is the completed candle immediately before Candle 1.
- Evaluate once per newly completed candle.
- A signal is associated with the signal candle's timestamp. Never emit more than one signal for the same candle.
- The earliest possible execution, if a separately approved execution layer is later implemented, is the next available market tick. The signal candle close is not a guaranteed fill price.

## 5. Entry conditions

### BUY

All conditions must be true:

1. EMA20 on Candle 2 is less than or equal to EMA50 on Candle 2.
2. EMA20 on Candle 1 is greater than EMA50 on Candle 1 (a fresh bullish crossover).
3. Candle 1 Close is greater than EMA200 on Candle 1.
4. RSI(14) on Candle 1 is greater than 50.
5. Candle history and all required indicator values are valid.

### SELL

All conditions must be true:

1. EMA20 on Candle 2 is greater than or equal to EMA50 on Candle 2.
2. EMA20 on Candle 1 is less than EMA50 on Candle 1 (a fresh bearish crossover).
3. Candle 1 Close is less than EMA200 on Candle 1.
4. RSI(14) on Candle 1 is less than 50.
5. Candle history and all required indicator values are valid.

### NO_TRADE

Return NO_TRADE if there is no fresh crossover, either trend/momentum filter fails, history is insufficient, data is invalid, an indicator is unavailable, or an external risk/data/execution gate blocks the trade. A continuing EMA alignment without a new crossover is not a new entry signal.

## 6. Initial stop and target model

Use ATR(14) calculated on the signal candle:

- Initial risk distance: **R = 1.5 × ATR(14)**.
- BUY: theoretical SL = actual entry price − R; theoretical TP = actual entry price + 2R.
- SELL: theoretical SL = actual entry price + R; theoretical TP = actual entry price − 2R.

These are price-distance formulas, not broker-ready order prices. If execution is later authorized, recalculate from the actual fill and validate tick-size rounding, stop/freeze levels and minimum stop distance. Reject the entry if a valid protective stop cannot be placed. The research signal engine reports ATR and risk distance; it does not place orders.

## 7. Initial risk-control requirements (not yet implemented)

The following are provisional design limits to be tested and implemented before any demo execution:

- Risk budget per trade: 0.5% of current equity.
- Maximum daily loss: 2% of starting daily equity.
- Maximum one open EA position per verified gold symbol across all EA chart instances.
- Position size must use broker-reported tick size/value, contract specifications, account currency, stop distance and volume min/max/step. Round volume down to the permitted step.
- Reject a trade if the minimum permitted volume would exceed the risk budget.
- No martingale, grid, averaging down, loss-recovery sizing or unprotected position.
- Daily loss must account for realized and floating P/L. Exact treatment of existing positions at the limit must be specified before execution is built.
- Cross-chart exposure controls must be shared; chart-local counters are insufficient.

## 8. Pre-entry gates to define and validate

Before any future order submission, recheck: trading-enabled state, duplicate signal/candle, existing EA exposure, spread, margin, symbol specifications, volume constraints, stop distance, data freshness and daily risk. The spread ceiling is deliberately **not assigned a numeric value yet**; collect Lirunex spread observations by timeframe (M5, M15, H1, H4) before setting it. Any failed or uncertain check means reject the entry and log the reason.

## 9. Exit policy for the first research baseline

- Initial exit model: protective stop-loss or take-profit only.
- No automatic reversal on an opposite signal.
- No trailing stop or break-even adjustment in v1.
- Any later exit-management change requires a specification update and separate tests.

## 10. Validation plan

Test each timeframe separately: M5, M15, H1 and H4. Use broker-relevant historical XAUUSD data and model spread, commission, swap and slippage where data is available.

Record at minimum:
- net profit and gross profit/loss;
- win rate and trade count;
- profit factor;
- maximum drawdown;
- average R and expectancy;
- consecutive wins/losses;
- spread/cost assumptions, data range, symbol specifications and exact parameters.

Use development/in-sample data, separate out-of-sample validation and then a demo forward test. Include trending, ranging, high-volatility and low-liquidity regimes. Do not choose a timeframe or parameters solely because they maximize historical profit. No performance claim is valid until reproducible tests have been run.

## 11. Implementation sequence and release gates

1. Publish this specification and align the roadmap.
2. Implement a pure Python indicator and signal engine with deterministic unit tests.
3. Add historical XAUUSD data preparation and verify data quality.
4. Build an event-driven backtester with realistic cost assumptions.
5. Produce a timeframe comparison report and out-of-sample analysis.
6. Port the validated rules to native MQL5 and compare Python/MQL5 signals on identical closed-candle data.
7. Implement and test risk controls before any demo execution.
8. Conduct demo forward testing and a separate readiness review.

**No live trading is authorized by this specification.** Keep execution disabled until strategy, risk, broker compatibility and operational safety gates have passed and the user explicitly approves a separate execution phase.
