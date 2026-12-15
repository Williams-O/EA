# XAUUSD Historical Backtesting Protocol — v1.0

## Purpose and safety

This protocol governs research testing of the approved XAUUSD EMA Trend-Momentum strategy. It is not evidence of profitability and does not authorize live trading. Historical tests must be reproducible, conservative about execution assumptions, and kept separate from demo forward testing.

The current native MQL5 EA remains read-only. Python is used for historical data collection, research, validation and reporting.

## Instrument and data source

- Broker: Lirunex MT5 demo terminal.
- Exact symbol to verify at collection time: `XAUUSD.std`.
- Timeframes: M5, M15, H1 and H4, each tested independently.
- Timestamps: normalize and store in UTC; retain the broker/server and exact symbol in the run metadata.
- Use one common start/end interval across all four timeframes, limited to the period for which all four datasets pass validation.
- Prefer the longest reliable common history available. Do not silently fill missing bars or interpolate prices.
- Exclude the currently forming candle. Preserve source order and reject duplicate/out-of-order timestamps.
- Record data gaps and market-session closures; do not treat expected weekend closures as missing intraday bars.

MT5 bar history is OHLC data, not tick-by-tick execution data. The per-bar spread field is useful but does not reconstruct every spread change within a candle. If reliable tick history is available, it should be used for a later higher-fidelity execution study.

## Strategy rules (fixed baseline)

Use the approved `docs/STRATEGY_SPECIFICATION.md` v1.0 without adding filters:

- EMA 20 / EMA 50 fresh crossover.
- EMA 200 close-price trend filter.
- RSI 14 Wilder confirmation above/below 50.
- ATR 14 Wilder for stop distance.
- At least 300 completed candles for warm-up.
- Initial stop distance = 1.5 × signal-candle ATR; target distance = 2 × initial risk.
- Signal is confirmed at the close of a completed candle; earliest simulated entry is the next candle's open.
- No trailing stop, break-even, reverse-on-opposite-signal, martingale or grid.

## Chronological data splits

Use chronological, non-overlapping splits. The initial research default is:

- First 60%: development / in-sample.
- Next 20%: validation.
- Final 20%: untouched out-of-sample.

The split boundaries must be based on timestamps and shared across timeframes. Indicator warm-up may use preceding candles from the earlier segment, but trades and performance scoring must begin only inside the segment being evaluated. Never shuffle time-series observations.

After the first baseline, use walk-forward evaluation and parameter sensitivity as diagnostics. Do not select a timeframe or parameters solely because they produce the highest in-sample return.

## Execution and cost assumptions

A backtest run is invalid unless every assumption below is recorded:

