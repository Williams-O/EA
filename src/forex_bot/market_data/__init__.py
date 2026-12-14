"""Validated market-data interfaces and models for the EA."""

from .models import Candle, SymbolSpecifications
from .validation import validate_candles

__all__ = ["Candle", "SymbolSpecifications", "validate_candles"]
