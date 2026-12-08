# EA — XAUUSD (Gold) Trading Bot

Python project for developing a modular, testable Expert Advisor (EA) targeting **XAUUSD (gold)**. Development is staged and demo-only by default. This is experimental software; it does not promise profitability or constitute financial advice.

## Current status
Initial scaffold only. The repository does not yet contain the XAUUSD Phase 1 market-data implementation. Broker/platform and data source have not been selected. No strategy engine, backtester, risk engine, broker connection, or order execution is implemented.

See [ROADMAP.md](ROADMAP.md) for the project phases, XAUUSD-specific requirements, and exit criteria.

## Quick start
Python 3.11+ recommended.

```bash
python -m venv .venv
# Windows PowerShell
.venv\\Scripts\\Activate.ps1
# macOS/Linux
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
# Windows
copy .env.example .env
# macOS/Linux
cp .env.example .env
python -m forex_bot
pytest
```

## Safety
- Trading is disabled by default.
- Live trading is unsupported and explicitly rejected by the current scaffold.
- Never put broker credentials, account identifiers, or secrets in source control.
- Use broker-specific XAUUSD symbol and contract specifications; do not assume pip, point, tick, or lot conventions.
- Research/demo only until all roadmap gates and a separate human review are complete.

## Structure
- `src/forex_bot/`: application package
- `tests/`: automated tests
- `ROADMAP.md`: phases, milestones, XAUUSD requirements, and exit criteria
