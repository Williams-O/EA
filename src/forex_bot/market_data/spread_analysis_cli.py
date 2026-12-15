"""Command-line report for historical MT5 spread-field diagnostics."""

import argparse
import json
import logging

from .spread_analysis import analyze_archive_spreads

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Verify an MT5 archive and report historical spread distribution, "
            "monthly zero-spread rates and contiguous zero-spread runs."
        ),
    )
    parser.add_argument("manifest", help="Path to the *_manifest.json archive file.")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the complete machine-readable JSON report.",
    )
    args = parser.parse_args()
    report = analyze_archive_spreads(args.manifest)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return

    print(
        f"ARCHIVE: {report['symbol']} {report['timeframe']} | "
        f"{report['broker']} / {report['server']}"
    )
    print(
        f"BARS: {report['candle_count']} | zero spread: "
        f"{report['zero_spread_bars']} ({report['zero_spread_percent']:.2f}%) | "
        f"positive spread: {report['positive_spread_bars']}"
    )
    print(
        "POSITIVE SPREAD (points): "
        f"min={report['positive_spread_min_points']} "
        f"median={report['positive_spread_median_points']} "
        f"p90={report['positive_spread_p90_points']} "
        f"p95={report['positive_spread_p95_points']} "
        f"max={report['positive_spread_max_points']}"
    )
    print(
        f"ZERO-SPREAD RUNS: {report['zero_spread_run_count']} | "
        f"longest={report['longest_zero_spread_run_bars']} bars | "
        f"median={report['median_zero_spread_run_bars']} bars"
    )
    print("MONTHLY ZERO-SPREAD RATES:")
    for month, values in report["monthly"].items():
        print(
            f"  {month}: {values['zero_spread_bars']}/{values['bars']} "
            f"({values['zero_spread_percent']:.2f}%)"
        )
    print(report["interpretation"])


if __name__ == "__main__":
    main()
