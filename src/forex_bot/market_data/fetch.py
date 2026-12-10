"""Export a fixed UTC date range of closed XAUUSD candles from MT5."""
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

from .providers.mt5 import MT5MarketDataProvider
from .storage import save_candles_csv

logger = logging.getLogger(__name__)


def _utc_env(name: str) -> datetime:
    value = os.environ[name].strip()
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} must include a timezone, preferably UTC.")
    return parsed.astimezone(UTC)


def main() -> None:
    load_dotenv()
    symbol = os.getenv("MT5_SYMBOL", "XAUUSD.std").strip()
    timeframe = os.getenv("MT5_TIMEFRAME", "M15").strip().upper()
    start, end = _utc_env("MT5_START_UTC"), _utc_env("MT5_END_UTC")
    if start >= end:
        raise ValueError("MT5_START_UTC must be earlier than MT5_END_UTC.")
    terminal_path = os.getenv("MT5_TERMINAL_PATH", "").strip() or None
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with MT5MarketDataProvider(terminal_path=terminal_path) as provider:
        specs = provider.get_symbol_specifications(symbol)
        candles = provider.get_candles_range(symbol, timeframe, start, end)
        output = Path("data") / "raw" / f"{symbol}_{timeframe}_{start:%Y%m%d}_{end:%Y%m%d}.csv"
        save_candles_csv(output, candles)
    logger.info("Broker symbol: %s | digits=%s | point=%s | tick_size=%s | tick_value=%s | contract=%s",
                specs.symbol, specs.digits, specs.point, specs.trade_tick_size,
                specs.trade_tick_value, specs.trade_contract_size)
    logger.info("Saved %s closed candles from %s to %s UTC at %s",
                len(candles), start.isoformat(), end.isoformat(), output)
    if candles:
        logger.info("First candle UTC: %s | Last candle UTC: %s",
                    candles[0].timestamp.isoformat(), candles[-1].timestamp.isoformat())


if __name__ == "__main__":
    main()
