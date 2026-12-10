"""Fetch validated XAUUSD candles from an already logged-in MT5 terminal."""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

from .providers.mt5 import MT5MarketDataProvider
from .storage import save_candles_csv


logger = logging.getLogger(__name__)


def main() -> None:
    load_dotenv()
    symbol = os.getenv("MT5_SYMBOL", "XAUUSD").strip()
    timeframe = os.getenv("MT5_TIMEFRAME", "M15").strip().upper()
    count = int(os.getenv("MT5_CANDLE_COUNT", "500"))
    terminal_path = os.getenv("MT5_TERMINAL_PATH", "").strip() or None
    if count <= 0:
        raise ValueError("MT5_CANDLE_COUNT must be a positive integer.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with MT5MarketDataProvider(terminal_path=terminal_path) as provider:
        specs = provider.get_symbol_specifications(symbol)
        candles = provider.get_candles(symbol, timeframe, count, include_forming=False)
        output = Path("data") / "raw" / f"{symbol}_{timeframe}.csv"
        save_candles_csv(output, candles)
    logger.info("Broker symbol: %s", specs.symbol)
    logger.info("Digits=%s point=%s tick_size=%s tick_value=%s contract_size=%s",
                 specs.digits, specs.point, specs.trade_tick_size,
                 specs.trade_tick_value, specs.trade_contract_size)
    logger.info("Saved %s closed candles to %s", len(candles), output)
    logger.info("Latest candle (UTC): %s", candles[-1].timestamp.isoformat())


if __name__ == "__main__":
    main()
