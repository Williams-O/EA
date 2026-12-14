"""Leakage-resistant chronological partitions for time-series research."""

from dataclasses import dataclass
from datetime import datetime

from ..market_data.models import Candle
from ..market_data.validation import validate_candles


@dataclass(frozen=True, slots=True)
class SplitConfig:
    development_fraction: float = 0.60
    validation_fraction: float = 0.20
    out_of_sample_fraction: float = 0.20
    minimum_bars_per_split: int = 1
    warmup_bars: int = 300

    def validate(self) -> None:
        fractions = (
            self.development_fraction,
            self.validation_fraction,
            self.out_of_sample_fraction,
        )
        if any(not 0.0 < value < 1.0 for value in fractions):
            raise ValueError("Every split fraction must be between zero and one.")
        if abs(sum(fractions) - 1.0) > 1e-9:
            raise ValueError("Split fractions must sum to 1.0.")
        if (isinstance(self.warmup_bars, bool) or not isinstance(self.warmup_bars, int)
                or self.warmup_bars < 0):
            raise ValueError("warmup_bars must be a non-negative integer.")
        if (isinstance(self.minimum_bars_per_split, bool)
                or not isinstance(self.minimum_bars_per_split, int)
                or self.minimum_bars_per_split < 1):
            raise ValueError("minimum_bars_per_split must be a positive integer.")


@dataclass(frozen=True, slots=True)
class TimeSeriesSegment:
    name: str
    start_index: int
    end_index: int  # exclusive
    start_time: datetime
    end_time: datetime
    candles: tuple[Candle, ...]
    warmup_start_index: int
    warmup_candles: tuple[Candle, ...]


@dataclass(frozen=True, slots=True)
class DataSplits:
    development: TimeSeriesSegment
    validation: TimeSeriesSegment
    out_of_sample: TimeSeriesSegment


def split_chronologically(
    candles: list[Candle] | tuple[Candle, ...],
    config: SplitConfig = SplitConfig(),
) -> DataSplits:
    """Create ordered, non-overlapping splits; never shuffle time-series data.

    The out-of-sample segment is last and must remain untouched until model
    selection and validation decisions are complete.
    """
    config.validate()
    data = validate_candles(candles)
    count = len(data)
    first = int(count * config.development_fraction)
    second = int(count * (config.development_fraction + config.validation_fraction))
    boundaries = (0, first, second, count)
    sizes = (first, second - first, count - second)
    if any(size < config.minimum_bars_per_split for size in sizes):
        raise ValueError("Insufficient candles for the configured minimum split size.")

    def segment(name: str, start: int, end: int) -> TimeSeriesSegment:
        part = tuple(data[start:end])
        warmup_start = max(0, start - config.warmup_bars)
        warmup = tuple(data[warmup_start:start])
        return TimeSeriesSegment(
            name=name,
            start_index=start,
            end_index=end,
            start_time=part[0].timestamp,
            end_time=part[-1].timestamp,
            candles=part,
            warmup_start_index=warmup_start,
            warmup_candles=warmup,
        )

    return DataSplits(
        development=segment("development", boundaries[0], boundaries[1]),
        validation=segment("validation", boundaries[1], boundaries[2]),
        out_of_sample=segment("out_of_sample", boundaries[2], boundaries[3]),
    )
