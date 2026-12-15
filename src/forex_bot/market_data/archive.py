"""Archive one MT5 historical-data export with hashes and a reproducible manifest."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..backtesting.manifest import build_run_manifest, manifest_to_json
from .models import Candle, SymbolSpecifications
from .storage import save_candles_csv, save_mt5_source_snapshot_csv, sha256_file

_TIMEFRAME_SECONDS = {
    "M1": 60, "M5": 300, "M15": 900, "M30": 1800,
    "H1": 3600, "H4": 14400, "D1": 86400,
}


def archive_historical_run(
    output_dir: str | Path,
    *,
    symbol: str,
    timeframe: str,
    start: datetime,
    end: datetime,
    candles: list[Candle],
    specs: SymbolSpecifications,
    account_context: dict[str, str],
    code_revision: str,
) -> dict[str, Any]:
    """Write source snapshot, normalized candles, and manifest as one run bundle.

    The source snapshot preserves the MT5 Python API rate fields in a
    deterministic CSV representation. It is not a byte-for-byte copy of an
    MT5 terminal-native export file.
    """
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be timezone-aware.")
    if end.tzinfo is None or end.utcoffset() is None:
        raise ValueError("end must be timezone-aware.")
    start_utc, end_utc = start.astimezone(UTC), end.astimezone(UTC)
    if start_utc >= end_utc:
        raise ValueError("start must be earlier than end.")
    key = timeframe.strip().upper()
    if key not in _TIMEFRAME_SECONDS:
        raise ValueError(f"Unsupported timeframe for archive: {timeframe!r}.")
    if not symbol.strip():
        raise ValueError("An exact broker symbol is required.")
    safe_symbol = re.sub(r"[^A-Za-z0-9._-]+", "_", symbol.strip()).strip("._-")
    if not safe_symbol:
        raise ValueError("Symbol cannot be converted to a safe archive filename.")
    required_context = ("broker", "server", "account_currency")
    if any(not str(account_context.get(k, "")).strip() for k in required_context):
        raise ValueError("Broker, server and account currency must come from MT5 metadata.")
    if not code_revision.strip() or code_revision.strip() == "unknown":
        raise ValueError("Set BOT_CODE_REVISION to the exact Git commit being used.")

    stem = (
        f"{safe_symbol}_{key}_{start_utc:%Y%m%dT%H%M%SZ}_"
        f"{end_utc:%Y%m%dT%H%M%SZ}"
    )
    directory = Path(output_dir)
    source_path = save_mt5_source_snapshot_csv(
        directory / f"{stem}_mt5-source.csv", candles,
    )
    normalized_path = save_candles_csv(
        directory / f"{stem}_candles.csv", candles,
    )
    source_hash = sha256_file(source_path)
    normalized_hash = sha256_file(normalized_path)
    manifest = build_run_manifest(
        candles,
        specs,
        broker=account_context["broker"],
        server=account_context["server"],
        account_currency=account_context["account_currency"],
        timeframe=key,
        code_revision=code_revision.strip(),
        expected_bar_seconds=_TIMEFRAME_SECONDS[key],
        source_snapshot_file=source_path.name,
        source_snapshot_sha256=source_hash,
        normalized_candles_file=normalized_path.name,
        normalized_candles_sha256=normalized_hash,
    )
    manifest_path = directory / f"{stem}_manifest.json"
    manifest_path.write_text(manifest_to_json(manifest) + "\\n", encoding="utf-8")
    return {
        "source_snapshot": source_path,
        "normalized_candles": normalized_path,
        "manifest": manifest_path,
        "source_snapshot_sha256": source_hash,
        "normalized_candles_sha256": normalized_hash,
        "manifest_sha256": manifest.manifest_sha256,
        "candle_count": len(candles),
    }
