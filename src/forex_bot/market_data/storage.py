"""Deterministic persistence for broker-source snapshots and normalized candles."""
import csv
import hashlib
from pathlib import Path

from .models import Candle
from .validation import validate_candles

_FIELDS = ["timestamp", "open", "high", "low", "close", "tick_volume", "spread_points", "real_volume"]
_SOURCE_FIELDS = ["time_epoch", "open", "high", "low", "close", "tick_volume", "spread", "real_volume"]


def save_candles_csv(path: str | Path, candles: list[Candle]) -> Path:
    """Save normalized, UTC ISO-8601 candle data."""
    validated = validate_candles(candles)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=_FIELDS, lineterminator="\\n")
        writer.writeheader()
        for candle in validated:
            writer.writerow({
                "timestamp": candle.timestamp.isoformat(), "open": candle.open,
                "high": candle.high, "low": candle.low, "close": candle.close,
                "tick_volume": candle.tick_volume, "spread_points": candle.spread_points,
                "real_volume": candle.real_volume,
            })
    return destination


def save_mt5_source_snapshot_csv(path: str | Path, candles: list[Candle]) -> Path:
    """Preserve the MT5 rates fields in an epoch-based, deterministic CSV snapshot.

    This is a lossless field-level serialization of the rates returned by the
    MT5 Python API, not a byte-for-byte copy of a native terminal export file.
    """
    validated = validate_candles(candles)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=_SOURCE_FIELDS, lineterminator="\\n")
        writer.writeheader()
        for candle in validated:
            writer.writerow({
                "time_epoch": int(candle.timestamp.timestamp()),
                "open": repr(candle.open), "high": repr(candle.high),
                "low": repr(candle.low), "close": repr(candle.close),
                "tick_volume": candle.tick_volume, "spread": candle.spread_points,
                "real_volume": candle.real_volume,
            })
    return destination


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 digest of the exact bytes stored at path."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
