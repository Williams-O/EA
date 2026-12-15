# XAUUSD (Gold) EA Development Roadmap

## Goal

Build a native, chart-attached MetaTrader 5 Expert Advisor in MQL5 for XAUUSD (gold). The user opens a broker's gold chart, chooses a timeframe, and attaches the EA. The EA follows that chart's symbol and timeframe automatically. Python remains the supporting environment for research, data validation, storage and backtesting.

The first release is research/demo-only. Live trading is out of scope until strategy, risk controls, broker compatibility and operational safeguards pass documented reviews.

## Current repository status

- [x] Python research scaffold and read-only MT5 market-data provider.
- [x] Initial native MQL5 chart-attached foundation added at MQL5/Experts/XAUUSD_ChartEA.mq5.
- [x] Broker/account server and chart symbol/timeframe detection implemented.
- [x] Broker-reported gold symbol specifications are read and validated.
- [x] Initial closed-candle retrieval excludes the forming candle and validates basic OHLC integrity.
- [x] Compile the MQL5 EA in MetaEditor: user-reported 0 errors and 0 warnings after version-property correction.
- [x] Verify chart attachment and data retrieval on the user's Lirunex demo terminal: user-reported successful broker/symbol/specification detection and 100 closed bars.
- [x] Verify chart timeframe auto-detection on M15 and M5: user-reported successful tests.
- [ ] Re-run Python unit tests and lint checks after the code-review corrections on the user's Windows/Python 3.13 environment.
- [ ] Test symbol detection and specifications on at least one additional MT5 broker.
- [x] Strategy v1.0 formally specified in docs/STRATEGY_SPECIFICATION.md.
- [x] Implement Python EMA/RSI/ATR indicator and closed-candle signal engine with unit tests (fresh post-review CI verification remains required).
- No position-sizing/risk engine or order execution is implemented.
- Trading/live trading remain disabled; the current MQL5 EA contains no order-placement code.

Do not mark a phase complete until implementation is committed and exit criteria are verified by tests or documented runtime evidence.

## Core engineering and safety principles

- The chart-attached EA uses _Symbol and _Period; each chart/timeframe runs as its own EA instance.
- Broker-specific symbol and contract specifications are authoritative; never assume universal gold pip, point, tick, contract or lot conventions.
- Fail closed on ambiguous gold detection, missing specifications, stale/incomplete data or invalid prices.
- Risk controls always override strategy signals.
- Validate with realistic spread, commission, swap, slippage and out-of-sample data.
- Keep data, strategy, risk, execution and monitoring modules separate.
- Never commit credentials, account identifiers or secrets.
- No Martingale, grid averaging, loss-recovery sizing or uncontrolled position sizing.
- Demo-only until a separate live-readiness review.

## Phase 0 — Foundation

- [x] Document project scope and roadmap.
- [x] Establish Python packaging and application scaffold.
- [x] Add environment-based configuration with safe defaults.
- [x] Confirm target instrument: XAUUSD (gold).
- [x] Add native MQL5 chart-attached EA source.
- [ ] Compile and verify the native EA in MetaEditor.
- [ ] Confirm selected broker/platform and demo account.
- [ ] Confirm broker's exact gold symbol, account type, server timezone, trading sessions and supported timeframes.

Exit criteria: project installs, Python tests pass, MQL5 source compiles, EA starts in safe read-only mode, no secrets are committed, and broker/instrument assumptions are documented.

## Phase 1 — XAUUSD market-data and broker-context layer

### Implemented
- [x] Python provider protocol, normalized candle model, validation and CSV persistence.
- [x] Python MT5 adapter for historical OHLCV and broker symbol metadata.
- [x] Native MQL5 chart symbol/timeframe detection.
- [x] Broker company/server identification from the connected MT5 account.
- [x] Gold detection using symbol metadata and common naming patterns, with deliberate manual override for verified unusual symbols.
- [x] Native retrieval of broker symbol specifications (digits, point, tick size/value, contract size, volume limits/step, stop/freeze levels).
- [x] Native retrieval and basic validation of closed candles; forming candle excluded.

### Still required before Phase 1 sign-off
- [ ] Compile EA in MetaEditor and resolve compiler warnings/errors.
- [ ] Attach to Lirunex demo gold chart; verify broker/server, exact symbol, timeframe and contract metadata.
- [ ] Verify M5, M15, H1 and H4 chart instances independently.
- [ ] Confirm ambiguous/non-gold charts are rejected unless manual override is deliberately enabled.
- [ ] Test broker detection and symbol metadata with another MT5 broker.
- [ ] Run Python tests on the user's Windows/Python 3.13 environment.
- [ ] Verify missing-bar/session behavior and appropriate staleness thresholds.

Exit criteria: repeatable, validated closed-candle and broker-spec retrieval on Lirunex demo MT5, plus successful compatibility checks on another MT5 broker. No malformed data may reach strategy evaluation.

## Phase 2 — Strategy prototype

