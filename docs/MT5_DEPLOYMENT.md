# Native MetaTrader 5 deployment architecture

## Intended user experience

The live Expert Advisor is a native MQL5 program attached to a chart in MetaTrader 5:

1. Open the MT5 terminal for the desired broker and log in to a demo account.
2. Open the broker's gold chart (for example, XAUUSD, XAUUSDm, or GOLD).
3. Select the chart timeframe (M5, M15, H1, H4, etc.).
4. Compile `MQL5/Experts/XAUUSD_ChartEA.mq5` in MetaEditor and attach the resulting EA to that chart.
5. Confirm the initialization messages in the Experts and Journal tabs.

The EA reads the attached chart's `_Symbol` and `_Period`. It also reads broker company/server details from the terminal/account and reads symbol specifications directly from MT5. The chart timeframe is therefore the EA timeframe; no separate timeframe setting is required for this chart-following mode.

## Broker and symbol detection

- Broker company and server are read from the active MT5 account.
- The chart symbol is the instrument candidate.
- Gold detection first checks symbol currency metadata (base XAU and profit USD), then checks common symbol-name patterns (XAUUSD or GOLD).
- A manual override input exists for broker-specific naming that cannot be confidently identified. Use it only after manually verifying the instrument in Market Watch and the broker's contract specification.
- The EA does not silently choose among multiple gold symbols. Attach it to the intended gold chart.
- The EA reads digits, point, tick size/value, contract size, volume min/max/step, stop level and freeze level. Invalid or missing critical specifications cause initialization to fail.

## Timeframes and multiple charts

Attach a separate EA instance to each chart/timeframe you want to run. For example, attach one instance to XAUUSD M15 and another to XAUUSD H1. Each instance follows its own chart context. Multi-timeframe strategy logic is not implemented yet.

## Phase 1 scope and safety

The initial MQL5 program is intentionally read-only:
- identifies broker/account server and chart context;
- validates the chart symbol as gold (or requires a deliberate manual override);
- reads broker-reported symbol specifications;
- requests historical closed candles, excluding the forming candle;
- validates basic OHLC integrity and reports newly closed candles.

It does not generate trading signals, calculate position sizes, submit/modify/close orders, or enable live trading. Do not treat successful initialization as evidence that a strategy is profitable or ready for trading.

## Python's role

The existing Python package remains as a supporting research and data-analysis environment. Its MT5 adapter is useful for offline data collection, validation, CSV storage, research and future backtesting. It is not the chart-attached live EA. Native MT5 chart deployment is provided by the MQL5 source.

## Verification still required

This repository change cannot verify a user's local MT5 terminal or compile with the broker's installed environment. Before Phase 1 sign-off:
- compile the EA in MetaEditor (F7) and resolve any compiler errors;
- attach it to the Lirunex demo gold chart;
- confirm broker company/server, chart symbol/timeframe and specifications in the Experts log;
- verify the EA refuses a non-gold chart unless the manual override is deliberately enabled;
- verify closed-bar timestamps and data retrieval on several chart timeframes;
- repeat the checks on at least one other MT5 broker before claiming cross-broker compatibility.

Different MT5 brokers can still differ in symbol naming, trading sessions, contract specifications, account modes and execution rules. Automatic detection reduces manual configuration; it does not guarantee every broker is compatible without testing.
