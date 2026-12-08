# EA — XAUUSD (Gold) Trading Bot

Python project for developing a modular, testable Expert Advisor (EA) targeting **XAUUSD (gold)**. Development is staged and demo-only by default. This is experimental software; it does not promise profitability or constitute financial advice.

## Current status

The repository includes an initial, read-only Phase 1 market-data foundation: normalized candle and symbol-specification models, fail-closed OHLCV validation, CSV persistence, and an optional MetaTrader 5 data adapter. It does **not** place orders. Broker/platform details and the exact broker symbol still need to be confirmed and tested against your own MT5 demo terminal.

See [ROADMAP.md](ROADMAP.md) for project phases, XAUUSD-specific requirements, and exit criteria.

## Phase 1 — MT5 data setup (Windows)

1. Install MetaTrader 5 from the broker you intend to use and log in to a **demo account**.
2. In MT5 Market Watch, find the broker's exact gold symbol. It may be `XAUUSD`, or a broker-specific variant such as `XAUUSDm` or `GOLD`. Do not guess: use the exact displayed symbol.
3. Create and activate a Python virtual environment, then install the project:

```powershell
py -3.13 -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,mt5]"
Copy-Item .env.example .env
```

4. Edit `.env` and set `MT5_SYMBOL` to the exact Market Watch symbol. Keep trading and live trading disabled.
5. Ensure the MT5 terminal is open and logged in, then run:

```powershell
fetch-xauusd
pytest
```

The fetch command requests closed M15 candles by default, validates them, reads broker-reported symbol specifications, and writes the data to `data/raw/`. It does not submit, modify, or close orders.

If MT5 is installed in a non-standard location, set `MT5_TERMINAL_PATH` to the full path of `terminal64.exe` in your local `.env` file.

## Important data limitations

- MT5 history is limited by the history available to the terminal and its chart-history settings.
- Candle timestamps are normalized to UTC; MT5 documents its bar timestamps as UTC.
- MT5 bar `spread` is retained as broker-reported points, not converted into a price amount.
- Tick volume is not centralized exchange volume for spot gold.
- Broker symbol specifications vary. Never assume a universal gold contract size, tick value, point size, lot step, or stop distance.
- The current adapter is read-only and excludes the currently forming candle by default.

## Safety

- Trading is disabled by default.
- Live trading is unsupported and explicitly rejected by the current scaffold.
- Never put broker credentials, account identifiers, or secrets in source control.
- Use broker-specific XAUUSD symbol and contract specifications; do not assume pip, point, tick, or lot conventions.
- Research/demo only until all roadmap gates and a separate human review are complete.

## Structure

- `src/forex_bot/`: application package
- `src/forex_bot/market_data/`: normalized models, validation, provider adapters, and CSV persistence
- `tests/`: automated tests
- `ROADMAP.md`: phases, milestones, XAUUSD requirements, and exit criteria