- Historical spread: use the MT5 bar spread field where available, converted with the broker-reported point size. Document that bar spread is an approximation, not tick-level spread.
- Commission: use the actual Lirunex account commission schedule for the account type. If it cannot be confirmed, report commission-excluded results separately and do not call them net results.
- Swap: use broker-reported long/short swap rules and triple-rollover day if positions can cross rollover. The current backtester only has a simplified calendar-day swap approximation; it is not suitable for final net-performance claims. If actual rules cannot be modelled, explicitly label results as swap-excluded.
- Slippage: run at least a zero-slippage baseline and adverse-slippage stress scenarios. Do not present the zero-slippage run alone as realistic execution.
- Cost sensitivity: use the explicit scenario runner with caller-supplied baseline and stress cases. The spread multiplier scales recorded bar spread; commission, swap and slippage remain explicit per-scenario inputs. Never infer missing broker costs or call a scenario realistic without broker evidence.
- Price value: convert price movement using broker-reported tick size and tick value, and record account currency and contract size.
- Price-side convention: treat MT5 chart OHLC as bid-side prices; derive ask as bid + that bar's recorded spread_points × broker point size. Verify this convention against the selected broker/data feed before interpreting results.
- Entry: BUY at next-bar ask open; SELL at next-bar bid open. Apply configured adverse slippage to the fill.
- Exits: BUY positions are liquidated against bid OHLC; SELL positions are liquidated against ask OHLC (bid OHLC plus that bar's spread). Apply adverse slippage to exit fills.
- Spread and slippage are embedded in executable fills and must be reported separately without deducting them twice. Commission and swap are additional deductions.
- For an open position at the end of the supplied history, mark to the final executable side (BUY at bid; SELL at ask), with adverse exit slippage. The mark-to-market gross P&L already reflects entry/exit spread and slippage through the executable prices; unrealized net P&L deducts commission and accrued swap only. The separately reported spread/slippage estimates are diagnostics, not extra deductions.
- The backtester records a chronological bar-close mark-to-market equity curve from the evaluation window. Each mark uses BUY-at-bid or SELL-at-ask (bid close plus that bar's spread), with adverse exit slippage; round-trip commission and elapsed calendar-day swap are included in floating net P&L. Spread and slippage remain embedded in executable prices and are not deducted again. The curve reports peak equity and peak-to-trough drawdown in cash and percent. This is a bar-close OHLC approximation: it does not capture intrabar equity extremes, tick-level spread changes, margin, or liquidation effects. The legacy closed-trade statistic is explicitly reported as realized drawdown and must not be confused with mark-to-market drawdown.
- Gap through stop: assume the worse available next-bar open rather than the requested stop price.
- If stop and target are both touched within the same OHLC bar and tick ordering is unavailable, assume the stop was hit first (conservative rule).
- Do not open and close a position on the signal candle itself.

If a required broker cost or contract input is unknown, keep the affected result clearly marked as incomplete; do not invent a value.

## Required reports

For each timeframe and each data split, report:

- data start/end, bar count, missing-bar diagnostics and data-source metadata;
- exact strategy parameters and indicator seed conventions;
- gross profit/loss, commission, swap, slippage and net profit separately;
- trade count, win rate, average win/loss, average R and expectancy in R;
- profit factor, maximum peak-to-trough drawdown (cash and percent), Sharpe ratio with stated return frequency, and maximum consecutive wins/losses;
- exposure/time-in-market and trade frequency;
- sensitivity to spread, commission and slippage assumptions;
- comparison with a no-trade baseline and a simple buy-and-hold/context benchmark where meaningful.

A metric must be omitted or explicitly marked unavailable if its calculation is not statistically meaningful for the sample.

## Validation gates

Do not proceed to demo execution unless:

1. All four datasets pass schema, chronology, OHLC, timestamp and gap checks.
2. The backtest is event-driven and has automated tests for signal timing, bid/ask spread treatment, commission, swap, slippage, gap fills and same-bar stop/target ambiguity. The current OHLC model remains approximate and requires comparison with tick data where available.
3. No look-ahead bias or future-candle leakage is found.
4. Out-of-sample results are reported separately from development results.
5. Results remain interpretable under adverse cost assumptions and are not dependent on one isolated parameter choice or market regime.
6. Risk sizing and daily loss controls are implemented and tested separately before any demo order execution.

Passing these gates does not guarantee future performance. Demo forward testing is a separate required stage and must begin with execution controls disabled until its own review is complete.

## Run manifest

Every run must preserve a machine-readable manifest containing at least: run ID, code revision, broker, server, symbol, account currency, symbol specifications, timeframe, UTC date range, data file hash, strategy version, split boundaries, spread source, commission, swap, slippage, execution assumptions, and software versions.


## Reproducible run identity and data-quality diagnostics

The backtesting package provides `build_run_manifest`, `candle_data_sha256`,
`assess_data_quality`, and `manifest_to_json`. The manifest fingerprints the
normalized candle sequence using UTC timestamps and exact floating-point
representations, then hashes a canonical serialization of the complete run
configuration. It records broker/server/account currency, broker symbol
specifications, timeframe, strategy, cost assumptions (including spread
multiplier), starting balance, evaluation start, code revision, software
versions, and optional split configuration plus exact segment boundaries and
warm-up context.

The caller must supply broker identity, server, account currency, timeframe,
and code revision. These values are not inferred. Set `expected_bar_seconds`
to the timeframe interval to obtain gap diagnostics. Data-quality reporting
counts zero tick-volume and zero-spread bars and estimates raw missing
intervals. It now separately reports gaps and estimated bars whose calendar
date span overlaps Saturday/Sunday versus gaps confined to weekdays. This is
a calendar classification only, not a claim that the broker market was closed
for the entire interval: gold trading sessions, holidays, daylight-saving
changes and broker server schedules must still be checked before declaring
data missing. The original aggregate gap count remains available for audit.
It does not repair, interpolate, or silently remove bars. Duplicate or
out-of-order timestamps and invalid OHLC are rejected by the existing
fail-closed candle validator. A zero spread or zero volume is flagged as an
observation for review, not automatically declared invalid: feed semantics
must be confirmed with the broker. A high zero-spread frequency means the
historical spread field cannot be assumed to represent executable spread for
every bar. Do not silently replace zero values with the current live spread.
Use separately labelled, explicitly configured spread scenarios and obtain
historical tick/bid-ask data or a broker-confirmed spread schedule before
making realistic net-performance claims.

A manifest hash proves identity of the supplied data/configuration, not that
the source data is authentic or economically complete. Preserve the original
broker export alongside the manifest. Session closures and holidays can
produce legitimate gaps; diagnostics require human classification before
excluding or imputing anything.


## MT5 historical export archive workflow

Run `fetch-xauusd` with the MT5 terminal open and logged in. Before running,
set `BOT_CODE_REVISION` to the checked-out Git commit. The command fails closed
if the revision or broker account metadata is unavailable. It does not log or
store the MT5 login/account number.

Each export writes three sibling artifacts under `data/raw/`:

- `*_mt5-source.csv`: deterministic, epoch-timestamped serialization of
  the OHLC, tick-volume, spread and real-volume fields returned by the MT5
  Python API. Its SHA-256 is computed from the exact saved bytes.
- `*_candles.csv`: normalized UTC ISO-8601 candle data used by research.
  Its SHA-256 is computed from the exact saved bytes.
- `*_manifest.json`: broker company, server, account currency, exact symbol
  specifications, timeframe, UTC request range, code revision, normalized
  candle hash, quality diagnostics, and both artifact filenames and hashes.

The source snapshot is not the native MT5 terminal's original export file;
it is a reproducible serialization of the rates returned by the API. If a
native terminal export is also created, retain it separately and calculate
its file hash independently. The archive command does not infer Lirunex
commission, swap, slippage or other execution costs. The default cost fields
in a data-acquisition manifest are placeholders for a later research run,
not verified broker charges.

After export, independently verify the manifest hashes against the files
before using the dataset. Back up all three artifacts together. Do not edit
the archived CSVs in place; create a new export bundle if data or metadata
changes.


### Independent archive verification

Run `verify-xauusd-archive <path-to-manifest.json>` before using a saved
dataset. The verifier recomputes the manifest's canonical hash, checks the
exact saved-byte SHA-256 of both CSV artifacts, parses and validates both
candle files, confirms source/normalized candle parity, recomputes the
normalized candle-history fingerprint, and checks candle count, date bounds,
broker context and symbol specifications. It fails closed on missing files,
unexpected CSV schemas, modified content or inconsistent metadata. This
integrity check does not establish that the broker's market history is
economically complete or that the broker metadata was correct at a later date;
retain the original account/server context and review data-quality warnings.



## Interpretation of the first Lirunex M15 archive

The user's verified M15 archive contains 70,227 candles from 2022-01-03
through 2024-12-31 UTC. Its manifest reports 46,494 zero-spread bars and
34,793 estimated missing M15 intervals across 767 raw gaps. The raw missing
interval estimate must not be described as confirmed data loss: it includes
calendar intervals spanning weekends and potentially broker session closures.
The revised diagnostics split weekend-overlapping calendar gaps from
weekday-only gaps, while retaining the aggregate count. Neither category is
automatically classified as a market closure or a defect.

The observed live spread of 20 points is a point-in-time MT5 reading only. It
does not establish historical spread for the three-year dataset. The current
archive's zero commission, swap and slippage fields are acquisition-manifest
defaults/placeholders, not verified Lirunex trading costs. No performance
result may be labelled net or realistic using those defaults.


## Historical spread-field diagnostic

Run `analyze-xauusd-spreads <path-to-manifest.json>` after archive
verification. The command verifies the archive again and reports the
zero-spread percentage, positive-spread distribution (minimum, median, p90,
p95 and maximum), contiguous zero-spread run lengths, monthly zero-spread
rates and UTC-hour bar counts. Use `--json` for machine-readable output.

This diagnostic is deliberately descriptive. A zero spread value is not
assumed to be executable, and positive spread observations do not prove that
the history contains complete intrabar bid/ask data. Long contiguous zero
runs or persistent monthly zero rates require source/feed clarification from
Lirunex before the archive can be used for realistic execution modelling.
The report does not replace zero values, delete bars, infer missing spreads,
or turn the current live spread into a historical estimate.