- [x] Publish the formal v1.0 strategy specification in docs/STRATEGY_SPECIFICATION.md.
- [x] Define a strategy interface returning BUY, SELL or NO_TRADE.
- [x] Implement EMA 20/50 crossover, EMA 200 trend filter, RSI 14 confirmation and ATR 14 risk-distance calculation in Python.
- [x] Evaluate only the supplied completed-candle sequence; MT5 candle zero must be excluded by the data caller.
- [x] Enforce the 300-closed-bar warm-up requirement and fail closed on invalid input.
- [x] Add deterministic tests for BUY, SELL, NO_TRADE, indicator calculations, insufficient history and invalid data.
- [ ] Re-run the Python test suite and lint checks after code-review corrections; record results before marking Phase 2 complete.
- [x] Add GitHub Actions workflow for Python tests and Ruff lint on pushes and pull requests.
- [ ] Evaluate suitability for XAUUSD volatility and trading sessions.

The approved v1.0 rules and initial risk/exit assumptions are defined in docs/STRATEGY_SPECIFICATION.md. That document is authoritative; do not silently add an RSI upper/lower threshold or other filters not specified there.

## Phase 3 — Backtesting and validation

- [x] Add a first event-driven OHLC research backtester with conservative same-bar stop/target handling.
- [x] Document and regression-test executable-fill cost accounting: spread/slippage are embedded in fills and reported separately; commission/swap are deducted once.
- [x] Expand execution regression coverage for BUY/SELL stop and target exits, adverse slippage, gap-through-stop fills, and closed-trade cost reconciliation without double-deducting spread/slippage.
- [x] Add explicit caller-defined cost-sensitivity scenarios and configurable spread multiplier for reproducible spread stress testing.
- [ ] Validate corrected bid/ask spread execution model and expanded exit/cost tests in CI.
- [ ] Independently review mark-to-market curve reconciliation and compare bar-close drawdown with tick-level/intrabar data where available.
- [x] Add chronological bar-close mark-to-market equity curve, floating P&L, peak equity and cash/percentage drawdown; retain closed-trade realized drawdown as a separately named metric.
- [x] Define a reproducible historical-data, execution-cost and validation protocol in docs/BACKTESTING_PROTOCOL.md.
- [ ] Add UTC date-range export for a common Lirunex XAUUSD.std history window on M5, M15, H1 and H4.
- [ ] Verify and archive the historical data manifest and quality report before performance testing.
- [x] Add configurable spread approximation, commission, swap and slippage inputs to the research backtester; confirm actual Lirunex costs before interpreting results.
- [ ] Verify the bid-OHLC/ask-derived convention against Lirunex data; improve execution model with broker-verified cost schedules and tick-level data where available.
- [ ] Prevent look-ahead bias and data leakage; separate development, validation and out-of-sample periods.
- [ ] Run walk-forward and parameter-sensitivity analysis across trending, ranging, high-volatility and low-liquidity regimes.
- [ ] Keep development, validation and untouched out-of-sample results separate; apply conservative same-bar stop/target handling.
- [ ] Report net return, maximum drawdown, profit factor, expectancy, Sharpe ratio, trade count and win/loss streaks.
- [x] Add UTC date-range MT5 historical export and data validation (user-side retrieval still pending).
- [ ] Record data source, date range, symbol specifications, parameters and test configuration for every run.

## Phase 4 — Risk management

- [ ] Calculate position size from equity, risk budget, stop distance and broker-specific XAUUSD tick/contract values.
- [ ] Set demo default risk per trade to 0.5% and daily loss cap to 2% (configurable and subject to validation).
- [ ] Enforce maximum exposure and concurrent-position limits; require a valid protective stop.
- [ ] Add spread, volatility, stale-data, session and abnormal-price filters.
- [ ] Add cooldown, stop-after-loss and emergency kill switch.
- [ ] Test gaps, jumps, rejected orders, disconnects and restarts; fail closed on invalid configuration.

## Phase 5 — Demo execution

- [ ] Implement native MQL5 execution adapter behind a defined execution interface.
- [ ] Verify symbol mapping, volume steps, tick/contract values, margin, stop rules and order semantics on each supported broker.
- [ ] Implement idempotency, bounded retries, order reconciliation and disconnect safety.
- [ ] Run demo forward tests and audit every signal, risk decision, order, fill, modification and exit.
- [ ] Never blindly retry when order acceptance is uncertain; keep live trading disabled.

## Phase 6 — Monitoring and operations

- [ ] Add structured logs and an auditable event trail.
- [ ] Provide visibility into EA state, data health, signals, positions, equity, drawdown and risk limits.
- [ ] Alert on disconnects, stale data, execution errors, risk-limit triggers and kill-switch activation.
- [ ] Implement restart/recovery and graceful shutdown.
- [ ] Document deployment, configuration, backup and incident-response procedures.

## Phase 7 — Live-readiness review (not authorization)

- [ ] Independent code, strategy and risk review.
- [ ] Robust out-of-sample and walk-forward results.
- [ ] Extended demo forward test with documented results.
- [ ] Verify applicable regulations, broker terms and security requirements.
- [ ] Explicit human approval of any live mode and settings; live mode disabled by default.

## Provisional research configuration

