"""Archive a fixed UTC date range of closed XAUUSD candles from MT5."""

import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

from .archive import archive_historical_run
from .providers.mt5 import MT5MarketDataProvider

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
    code_revision = os.getenv("BOT_CODE_REVISION", "").strip()
    if not code_revision:
        raise ValueError(
            "Set BOT_CODE_REVISION to the exact Git commit before exporting "
            "(PowerShell: $env:BOT_CODE_REVISION = (git rev-parse HEAD))."
        )
    terminal_path = os.getenv("MT5_TERMINAL_PATH", "").strip() or None
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    with MT5MarketDataProvider(terminal_path=terminal_path) as provider:
        account_context = provider.get_account_context()
        specs = provider.get_symbol_specifications(symbol)
        candles = provider.get_candles_range(symbol, timeframe, start, end)
        artifacts = archive_historical_run(
            Path("data") / "raw",
            symbol=symbol,
            timeframe=timeframe,
            start=start,
            end=end,
            candles=candles,
            specs=specs,
            account_context=account_context,
            code_revision=code_revision,
        )

    logger.info(
        "Broker: %s | server: %s | account currency: %s",
        account_context["broker"], account_context["server"],
        account_context["account_currency"],
    )
    logger.info(
        "Symbol: %s | digits=%s | point=%s | tick_size=%s | tick_value=%s | contract=%s",
        specs.symbol, specs.digits, specs.point, specs.trade_tick_size,
        specs.trade_tick_value, specs.trade_contract_size,
    )
    logger.info(
        "Archived %s closed candles (%s to %s UTC).",
        artifacts["candle_count"], start.isoformat(), end.isoformat(),
    )
    logger.info("MT5 source snapshot: %s | SHA-256: %s",
                artifacts["source_snapshot"], artifacts["source_snapshot_sha256"])
    logger.info("Normalized candles: %s | SHA-256: %s",
                artifacts["normalized_candles"], artifacts["normalized_candles_sha256"])
    logger.info("Run manifest: %s | SHA-256: %s",
                artifacts["manifest"], artifacts["manifest_sha256"])


if __name__ == "__main__":
    main()
