# XAUUSD (Gold) EA Development Roadmap

## Goal
Build a modular, testable Python Expert Advisor (EA) for **XAUUSD (gold)**. The first release is research/demo-only. Live trading is out of scope until the strategy, risk controls, broker integration, and operational safeguards have passed documented reviews.

## Current repository status
- The repository currently contains the initial Python scaffold and configuration tests only.
- The XAUUSD Phase 1 market-data layer is **not yet present in this repository**.
- No broker/platform adapter, market-data provider, strategy engine, backtester, risk engine, or order execution is implemented.
- Trading and live trading remain disabled by default.

Do not mark a phase complete until its implementation is committed and its exit criteria are verified by tests or documented runtime evidence.

## Core engineering and safety principles
- Risk controls always override strategy signals.
- Validate with realistic spread, commission, swap, slippage, and out-of-sample data.
- Keep data, strategy, risk, execution, and monitoring modules separate.
- Never commit credentials, account identifiers, or secrets.
- No Martingale, grid averaging, loss-recovery sizing, or uncontrolled position sizing.
- Fail closed on stale, incomplete, malformed, or inconsistent market data.
- Treat broker-specific XAUUSD contract specifications as authoritative; do not assume that gold uses the same pip, point, tick, or lot conventions as a forex currency pair.
- Demo-only until the live-readiness review is complete; a completed review is not automatic authorization to trade live.

## Phase 0 — Foundation
- [x] Document project scope and roadmap
- [x] Establish Python packaging and application scaffold
- [x] Add environment-based configuration with safe defaults
- [x] Add logging and basic configuration tests
- [x] Confirm target instrument: XAUUSD (gold)
- [ ] Select broker/platform and market-data source (for example, MetaTrader 5 and the intended broker)
- [ ] Confirm broker's exact symbol name (including any suffix/prefix), account type, server timezone, trading sessions, and supported timeframes
- [ ] Confirm development and demo-account operating procedure

Exit criteria: project installs and tests pass; application starts in safe mode; no secrets are committed; instrument and broker assumptions are documented.

## Phase 1 — XAUUSD market-data layer
**Status: Not implemented in the current repository.**

- [ ] Define provider interface and normalized candle model
- [ ] Retrieve XAUUSD OHLCV candles and broker symbol specifications
- [ ] Capture bid/ask or spread data and source timestamps where available
- [ ] Validate missing, duplicate, out-of-order, stale, and malformed candles
- [ ] Validate OHLC relationships, non-finite values, and invalid/zero prices or volumes
- [ ] Normalize timestamps to timezone-aware UTC internally; preserve source/server timezone metadata
- [ ] Support broker symbol aliases/suffixes through configuration rather than hard-coded assumptions
- [ ] Persist validated market data locally with reproducible retrieval metadata
- [ ] Add fixtures and deterministic tests for normal, missing, duplicated, out-of-order, stale, and invalid data
- [ ] Verify gold-specific symbol metadata: digits, point size, tick size, tick value, contract size, minimum/maximum volume, volume step, stop/freeze levels, trading sessions, and swap rules (where exposed by the broker)
- [ ] Document data-source limitations and behavior during market closures or disconnections

Exit criteria: repeatable XAUUSD history retrieval and a demo feed are validated; timestamps and symbol specifications are handled explicitly; tests prove bad or stale data cannot reach strategy evaluation.

## Phase 2 — Strategy prototype
- [ ] Define a strategy interface returning BUY, SELL, or NO_TRADE
- [ ] Implement the initial research hypothesis: EMA 20/50 crossover, EMA 200 trend filter, and RSI 14 confirmation
- [ ] Evaluate only completed candles; prevent look-ahead bias
- [ ] Make parameters and timeframe configurable
- [ ] Add deterministic tests for signals, no-signal conditions, insufficient history, and invalid input
- [ ] Evaluate whether the initial hypothesis is suitable for XAUUSD volatility and trading sessions; do not assume currency-pair parameters transfer unchanged

Initial hypothesis (for testing only, not a recommendation): consider a long signal when EMA20 crosses above EMA50, price is above EMA200, and RSI(14) is above 50 but below a configurable upper threshold; mirror the conditions for short signals. Skip incomplete data and any trade rejected by spread, session, data-quality, or risk filters.

