"""MetaTrader 5 data adapter. It retrieves data only and never sends orders."""
from datetime import UTC, datetime, timedelta
from typing import Any, Self

from ..models import Candle, SymbolSpecifications
from ..validation import validate_candles

_TIMEFRAMES = {
    "M1": "TIMEFRAME_M1", "M5": "TIMEFRAME_M5", "M15": "TIMEFRAME_M15",
    "M30": "TIMEFRAME_M30", "H1": "TIMEFRAME_H1", "H4": "TIMEFRAME_H4",
    "D1": "TIMEFRAME_D1",
}

_TIMEFRAME_DELTAS = {
    "M1": timedelta(minutes=1),
    "M5": timedelta(minutes=5),
    "M15": timedelta(minutes=15),
    "M30": timedelta(minutes=30),
    "H1": timedelta(hours=1),
    "H4": timedelta(hours=4),
    "D1": timedelta(days=1),
}


class MT5MarketDataProvider:
    """Read-only adapter for an already installed and logged-in MT5 terminal."""

    def __init__(self, terminal_path: str | None = None) -> None:
        try:
            import MetaTrader5 as mt5
        except ImportError as exc:
            raise RuntimeError(
                "MetaTrader5 package is missing. Install the optional 'mt5' dependency."
            ) from exc
        self._mt5 = mt5
        self._connected = bool(mt5.initialize(path=terminal_path) if terminal_path else mt5.initialize())
        if not self._connected:
            error = mt5.last_error()
            mt5.shutdown()
            raise ConnectionError(f"Could not initialize MetaTrader 5: {error}")

    def close(self) -> None:
        if self._connected:
            self._mt5.shutdown()
            self._connected = False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _require_symbol(self, symbol: str) -> Any:
        if not symbol or not symbol.strip():
            raise ValueError("An exact broker symbol is required (for example XAUUSD).")
        if not self._mt5.symbol_select(symbol, True):
            raise RuntimeError(f"Could not select broker symbol {symbol!r}: {self._mt5.last_error()}")
        info = self._mt5.symbol_info(symbol)
        if info is None:
            raise RuntimeError(f"Broker returned no symbol metadata for {symbol!r}.")
        return info

    def get_candles(self, symbol: str, timeframe: str, count: int,
                    *, include_forming: bool = False) -> list[Candle]:
        if count <= 0:
            raise ValueError("count must be positive.")
        tf_name = _TIMEFRAMES.get(timeframe.upper())
        if tf_name is None:
            raise ValueError(f"Unsupported timeframe {timeframe!r}; choose {', '.join(_TIMEFRAMES)}.")
        self._require_symbol(symbol)
        tf = getattr(self._mt5, tf_name)
        requested = count if include_forming else count + 1
        rates = self._mt5.copy_rates_from_pos(symbol, tf, 0, requested)
        if rates is None:
            raise RuntimeError(f"MT5 candle request failed: {self._mt5.last_error()}")
        rows = list(rates)
        # MT5 position zero is the currently forming candle. Exclude it by default.
        if not include_forming and rows:
            rows = rows[:-1]
        candles = [
            Candle(
                timestamp=datetime.fromtimestamp(int(row["time"]), tz=UTC),
                open=float(row["open"]), high=float(row["high"]),
                low=float(row["low"]), close=float(row["close"]),
                tick_volume=int(row["tick_volume"]),
                spread_points=int(row["spread"]), real_volume=int(row["real_volume"]),
            )
            for row in rows
        ]
        candles.sort(key=lambda item: item.timestamp)
        return validate_candles(candles)


    def get_candles_range(self, symbol: str, timeframe: str,
                          start: datetime, end: datetime) -> list[Candle]:
        """Fetch a fixed UTC date range and retain only fully closed candles."""
        if start.tzinfo is None or start.utcoffset() is None or end.tzinfo is None or end.utcoffset() is None:
            raise ValueError("Historical range boundaries must be timezone-aware.")
        start_utc, end_utc = start.astimezone(UTC), end.astimezone(UTC)
        if start_utc >= end_utc:
            raise ValueError("Historical start must be earlier than end.")
        key = timeframe.upper()
        tf_name = _TIMEFRAMES.get(key)
        if tf_name is None:
            raise ValueError(f"Unsupported timeframe {timeframe!r}; choose {', '.join(_TIMEFRAMES)}.")
        self._require_symbol(symbol)
        rates = self._mt5.copy_rates_range(
            symbol, getattr(self._mt5, tf_name), start_utc, end_utc,
        )
        if rates is None:
            raise RuntimeError(f"MT5 historical range request failed: {self._mt5.last_error()}")
        now = datetime.now(UTC)
        duration = _TIMEFRAME_DELTAS[key]
        candles = []
        for row in rates:
            opened = datetime.fromtimestamp(int(row["time"]), tz=UTC)
            if opened + duration > now:
                continue
            candles.append(Candle(
                timestamp=opened, open=float(row["open"]), high=float(row["high"]),
                low=float(row["low"]), close=float(row["close"]),
                tick_volume=int(row["tick_volume"]), spread_points=int(row["spread"]),
                real_volume=int(row["real_volume"]),
            ))
        return validate_candles(candles)

    def get_account_context(self) -> dict[str, str]:
        """Return non-secret broker identity and account currency from MT5."""
        account = self._mt5.account_info()
        if account is None:
            raise RuntimeError(f"Could not read MT5 account context: {self._mt5.last_error()}")
        context = {
            "broker": str(account.company).strip(),
            "server": str(account.server).strip(),
            "account_currency": str(account.currency).strip(),
        }
        missing = [name for name, value in context.items() if not value]
        if missing:
            raise RuntimeError(
                "MT5 did not provide required account metadata: " + ", ".join(missing)
            )
        return context

    def get_symbol_specifications(self, symbol: str) -> SymbolSpecifications:
        info = self._require_symbol(symbol)
        specs = SymbolSpecifications(
            symbol=symbol, digits=int(info.digits), point=float(info.point),
            trade_tick_size=float(info.trade_tick_size),
            trade_tick_value=float(info.trade_tick_value),
            trade_contract_size=float(info.trade_contract_size),
            volume_min=float(info.volume_min), volume_max=float(info.volume_max),
            volume_step=float(info.volume_step),
            trade_stops_level=int(info.trade_stops_level),
            trade_freeze_level=int(info.trade_freeze_level),
            currency_base=str(info.currency_base), currency_profit=str(info.currency_profit),
            currency_margin=str(info.currency_margin),
        )
        specs.validate()
        return specs
