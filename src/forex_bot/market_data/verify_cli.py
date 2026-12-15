"""Command-line entry point for independent MT5 archive verification."""

import argparse
import logging

from .verify import verify_archive_bundle

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify an archived MT5 historical-data manifest and its CSV artifacts.",
    )
    parser.add_argument("manifest", help="Path to the *_manifest.json archive file.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    result = verify_archive_bundle(args.manifest)
    logger.info(
        "Archive verified: %s candles | %s %s | %s | broker=%s | server=%s",
        result["candle_count"], result["symbol"], result["timeframe"],
        result["data_sha256"], result["broker"], result["server"],
    )
    logger.info(
        "Source SHA-256: %s | Normalized SHA-256: %s | Manifest SHA-256: %s",
        result["source_snapshot_sha256"], result["normalized_candles_sha256"],
        result["manifest_sha256"],
    )
    quality = result["data_quality"]
    zero_spread_pct = 100.0 * quality["zero_spread_bars"] / quality["candle_count"]
    logger.info(
        "DATA QUALITY: zero-spread=%s (%.2f%%) | raw gaps=%s | raw estimated "
        "missing bars=%s | weekday-only gaps=%s (estimated bars=%s) | "
        "weekend-overlap gaps=%s (estimated bars=%s) | off-interval gaps=%s",
        quality["zero_spread_bars"], zero_spread_pct,
        quality["gap_count"], quality["estimated_missing_bars"],
        quality["weekday_only_gaps"], quality["weekday_only_estimated_bars"],
        quality["calendar_weekend_overlap_gaps"],
        quality["calendar_weekend_overlap_estimated_bars"],
        quality["off_interval_gaps"],
    )


if __name__ == "__main__":
    main()