Provisional research timeframe: M15. This is a starting test parameter, not a confirmed broker or strategy requirement.

Exit criteria: documented strategy assumptions and deterministic signal tests pass on validated XAUUSD candles.

## Phase 3 — Backtesting and validation
- [ ] Select or build an event-driven backtesting engine
- [ ] Model XAUUSD spread, commission, swap, slippage, and realistic fills using broker-specific assumptions
- [ ] Prevent look-ahead bias, survivorship bias, and data leakage
- [ ] Separate development, validation, and out-of-sample periods
- [ ] Run walk-forward and parameter-sensitivity analysis
- [ ] Test across trending, ranging, high-volatility, and low-liquidity regimes
- [ ] Report net return, maximum drawdown, profit factor, expectancy, Sharpe ratio, trade count, and win/loss streaks
- [ ] Record data source, date range, symbol specifications, parameters, and test configuration for every run

Exit criteria: reproducible, cost-inclusive results across multiple market regimes. Historical performance does not predict future results.

## Phase 4 — Risk management
- [ ] Calculate position size from account equity, risk budget, stop distance, and broker-specific XAUUSD tick/contract values
- [ ] Set demo default risk per trade to 0.5% (configurable; subject to validation)
- [ ] Set demo default daily loss cap to 2% (configurable; subject to validation)
- [ ] Enforce maximum exposure and concurrent-position limits
- [ ] Require a valid protective stop; reject any order without one
- [ ] Add spread, volatility, stale-data, market-session, and abnormal-price filters
- [ ] Add cooldown and stop-after-loss controls
- [ ] Add emergency kill switch and fail-closed configuration validation
- [ ] Test gaps, price jumps, rejected orders, disconnects, and restart scenarios

Exit criteria: automated tests demonstrate that strategy signals cannot bypass risk limits and position sizing respects the broker's gold contract specifications.

## Phase 5 — Demo execution
- [ ] Select broker/platform and implement an adapter behind an execution interface
- [ ] Verify symbol mapping, volume steps, tick/contract values, margin, stop rules, and order semantics
- [ ] Implement idempotency, bounded retries, order reconciliation, and disconnect safety
- [ ] Run demo forward tests; audit every signal, risk decision, order, fill, modification, and exit
- [ ] Never blindly retry when order acceptance is uncertain
- [ ] Keep live trading disabled

Exit criteria: sustained demo operation with reconciled orders and no unresolved safety failures.

## Phase 6 — Monitoring and operations
- [ ] Add structured logs and an auditable event trail
- [ ] Provide dashboard visibility into EA state, data health, signals, positions, equity, drawdown, and risk limits
- [ ] Alert on disconnects, stale data, execution errors, risk-limit triggers, and kill-switch activation
- [ ] Implement restart/recovery and graceful shutdown
- [ ] Document deployment, configuration, backup, and incident-response procedures

## Phase 7 — Live-readiness review (not authorization)
- [ ] Obtain independent code, strategy, and risk review
- [ ] Demonstrate robust out-of-sample and walk-forward results
- [ ] Complete an extended demo forward test with documented results
- [ ] Verify applicable regulations, broker terms, and security requirements
- [ ] Obtain explicit human approval of any live mode and its settings
- [ ] Keep live mode disabled by default and require a separate deliberate configuration

## Provisional research configuration
- Instrument: **XAUUSD (gold)**
- Timeframe: M15 for initial research only
- Initial strategy hypothesis: EMA 20/50 crossover + EMA 200 trend filter + RSI 14 confirmation
- Stop model: ATR-based, subject to testing and broker minimum-stop constraints
- Risk/reward target: configurable and evaluated through validation, not assumed optimal
- Demo risk cap: 0.5% per trade; daily loss cap: 2% (both configurable and subject to validation)
- Environment: local development and demo account only
- Broker, exact symbol mapping, data source, server timezone, and session schedule: pending selection/confirmation

## v1 definition of done
A demo-only XAUUSD EA retrieves and validates broker-aware market data, generates reproducible signals from closed candles, backtests with realistic costs, sizes positions using gold contract specifications, executes and reconciles demo orders, halts on risk/data/connectivity faults, and produces auditable reports. Live trading is not part of v1.
