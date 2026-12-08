# XAUUSD (Gold) EA Development Roadmap

## Goal
Build a modular, testable Python Expert Advisor (EA) for **XAUUSD (gold)**. The first release is research/demo-only. Live trading is out of scope until the strategy, risk controls, broker integration, and operational safeguards have passed documented reviews.

## Current repository status
- The initial Python scaffold is in place.
- [x] Phase 1 foundations: normalized candle and symbol-specification models, OHLCV validation, CSV persistence, and a read-only MT5 adapter have been added.
- [ ] Phase 1 live-terminal verification: connect to the selected broker's MT5 demo terminal, confirm its exact gold symbol and metadata, retrieve candles, and run tests on the user's Windows environment.
- No strategy engine, backtester, risk engine, or order execution is implemented.
- Trading and live trading remain disabled by default.

Do not mark a phase complete until its implementation is committed and its exit criteria are verified by tests or documented runtime evidence.

## Core engineering and safety principles
- Risk controls always override signals.
- Validate with realistic spread, commission, swap, slippage, and out-of-sample data.
- Keep data, strategy, risk, execution, and monitoring modules separate.
- Never commit credentials, account identifiers, or secrets.
- No Martingale, grid averaging, loss-recovery sizing, or uncontrolled position sizing.
- Fail closed on stale, incomplete, malformed, or inconsistent market data.
- Treat broker-specific XAUUSD contract specifications as authoritative; do not assume gold uses the same pip, point, tick, or lot conventions as a currency pair.
- Demo-only until the live-readiness review is complete; a completed review is not automatic authorization to trade live.

## Phase 0 — Foundation
- [x] Document project scope and roadmap
- [x] Establish Python packaging and application scaffold
- [x] Add environment-based configuration with safe defaults
- [x] Add logging and basic configuration tests
- [x] Confirm target instrument: XAUUSD (gold)
- [ ] Confirm selected broker/platform and demo account
- [ ] Confirm broker's exact symbol name (including suffix/prefix), account type, server timezone, trading sessions, and supported timeframes

Exit criteria: project installs and tests pass; application starts in safe mode; no secrets are committed; broker and instrument assumptions are documented.

## Phase 1 — XAUUSD market-data layer

### Implemented in the repository
- [x] Provider protocol and normalized candle model
- [x] MT5 adapter for historical OHLCV retrieval
- [x] Broker symbol metadata retrieval (digits, point, tick size/value, contract size, volume limits/step, stop/freeze levels, and currencies)
- [x] UTC-aware candle timestamps
- [x] Exclusion of the currently forming candle by default
- [x] OHLC, finite/positive price, volume, duplicate, and chronological-order validation
- [x] CSV persistence of validated candles
- [x] Unit tests for core model and validation behavior

### Still required before Phase 1 sign-off
- [ ] Run tests on the user's Python 3.13 Windows environment
- [ ] Install MT5 and connect to the chosen broker's demo terminal
- [ ] Confirm exact broker symbol (XAUUSD may have a suffix or different alias)
- [ ] Verify real broker-reported symbol metadata and retrieved candle history
- [ ] Add integration tests/fixtures based on observed broker behavior
- [ ] Add explicit staleness thresholds based on timeframe and market sessions; closed-market periods must not be mistaken for feed failure
- [ ] Verify missing-bar detection against the broker's trading calendar and session schedule
- [ ] Document source/server timezone and market-session behavior for the selected broker

Exit criteria: repeatable XAUUSD history retrieval from the selected broker's demo terminal; validated timestamps and symbol specifications; tests demonstrate that malformed data cannot reach strategy evaluation.

