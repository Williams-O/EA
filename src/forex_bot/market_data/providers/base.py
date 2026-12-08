"""Provider protocol shared by broker and historical-data adapters."""
from typing import Protocol

from ..models import Candle, SymbolSpecifications


class MarketDataProvider(Protocol):
    def get_candles(self, symbol: str, timeframe: str, count: int,
                    *, include_forming: bool = False) -> list[Candle]: ...

    def get_symbol_specifications(self, symbol: str) -> SymbolSpecifications: ...
