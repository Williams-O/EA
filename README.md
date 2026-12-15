# EA — XAUUSD (Gold) Trading Bot

A native, chart-attached MetaTrader 5 Expert Advisor (MQL5) targeting XAUUSD (gold), with Python retained for research, data validation, storage and future backtesting. Development is staged and demo-only by default.

## Intended deployment

1. Open MT5 and log in to the broker's demo account.
2. Open the broker's gold chart (for example XAUUSD, XAUUSDm or GOLD).
3. Select the timeframe you want (M5, M15, H1, H4, etc.).
4. Compile MQL5/Experts/XAUUSD_ChartEA.mq5 in MetaEditor and attach it to that chart.
5. Check the Experts/Journal logs for broker, symbol, timeframe and specification details.

The EA reads the attached chart's symbol and timeframe automatically. Attach a separate instance to each chart/timeframe you want to run. It reads the connected broker/server and broker-reported gold specifications; it does not hardcode Lirunex or a universal gold symbol.

## Current implementation status

The initial native MQL5 chart-attached foundation is in MQL5/Experts/XAUUSD_ChartEA.mq5. It identifies broker/account server and chart context, checks that the chart instrument appears to be gold, reads symbol specifications, retrieves closed candles (excluding the forming candle), and validates basic OHLC integrity.

**The native MQL5 EA remains read-only and does not submit, modify, or close orders.** The Python research layer now contains the first EMA/RSI/ATR signal engine; it is separate from the chart-attached EA and does not execute trades. The user has reported successful MetaEditor compilation (0 errors, 0 warnings) and Lirunex demo chart checks on M15 and M5, including 100 closed bars. These terminal results are user-reported and have not been independently inspected. The latest GitHub Actions run is the source of truth for the current Python test and Ruff status. Backtesting spread/execution corrections are being validated in a follow-up branch; do not treat historical performance as validated until the new tests and data-quality gates pass. The EA remains read-only.

See docs/MT5_DEPLOYMENT.md, docs/STRATEGY_SPECIFICATION.md, docs/BACKTESTING_PROTOCOL.md and ROADMAP.md.

## Broker and symbol detection

- Broker company/server details are read from the connected MT5 account.
- The EA uses the chart's current symbol and timeframe; no manual timeframe input is required.
- Gold detection uses symbol currency metadata first (XAU/USD), with common symbol-name patterns (XAUUSD/GOLD) as a fallback.
- A deliberate manual override exists for unusual broker symbols, but only use it after verifying the instrument in Market Watch and the broker's contract specification.
- Critical missing or invalid specifications cause initialization to fail rather than allowing the EA to guess.
- Automatic detection is not a guarantee of compatibility with every MT5 broker. Each broker's symbol, account mode, sessions and execution rules still require testing.

## Python research/data setup (Windows)

Python is the supporting research/data environment, not the chart-attached live EA.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,mt5]"
Copy-Item .env.example .env
```

With the broker's MT5 terminal open and logged in, set MT5_SYMBOL in `.env` to the exact Market Watch symbol (for your Lirunex terminal, `XAUUSD.std`). Set `MT5_START_UTC` and `MT5_END_UTC` to timezone-aware ISO-8601 UTC timestamps, choose `MT5_TIMEFRAME`, and set `BOT_CODE_REVISION` to the exact checked-out commit before running `fetch-xauusd`:

```powershell
$env:BOT_CODE_REVISION = (git rev-parse HEAD)
fetch-xauusd
```

The read-only command captures broker company, server, account currency and symbol specifications directly from MT5. It writes three files per export under `data/raw/`: an epoch-based MT5 rates-field snapshot, a normalized UTC candle CSV, and a JSON run manifest. The manifest records SHA-256 hashes of both CSV artifacts and the normalized candle-history fingerprint. The source snapshot is a deterministic field-level serialization of the MT5 Python API response, not a byte-for-byte copy of an MT5 terminal-native export file. Repeat for M5, M15, H1 and H4 using the same UTC date boundaries. The command does not infer commission, swap or slippage from the broker. Verify each bundle before using it: `verify-xauusd-archive data\\raw\\<manifest-file>.json`. The verifier checks manifest identity, both CSV file hashes, source/normalized candle parity, candle-history hash, count, timestamps and broker metadata. Run `pytest -v` and `ruff check .` before treating the research implementation as verified.

## Safety

- Trading/live trading remain disabled in the current scaffold.
- The native MQL5 foundation contains no order execution code.
- Never commit broker credentials, account identifiers or secrets.
- Use broker-specific XAUUSD symbol and contract specifications.
- Demo/research only until data, strategy, risk, execution and operational gates have passed separate reviews.

## Structure

- MQL5/Experts/: native chart-attached MT5 Expert Advisor
- src/forex_bot/: Python research and data tooling
- src/forex_bot/market_data/: normalized models, validation, MT5 provider and CSV persistence
- tests/: Python automated tests
- docs/MT5_DEPLOYMENT.md: chart attachment, broker detection and verification guide
- docs/STRATEGY_SPECIFICATION.md: approved EMA trend-momentum strategy v1.0
- src/forex_bot/strategy/: research-only indicators and signal evaluation
- docs/BACKTESTING_PROTOCOL.md: historical-data, execution-cost, validation and reporting rules
- ROADMAP.md: phases, milestones and exit criteria