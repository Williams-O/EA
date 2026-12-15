"""Deterministic backtest run manifests and historical-data fingerprints."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import platform
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from ..market_data.models import Candle, SymbolSpecifications
from ..market_data.validation import validate_candles
from ..strategy.signals import StrategyConfig
from .engine import BacktestCosts
from .splits import DataSplits, SplitConfig


def _utc_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Manifest timestamps must be timezone-aware.")
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def candle_data_sha256(candles: list[Candle] | tuple[Candle, ...]) -> str:
    """Hash normalized candle values using exact float representations."""
    data = validate_candles(candles)
    digest = hashlib.sha256()
    for candle in data:
        row = {
            "timestamp": _utc_iso(candle.timestamp),
            "open": float(candle.open).hex(),
            "high": float(candle.high).hex(),
            "low": float(candle.low).hex(),
            "close": float(candle.close).hex(),
            "tick_volume": candle.tick_volume,
            "spread_points": candle.spread_points,
            "real_volume": candle.real_volume,
        }
        digest.update(_canonical_json(row).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class DataQualityReport:
    candle_count: int
    first_timestamp: str
    last_timestamp: str
    duplicate_or_out_of_order_bars: int
    missing_tick_volume_bars: int
    zero_spread_bars: int
    negative_or_invalid_spread_bars: int
    gap_count: int
    estimated_missing_bars: int
    off_interval_gaps: int
    calendar_weekend_overlap_gaps: int
    calendar_weekend_overlap_estimated_bars: int
    weekday_only_gaps: int
    weekday_only_estimated_bars: int
    expected_bar_seconds: int | None


def assess_data_quality(
    candles: list[Candle] | tuple[Candle, ...],
    *,
    expected_bar_seconds: int | None = None,
) -> DataQualityReport:
    """Report chronology, volume, spread and interval gaps without repairing data.

    Duplicate/out-of-order timestamps and invalid OHLC values are rejected by
    validate_candles. The corresponding count is therefore zero for accepted
    inputs; malformed inputs raise instead of being silently normalized.
    """
    if expected_bar_seconds is not None and (
        isinstance(expected_bar_seconds, bool)
        or not isinstance(expected_bar_seconds, int)
        or expected_bar_seconds <= 0
    ):
        raise ValueError("expected_bar_seconds must be a positive integer.")
    data = validate_candles(candles)
    gaps = missing = off_interval = 0
    weekend_gaps = weekend_missing = weekday_gaps = weekday_missing = 0
    if expected_bar_seconds is not None:
        for previous, current in itertools.pairwise(data):
            delta = int((current.timestamp - previous.timestamp).total_seconds())
            if delta > expected_bar_seconds:
                gaps += 1
                intervals, remainder = divmod(delta, expected_bar_seconds)
                missing_in_gap = max(0, intervals - 1)
                missing += missing_in_gap
                if remainder:
                    off_interval += 1

                # This is a calendar classification only. It does not assert
                # that the broker market was closed for the entire interval.
                day_count = (current.timestamp.date() - previous.timestamp.date()).days
                overlaps_weekend = any(
                    (previous.timestamp.date() + timedelta(days=offset)).weekday() >= 5
                    for offset in range(day_count + 1)
                )
                if overlaps_weekend:
                    weekend_gaps += 1
                    weekend_missing += missing_in_gap
                else:
                    weekday_gaps += 1
                    weekday_missing += missing_in_gap
    return DataQualityReport(
        candle_count=len(data),
        first_timestamp=_utc_iso(data[0].timestamp) or "",
        last_timestamp=_utc_iso(data[-1].timestamp) or "",
        duplicate_or_out_of_order_bars=0,
        missing_tick_volume_bars=sum(c.tick_volume == 0 for c in data),
        zero_spread_bars=sum(c.spread_points == 0 for c in data),
        negative_or_invalid_spread_bars=0,
        gap_count=gaps,
        estimated_missing_bars=missing,
        off_interval_gaps=off_interval,
        calendar_weekend_overlap_gaps=weekend_gaps,
        calendar_weekend_overlap_estimated_bars=weekend_missing,
        weekday_only_gaps=weekday_gaps,
        weekday_only_estimated_bars=weekday_missing,
        expected_bar_seconds=expected_bar_seconds,
    )


@dataclass(frozen=True, slots=True)
class BacktestRunManifest:
    """Immutable run metadata plus a stable SHA-256 identity."""

    manifest_version: int
    manifest_sha256: str
    broker: str
    server: str
    symbol: str
    account_currency: str
    timeframe: str
    data_sha256: str
    source_snapshot_file: str | None
    source_snapshot_sha256: str | None
    normalized_candles_file: str | None
    normalized_candles_sha256: str | None
    data_quality: dict[str, Any]
    data_candle_count: int
    data_start_utc: str
    data_end_utc: str
    symbol_specifications: dict[str, Any]
    strategy: dict[str, Any]
    costs: dict[str, Any]
    split_config: dict[str, Any] | None
    split_boundaries: dict[str, Any] | None
    evaluation_start_utc: str | None
    starting_balance: float
    code_revision: str
    software: dict[str, str]


def build_run_manifest(
    candles: list[Candle] | tuple[Candle, ...],
    specs: SymbolSpecifications,
    *,
    broker: str,
    server: str,
    account_currency: str,
    timeframe: str,
    strategy: StrategyConfig | None = None,
    costs: BacktestCosts | None = None,
    split_config: SplitConfig | None = None,
    splits: DataSplits | None = None,
    evaluation_start_time: datetime | None = None,
    starting_balance: float = 10_000.0,
    code_revision: str = "unknown",
    software_versions: dict[str, str] | None = None,
    expected_bar_seconds: int | None = None,
    source_snapshot_file: str | None = None,
    source_snapshot_sha256: str | None = None,
    normalized_candles_file: str | None = None,
    normalized_candles_sha256: str | None = None,
) -> BacktestRunManifest:
    """Build a stable manifest; caller supplies broker facts and code revision."""
    data = validate_candles(candles)
    specs.validate()
    strategy = strategy or StrategyConfig()
    costs = costs or BacktestCosts()
    strategy.validate()
    costs.validate()
    if not broker.strip() or not server.strip() or not account_currency.strip():
        raise ValueError("Broker, server and account_currency must be explicitly supplied.")
    if not timeframe.strip():
        raise ValueError("timeframe must be explicitly supplied.")
    if not code_revision.strip():
        raise ValueError("code_revision must be non-empty.")
    if not math.isfinite(starting_balance) or starting_balance <= 0:
        raise ValueError("starting_balance must be finite and positive.")
    if splits is not None and split_config is None:
        raise ValueError("split_config is required when split results are supplied.")
    artifact_pairs = (
        (source_snapshot_file, source_snapshot_sha256, "source snapshot"),
        (normalized_candles_file, normalized_candles_sha256, "normalized candle file"),
    )
    for filename, digest, label in artifact_pairs:
        if (filename is None) != (digest is None):
            raise ValueError(f"{label} filename and SHA-256 must be supplied together.")
        if filename is not None and (not filename.strip() or not digest or len(digest) != 64
                                     or any(ch not in "0123456789abcdef" for ch in digest.lower())):
            raise ValueError(f"{label} metadata must include a filename and valid SHA-256.")

    split_boundaries = None
    if splits is not None:
        split_boundaries = {
            name: {
                "start_index": segment.start_index,
                "end_index_exclusive": segment.end_index,
                "start_utc": _utc_iso(segment.start_time),
                "end_utc": _utc_iso(segment.end_time),
                "warmup_start_index": segment.warmup_start_index,
                "warmup_bar_count": len(segment.warmup_candles),
            }
            for name, segment in (
                ("development", splits.development),
                ("validation", splits.validation),
                ("out_of_sample", splits.out_of_sample),
            )
        }

    quality = asdict(assess_data_quality(
        data, expected_bar_seconds=expected_bar_seconds,
    ))
    software = {
        "python": platform.python_version(),
        **(software_versions or {}),
    }
    payload = {
        "manifest_version": 1,
        "broker": broker.strip(),
        "server": server.strip(),
        "symbol": specs.symbol,
        "account_currency": account_currency.strip(),
        "timeframe": timeframe.strip(),
        "data_sha256": candle_data_sha256(data),
        "source_snapshot_file": source_snapshot_file,
        "source_snapshot_sha256": source_snapshot_sha256.lower() if source_snapshot_sha256 else None,
        "normalized_candles_file": normalized_candles_file,
        "normalized_candles_sha256": normalized_candles_sha256.lower() if normalized_candles_sha256 else None,
        "data_quality": quality,
        "data_candle_count": len(data),
        "data_start_utc": _utc_iso(data[0].timestamp),
        "data_end_utc": _utc_iso(data[-1].timestamp),
        "symbol_specifications": asdict(specs),
        "strategy": asdict(strategy),
        "costs": asdict(costs),
        "split_config": asdict(split_config) if split_config else None,
        "split_boundaries": split_boundaries,
        "evaluation_start_utc": _utc_iso(evaluation_start_time),
        "starting_balance": float(starting_balance),
        "code_revision": code_revision.strip(),
        "software": software,
    }
    manifest_hash = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
    return BacktestRunManifest(
        manifest_version=1,
        manifest_sha256=manifest_hash,
        **{key: value for key, value in payload.items() if key != "manifest_version"},
    )


def manifest_to_json(manifest: BacktestRunManifest) -> str:
    """Serialize a manifest as stable, human-readable JSON."""
    return json.dumps(asdict(manifest), sort_keys=True, indent=2, ensure_ascii=True)
