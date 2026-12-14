# Single-run Lirunex XAUUSD data collection

## Purpose and safety

This package performs one read-only collection session from an already installed and logged-in MetaTrader 5 terminal. It retrieves broker context, symbol specifications and closed M5, M15, H1 and H4 candles over one shared UTC date range. It never sends, modifies or closes orders.

The output is a ZIP containing four CSV files and a JSON collection manifest with hashes. It intentionally excludes account login, account name and credentials.

## One-time preparation

1. Open the Lirunex MT5 terminal and log in to the intended demo account.
2. Confirm the exact gold instrument in Market Watch. The provisional value is `XAUUSD.std`; do not assume this suffix if your terminal shows another exact name.
3. In the repository root, copy `.env.example` to `.env` if it does not exist.
4. Set `MT5_SYMBOL` to that exact Market Watch symbol.
5. Set `MT5_START_UTC` and `MT5_END_UTC` to the desired shared UTC collection window. The example range is only a starting default and may exceed the history retained by the terminal.
6. Save `.env`.

## Single run on Windows PowerShell

From the repository root:

```powershell
.\scripts\collect_lirunex.ps1
```

The script installs the optional MT5 Python dependency and runs the collector once. Alternatively, after installing the project with `py -3.13 -m pip install -e ".[mt5]"`, run `py -3.13 -m collect_lirunex`.

## Output

`data/lirunex_collection/Lirunex_XAUUSD_Collection.zip` contains:
- one CSV each for M5, M15, H1 and H4;
- `collection_manifest.json`, including broker/server, account currency, terminal build, symbol contract fields, current bid/ask snapshot, swap metadata, requested and common observed UTC ranges, bar counts, SHA-256 hashes, Python/platform versions and limitations.

The collector refuses to continue if the exact symbol cannot be selected, required symbol metadata is invalid, currency metadata contradicts XAU/USD, any timeframe returns fewer than two bars, or there is no common observed interval. It does not interpolate or fabricate missing candles.

## Important interpretation limits

- MT5 historical bars are OHLC, not tick-level data.
- Bar spread is a per-bar approximation and does not reconstruct intrabar spread changes.
- Static symbol metadata does not establish the account's full commission schedule. Confirm commission using Lirunex account documentation or statements.
- Captured swap mode/rates/triple-rollover day require confirmation against the broker's contract terms before net backtest claims.
- A common observed interval is reported in the manifest; raw timeframe files are preserved without silently trimming them.
- Do not share passwords, account numbers, investor credentials or screenshots exposing them.

This is a data collection step only. It does not prove strategy profitability, authorize demo execution, or enable live trading.
