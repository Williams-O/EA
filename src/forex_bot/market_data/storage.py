"""Simple deterministic CSV persistence for validated candle history."""
import csv
from pathlib import Path

from .models import Candle
from .validation import validate_candles

_FIELDS = ["timestamp", "open", "high", "low", "close", "tick_volume", "spread_points", "real_volume"]


def save_candles_csv(path: str | Path, candles: list[Candle]) -> Path:
    validated = validate_candles(candles)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=_FIELDS)
        writer.writeheader()
        for candle in validated:
            writer.writerow({
                "timestamp": candle.timestamp.isoformat(), "open": candle.open,
                "high": candle.high, "low": candle.low, "close": candle.close,
                "tick_volume": candle.tick_volume, "spread_points": candle.spread_points,
                "real_volume": candle.real_volume,
            })
    return destination