- Instrument: XAUUSD (gold).
- Deployment: native MT5 chart-attached EA; chart symbol and timeframe detected from the chart.
- Initial research timeframe: M15, with other timeframes selectable by attaching to their charts.
- Approved research strategy: EMA 20/50 crossover + EMA 200 trend filter + RSI 14 confirmation; ATR 14 for initial stop-distance research.
- Strategy details, signal indexing, warm-up, risk assumptions and validation gates: docs/STRATEGY_SPECIFICATION.md.
- Demo risk cap: 0.5% per trade; daily loss cap: 2% (both subject to validation).
- Python: research, data tooling and backtesting support; not the chart-attached live engine.
- Platform: MetaTrader 5 / MQL5. Compatibility with each broker must be tested.

## v1 definition of done

A demo-only native MT5 XAUUSD EA attaches to gold charts, detects chart timeframe and broker context, retrieves and validates broker-aware market data, generates reproducible signals from closed candles, sizes positions using gold contract specifications, executes and reconciles demo orders, halts on risk/data/connectivity faults, and produces auditable reports. Python provides reproducible research and backtesting. Live trading is not part of v1.

### Phase 3 research controls — implementation update

- [x] Add deterministic chronological 60/20/20 development, validation and untouched out-of-sample partitioning; reject invalid ratios, insufficient partitions and invalid chronology. Support explicit shared UTC boundaries across M5/M15/H1/H4 datasets.
- [x] Add a structured performance report with trade outcomes, average win/loss, payoff ratio, expectancy, cost breakdown, drawdown, streaks, holding time, exposure and daily realized-return Sharpe (where mathematically defined).
- [x] Integrate split-aware warm-up context and evaluation-only trade windows into the backtest engine; ensure no trades are scored in indicator warm-up bars.
- [x] Add bar-by-bar (bar-close) mark-to-market equity curve and drawdown, including open-position floating P&L and explicit OHLC limitations; do not silently discard unresolved exposure.
- [x] Verify the report and split controls with CI and synthetic edge-case fixtures (44 tests passed; Ruff passed).


### Reproducibility and data-quality controls — implementation update

- [x] Add deterministic SHA-256 fingerprints for normalized UTC candle histories and canonical run manifests.
- [x] Record broker/server/account currency, symbol specifications, timeframe, strategy, exact costs, evaluation window, starting balance, code revision and software versions.
- [x] Record chronological split boundaries, indices and warm-up context when split results are supplied.
- [x] Add non-mutating diagnostics for interval gaps, estimated missing bars, zero tick-volume bars and zero-spread bars; reject duplicate/out-of-order timestamps and invalid OHLC.
- [x] Add MT5 export archive bundles containing a deterministic source-field snapshot, normalized candle CSV, SHA-256 hashes, and JSON run manifest with broker/server/account currency and symbol metadata.
- [x] Add an independent archive verifier for manifest integrity, exact file hashes, source/normalized parity, candle-history hash, date bounds and broker metadata.
- [x] Verify archive and integrity-check implementation in GitHub Actions: 73 tests passed and Ruff passed on commit `e7a34e37b8ba063d73f339eb90717e93111a6b52`.
- [ ] Retrieve the user's Lirunex M5, M15, H1 and H4 histories and independently verify the archived artifacts and broker metadata before interpreting results.
- [ ] Preserve any native MT5 terminal-export file separately if one is generated; the API source snapshot is a field-level serialization, not a byte-identical native terminal export.



### Lirunex M15 archive review — diagnostic correction

- [x] Review the user's existing M15 archive and verification output; no repeat export is required for this review.
- [x] Separate raw interval-gap totals into calendar weekend-overlap and weekday-only categories without assuming broker session hours or silently removing candles.
- [x] Preserve compatibility with existing version-1 archive manifests when verifying their original data-quality fields.
- [x] Document that 46,494 of 70,227 M15 bars have zero recorded spread; historical spread cannot be inferred from the point-in-time 20-point live reading.
- [ ] Verify the revised diagnostics in CI.
- [ ] Inspect the revised M15 report and classify remaining weekday-only gaps against Lirunex trading sessions/holidays before data sign-off.
- [ ] Confirm historical spread, commission and swap assumptions from broker evidence or use clearly labelled stress scenarios; current zero-cost archive defaults are placeholders, not verified charges.
- [ ] Only after data and cost gates pass, run the fixed EMA 20/50 + EMA 200 + RSI 14 strategy research with chronological development/validation/OOS splits.


### Historical spread diagnostics — implementation update

- [x] Add a verified-archive spread analysis command reporting zero-spread frequency, positive-spread distribution, contiguous zero-spread runs, monthly rates and UTC-hour bar counts.
- [x] Keep the analysis descriptive and fail closed if archive hashes or source/normalized parity do not verify.
- [ ] Run the spread analysis on the existing local Lirunex M15 archive and review the monthly/run-length output before deciding whether the spread field is usable.
- [ ] Obtain broker evidence for historical bid/ask or spread semantics; do not substitute the point-in-time 20-point live spread for missing historical observations.
- [ ] Do not run strategy performance backtests until the spread and broker-cost assumptions are documented and explicitly stress-tested.
