"""Descriptive diagnostics for MT5 historical candle spread fields."""

from __future__ import annotations
import statistics
from collections import Counter
from datetime import UTC
from pathlib import Path
from typing import Any

from .verify import _bundle_file, _read_normalized_candles, verify_archive_bundle


def _percentile(values: list[int], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def analyze_archive_spreads(manifest_path: str | Path) -> dict[str, Any]:
    """Verify an archive, then describe spread distribution and zero-spread runs.

    This report is descriptive only: it does not infer executable historical
    bid/ask prices or classify zero spread as a broker defect.
    """
    verified = verify_archive_bundle(manifest_path)
    manifest_file = Path(manifest_path)
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    normalized_path = _bundle_file(
        manifest_file.parent, manifest["normalized_candles_file"], "normalized candle file",
    )
    candles = _read_normalized_candles(normalized_path)
    spreads = [candle.spread_points for candle in candles]
    positive = [value for value in spreads if value > 0]
    monthly: dict[str, dict[str, int]] = {}
    hourly: dict[int, dict[str, int]] = {}
    for candle in candles:
        month = candle.timestamp.strftime("%Y-%m")
        bucket = monthly.setdefault(month, {"bars": 0, "zero_spread_bars": 0})
        bucket["bars"] += 1
        bucket["zero_spread_bars"] += int(candle.spread_points == 0)
        hour = candle.timestamp.astimezone(UTC).hour
        hour_bucket = hourly.setdefault(hour, {"bars": 0, "zero_spread_bars": 0})
        hour_bucket["bars"] += 1
        hour_bucket["zero_spread_bars"] += int(candle.spread_points == 0)

    zero_runs: list[int] = []
    current_run = 0
    for value in spreads:
        if value == 0:
            current_run += 1
        elif current_run:
            zero_runs.append(current_run)
            current_run = 0
    if current_run:
        zero_runs.append(current_run)

    for values in (*monthly.values(), *hourly.values()):
        values["zero_spread_percent"] = (
            100.0 * values["zero_spread_bars"] / values["bars"]
        )

    return {
        "valid_archive": verified["valid"],
        "symbol": verified["symbol"],
        "timeframe": verified["timeframe"],
        "broker": verified["broker"],
        "server": verified["server"],
        "candle_count": len(spreads),
        "zero_spread_bars": len(spreads) - len(positive),
        "zero_spread_percent": 100.0 * (len(spreads) - len(positive)) / len(spreads),
        "positive_spread_bars": len(positive),
        "positive_spread_min_points": min(positive) if positive else None,
        "positive_spread_median_points": statistics.median(positive) if positive else None,
        "positive_spread_p90_points": _percentile(positive, 0.90),
        "positive_spread_p95_points": _percentile(positive, 0.95),
        "positive_spread_max_points": max(positive) if positive else None,
        "zero_spread_run_count": len(zero_runs),
        "longest_zero_spread_run_bars": max(zero_runs, default=0),
        "median_zero_spread_run_bars": statistics.median(zero_runs) if zero_runs else 0,
        "monthly": monthly,
        "utc_hourly_spread_rates": {str(hour): hourly[hour] for hour in sorted(hourly)},
        "interpretation": (
            "Descriptive diagnostics only. Zero spread is not assumed executable; "
            "positive spread observations do not prove complete historical bid/ask data."
        ),
    }