## Phase 2 — Strategy prototype
- [ ] Define a strategy interface returning BUY, SELL, or NO_TRADE
- [ ] Implement the initial research hypothesis: EMA 20/50 crossover, EMA 200 trend filter, and RSI 14 confirmation
- [ ] Evaluate only completed candles; prevent look-ahead bias
- [ ] Make parameters and timeframe configurable
- [ ] Add deterministic tests for signals, no-signal conditions, insufficient history, and invalid input
- [ ] Evaluate suitability for XAUUSD volatility and trading sessions; do not assume currency-pair parameters transfer unchanged

Initial hypothesis (for testing only): long when EMA20 crosses above EMA50, price is above EMA200, and RSI(14) is above 50 but below a configurable upper threshold; mirror for short. Skip incomplete data and trades rejected by data-quality, spread, session, or risk filters. Provisional research timeframe: M15.

Exit criteria: documented assumptions and deterministic signal tests pass on validated XAUUSD candles.

## Phase 3 — Backtesting and validation
- [ ] Select/build an event-driven backtesting engine
- [ ] Model XAUUSD spread, commission, swap, slippage, and realistic fills using broker-specific assumptions
- [ ] Prevent look-ahead bias and data leakage
- [ ] Separate development, validation, and out-of-sample periods
- [ ] Run walk-forward and parameter-sensitivity analysis
- [ ] Test trending, ranging, high-volatility, and low-liquidity regimes
- [ ] Report net return, maximum drawdown, profit factor, expectancy, Sharpe ratio, trade count, and win/loss streaks
- [ ] Record data source, date range, symbol specifications, parameters, and test configuration for every run

Exit criteria: reproducible, cost-inclusive results across multiple regimes. Historical performance does not predict future results.

## Phase 4 — Risk management
- [ ] Calculate position size from equity, risk budget, stop distance, and broker-specific XAUUSD tick/contract values
- [ ] Set demo default risk per trade to 0.5% (configurable and subject to validation)
- [ ] Set demo default daily loss cap to 2% (configurable and subject to validation)
- [ ] Enforce maximum exposure and concurrent-position limits
- [ ] Require a valid protective stop; reject orders without one
- [ ] Add spread, volatility, stale-data, session, and abnormal-price filters
- [ ] Add cooldown, stop-after-loss, and emergency kill switch
- [ ] Fail closed on invalid configuration; test gaps, jumps, rejected orders, disconnects, and restarts

Exit criteria: tests demonstrate strategy signals cannot bypass risk limits and sizing respects broker gold specifications.

## Phase 5 — Demo execution
- [ ] Select broker/platform and implement adapter behind execution interface
- [ ] Verify symbol mapping, volume steps, tick/contract values, margin, stop rules, and order semantics
- [ ] Implement idempotency, bounded retries, order reconciliation, and disconnect safety
- [ ] Run demo forward tests and audit every signal, risk decision, order, fill, modification, and exit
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
- [ ] Independent code, strategy, and risk review
- [ ] Robust out-of-sample and walk-forward results
- [ ] Extended demo forward test with documented results
- [ ] Verify applicable regulations, broker terms, and security requirements
- [ ] Explicit human approval of any live mode and settings
- [ ] Live mode disabled by default and requires separate deliberate configuration

## Provisional research configuration
- Instrument: **XAUUSD (gold)**
- Timeframe: M15 for initial research only
- Initial hypothesis: EMA 20/50 crossover + EMA 200 trend filter + RSI 14 confirmation
- Stop model: ATR-based, subject to testing and broker minimum-stop constraints
- Risk/reward: configurable and evaluated, not assumed optimal
- Demo risk cap: 0.5% per trade; daily loss cap: 2% (both subject to validation)
- Data source: MT5 Python integration; broker and exact symbol mapping pending confirmation
- Environment: local development and demo account only

## v1 definition of done
A demo-only XAUUSD EA retrieves and validates broker-aware market data, generates reproducible signals from closed candles, backtests with realistic costs, sizes positions using gold contract specifications, executes and reconciles demo orders, halts on risk/data/connectivity faults, and produces auditable reports. Live trading is not part of v1.
