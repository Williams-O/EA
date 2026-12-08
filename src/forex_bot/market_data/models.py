"""Normalized, broker-independent market-data models."""
from dataclasses import dataclass
from datetime import datetime, timezone
import math


@dataclass(frozen=True, slots=True)
class Candle:
    """One OHLCV candle. Timestamps are normalized to UTC."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    tick_volume: int
    spread_points: int = 0
    real_volume: int = 0

    def __post_init__(self) -> None:
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("Candle timestamp must be timezone-aware.")
        object.__setattr__(self, "timestamp", self.timestamp.astimezone(timezone.utc))


@dataclass(frozen=True, slots=True)
class SymbolSpecifications:
    """Broker-reported contract metadata; values must not be guessed."""

    symbol: str
    digits: int
    point: float
    trade_tick_size: float
    trade_tick_value: float
    trade_contract_size: float
    volume_min: float
    volume_max: float
    volume_step: float
    trade_stops_level: int
    trade_freeze_level: int
    currency_base: str = ""
    currency_profit: str = ""
    currency_margin: str = ""

    def validate(self) -> None:
        if not self.symbol.strip():
            raise ValueError("Broker symbol must not be empty.")
        if self.digits < 0:
            raise ValueError("Symbol digits cannot be negative.")
        positive = {
            "point": self.point,
            "trade_tick_size": self.trade_tick_size,
            "trade_tick_value": self.trade_tick_value,
            "trade_contract_size": self.trade_contract_size,
            "volume_min": self.volume_min,
            "volume_max": self.volume_max,
            "volume_step": self.volume_step,
        }
        for name, value in positive.items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be a finite positive broker value.")
        if self.volume_min > self.volume_max:
            raise ValueError("volume_min cannot exceed volume_max.")
        if self.trade_stops_level < 0 or self.trade_freeze_level < 0:
            raise ValueError("Broker stop/freeze levels cannot be negative.")
