"""Single-run, read-only Lirunex MT5 multi-timeframe collection package."""
import hashlib
import json
import logging
import os
import platform
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

from .providers.mt5 import MT5MarketDataProvider
from .storage import save_candles_csv

logger = logging.getLogger(__name__)
TIMEFRAMES = ("M5", "M15", "H1", "H4")


def _utc_env(name: str) -> datetime:
    raw = os.environ[name].strip()
    value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must include an explicit UTC offset.")
    return value.astimezone(UTC)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    load_dotenv()
    symbol = os.getenv("MT5_SYMBOL", "XAUUSD.std").strip()
    start, end = _utc_env("MT5_START_UTC"), _utc_env("MT5_END_UTC")
    if start >= end:
        raise ValueError("MT5_START_UTC must be earlier than MT5_END_UTC.")
    terminal_path = os.getenv("MT5_TERMINAL_PATH", "").strip() or None
    output_root = Path(os.getenv("MT5_COLLECTION_DIR", "data/lirunex_collection"))
    output_root.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    files: dict[str, dict[str, object]] = {}
    with MT5MarketDataProvider(terminal_path=terminal_path) as provider:
        metadata = provider.get_collection_metadata(symbol)
        specs = provider.get_symbol_specifications(symbol)
        if specs.currency_base.upper() and specs.currency_base.upper() != "XAU":
            raise ValueError(f"{symbol} base currency is {specs.currency_base}, not XAU; refusing collection.")
        if specs.currency_profit.upper() and specs.currency_profit.upper() != "USD":
            raise ValueError(f"{symbol} profit currency is {specs.currency_profit}, not USD; verify the gold contract.")
        for timeframe in TIMEFRAMES:
            candles = provider.get_candles_range(symbol, timeframe, start, end)
            if len(candles) < 2:
                raise RuntimeError(f"Insufficient {timeframe} history returned; collection stopped.")
            path = output_root / f"{symbol}_{timeframe}_{start:%Y%m%d}_{end:%Y%m%d}.csv"
            save_candles_csv(path, candles)
            files[timeframe] = {
                "file": path.name, "sha256": _sha256(path), "bars": len(candles),
                "first_bar_utc": candles[0].timestamp.isoformat(),
                "last_bar_utc": candles[-1].timestamp.isoformat(),
            }
            logger.info("%s: %s bars | %s to %s UTC", timeframe, len(candles),
                        candles[0].timestamp.isoformat(), candles[-1].timestamp.isoformat())

    first_times = [datetime.fromisoformat(str(item["first_bar_utc"])) for item in files.values()]
    last_times = [datetime.fromisoformat(str(item["last_bar_utc"])) for item in files.values()]
    common_start, common_end = max(first_times), min(last_times)
    if common_start >= common_end:
        raise RuntimeError("The four timeframes have no common historical interval.")

    manifest = {
        "schema_version": "1.0",
        "collection_id": datetime.now(UTC).strftime("lirunex-%Y%m%dT%H%M%SZ"),
        "collected_at_utc": datetime.now(UTC).isoformat(),
        "broker_context": metadata,
        "symbol_specifications": {
            "symbol": specs.symbol, "digits": specs.digits, "point": specs.point,
            "trade_tick_size": specs.trade_tick_size, "trade_tick_value": specs.trade_tick_value,
            "trade_contract_size": specs.trade_contract_size, "volume_min": specs.volume_min,
            "volume_max": specs.volume_max, "volume_step": specs.volume_step,
            "trade_stops_level": specs.trade_stops_level, "trade_freeze_level": specs.trade_freeze_level,
            "currency_base": specs.currency_base, "currency_profit": specs.currency_profit,
            "currency_margin": specs.currency_margin,
        },
        "requested_range_utc": {"start": start.isoformat(), "end": end.isoformat()},
        "common_observed_range_utc": {"start": common_start.isoformat(), "end": common_end.isoformat()},
        "timeframes": files,
        "collection_environment": {"python": platform.python_version(), "platform": platform.platform()},
        "limitations": [
            "MT5 OHLC bars are not tick data; bar spread is an approximation.",
            "Commission must be confirmed for the actual Lirunex account type.",
            "Swap fields are captured from MT5 but rollover application must be broker-verified.",
            "The common observed interval is reported; files are not silently trimmed or interpolated.",
            "Account login and credentials are deliberately excluded.",
        ],
    }
    manifest_path = output_root / "collection_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    archive = output_root / "Lirunex_XAUUSD_Collection.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for item in files.values():
            bundle.write(output_root / str(item["file"]), arcname=str(item["file"]))
        bundle.write(manifest_path, arcname=manifest_path.name)
    logger.info("Collection complete. Archive: %s", archive.resolve())


if __name__ == "__main__":
    main()
