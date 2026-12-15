"""Independent integrity checks for archived MT5 historical-data bundles."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..backtesting.manifest import assess_data_quality, candle_data_sha256
from .models import Candle, SymbolSpecifications
from .storage import sha256_file
from .validation import validate_candles

_SOURCE_FIELDS = [
    "time_epoch", "open", "high", "low", "close",
    "tick_volume", "spread", "real_volume",
]
_CANDLE_FIELDS = [
    "timestamp", "open", "high", "low", "close",
    "tick_volume", "spread_points", "real_volume",
]


def _bundle_file(directory: Path, name: str, label: str) -> Path:
    if not name or Path(name).name != name or "/" in name or "\\" in name:
        raise ValueError(f"Manifest {label} must be a filename within the bundle directory.")
    path = directory / name
    if not path.is_file():
        raise FileNotFoundError(f"Archived {label} is missing: {path}")
    return path


def _read_normalized_candles(path: Path) -> list[Candle]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != _CANDLE_FIELDS:
            raise ValueError("Normalized candle CSV has an unexpected header.")
        candles = [
            Candle(
                timestamp=datetime.fromisoformat(row["timestamp"]),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                tick_volume=int(row["tick_volume"]),
                spread_points=int(row["spread_points"]),
                real_volume=int(row["real_volume"]),
            )
            for row in reader
        ]
    return validate_candles(candles)


def _read_source_snapshot(path: Path) -> list[Candle]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != _SOURCE_FIELDS:
            raise ValueError("MT5 source snapshot CSV has an unexpected header.")
        candles = [
            Candle(
                timestamp=datetime.fromtimestamp(int(row["time_epoch"]), tz=UTC),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                tick_volume=int(row["tick_volume"]),
                spread_points=int(row["spread"]),
                real_volume=int(row["real_volume"]),
            )
            for row in reader
        ]
    return validate_candles(candles)


def verify_archive_bundle(manifest_path: str | Path) -> dict[str, Any]:
    """Verify manifest identity, both file hashes, source parity and candle hash."""
    manifest_file = Path(manifest_path)
    if not manifest_file.is_file():
        raise FileNotFoundError(f"Archive manifest does not exist: {manifest_file}")
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("Archive manifest is not valid UTF-8 JSON.") from exc
    if not isinstance(manifest, dict):
        raise TypeError("Archive manifest root must be a JSON object.")
    if manifest.get("manifest_version") != 1:
        raise ValueError("Unsupported archive manifest version.")

    claimed_manifest_hash = manifest.get("manifest_sha256")
    if not isinstance(claimed_manifest_hash, str) or len(claimed_manifest_hash) != 64:
        raise ValueError("Manifest SHA-256 is missing or malformed.")
    manifest_payload = {key: value for key, value in manifest.items()
                        if key != "manifest_sha256"}
    actual_manifest_hash = hashlib.sha256(json.dumps(
        manifest_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode("utf-8")).hexdigest()
    if actual_manifest_hash != claimed_manifest_hash:
        raise ValueError("Manifest SHA-256 mismatch; manifest content has changed.")

    for field in ("broker", "server", "account_currency", "symbol", "timeframe", "code_revision"):
        if not isinstance(manifest.get(field), str) or not manifest[field].strip():
            raise ValueError(f"Manifest is missing required broker/run metadata: {field}.")
    specs_data = manifest.get("symbol_specifications")
    if not isinstance(specs_data, dict):
        raise TypeError("Manifest symbol specifications must be a JSON object.")
    specs = SymbolSpecifications(**specs_data)
    specs.validate()
    if specs.symbol != manifest["symbol"]:
        raise ValueError("Manifest symbol does not match broker symbol specifications.")

    directory = manifest_file.parent
    source_file = _bundle_file(directory, manifest.get("source_snapshot_file", ""),
                               "source snapshot")
    normalized_file = _bundle_file(directory, manifest.get("normalized_candles_file", ""),
                                   "normalized candle file")
    for path, key in (
        (source_file, "source_snapshot_sha256"),
        (normalized_file, "normalized_candles_sha256"),
    ):
        expected = manifest.get(key)
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError(f"Manifest {key} is missing or malformed.")
        if sha256_file(path) != expected:
            raise ValueError(f"SHA-256 mismatch for archived file: {path.name}")

    source_candles = _read_source_snapshot(source_file)
    normalized_candles = _read_normalized_candles(normalized_file)
    if source_candles != normalized_candles:
        raise ValueError("MT5 source snapshot and normalized candle data do not match.")
    actual_data_hash = candle_data_sha256(normalized_candles)
    if actual_data_hash != manifest.get("data_sha256"):
        raise ValueError("Normalized candle-history SHA-256 does not match the manifest.")
    if len(normalized_candles) != manifest.get("data_candle_count"):
        raise ValueError("Candle count does not match the manifest.")
    quality_metadata = manifest.get("data_quality")
    if not isinstance(quality_metadata, dict):
        raise TypeError("Manifest data-quality metadata must be a JSON object.")
    expected_interval = quality_metadata.get("expected_bar_seconds")
    actual_quality = asdict(assess_data_quality(
        normalized_candles, expected_bar_seconds=expected_interval,
    ))
    # Older version-1 manifests predate the calendar-weekend split fields.
    # Compare every field they recorded, while requiring exact values for all
    # fields present in newer manifests.
    if any(actual_quality.get(key) != value for key, value in quality_metadata.items()):
        raise ValueError("Data-quality diagnostics do not match the archived candle data.")
    if normalized_candles[0].timestamp.isoformat(timespec="microseconds") != manifest.get(
        "data_start_utc"
    ):
        raise ValueError("First candle timestamp does not match the manifest.")
    if normalized_candles[-1].timestamp.isoformat(timespec="microseconds") != manifest.get(
        "data_end_utc"
    ):
        raise ValueError("Last candle timestamp does not match the manifest.")

    return {
        "valid": True,
        "manifest_sha256": actual_manifest_hash,
        "data_sha256": actual_data_hash,
        "source_snapshot_sha256": manifest["source_snapshot_sha256"],
        "normalized_candles_sha256": manifest["normalized_candles_sha256"],
        "candle_count": len(normalized_candles),
        "broker": manifest["broker"],
        "server": manifest["server"],
        "account_currency": manifest["account_currency"],
        "symbol": manifest["symbol"],
        "timeframe": manifest["timeframe"],
        "code_revision": manifest["code_revision"],
        "data_quality": actual_quality,
    }
