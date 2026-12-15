import csv
import json
from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.market_data.archive import archive_historical_run
from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.market_data.storage import sha256_file


def _candles(count=8):
    start = datetime(2025, 1, 1, tzinfo=UTC)
    return [
        Candle(
            start + timedelta(minutes=5 * i),
            2650.0 + i, 2651.0 + i, 2649.0 + i, 2650.5 + i,
            120 + i, 18, 0,
        )
        for i in range(count)
    ]


def _specs():
    return SymbolSpecifications(
        symbol="XAUUSD.std", digits=2, point=0.01, trade_tick_size=0.01,
        trade_tick_value=1.0, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_stops_level=0,
        trade_freeze_level=0, currency_base="XAU", currency_profit="USD",
        currency_margin="USD",
    )


def test_archive_writes_source_normalized_and_manifest_with_exact_hashes(tmp_path):
    artifacts = archive_historical_run(
        tmp_path,
        symbol="XAUUSD.std",
        timeframe="M5",
        start=datetime(2025, 1, 1, tzinfo=UTC),
        end=datetime(2025, 1, 2, tzinfo=UTC),
        candles=_candles(),
        specs=_specs(),
        account_context={
            "broker": "Lirunex", "server": "Lirunex-Demo", "account_currency": "USD",
        },
        code_revision="abc123",
    )

    for key in ("source_snapshot", "normalized_candles", "manifest"):
        assert artifacts[key].is_file()

    assert sha256_file(artifacts["source_snapshot"]) == artifacts["source_snapshot_sha256"]
    assert sha256_file(artifacts["normalized_candles"]) == artifacts["normalized_candles_sha256"]

    with artifacts["source_snapshot"].open(encoding="utf-8", newline="") as handle:
        source_rows = list(csv.DictReader(handle))
    assert len(source_rows) == len(_candles())
    assert source_rows[0]["time_epoch"] == str(int(_candles()[0].timestamp.timestamp()))
    assert source_rows[0]["spread"] == "18"

    with artifacts["normalized_candles"].open(encoding="utf-8", newline="") as handle:
        normalized_rows = list(csv.DictReader(handle))
    assert normalized_rows[0]["timestamp"] == _candles()[0].timestamp.isoformat()

    manifest = json.loads(artifacts["manifest"].read_text(encoding="utf-8"))
    assert manifest["broker"] == "Lirunex"
    assert manifest["server"] == "Lirunex-Demo"
    assert manifest["account_currency"] == "USD"
    assert manifest["symbol"] == "XAUUSD.std"
    assert manifest["timeframe"] == "M5"
    assert manifest["code_revision"] == "abc123"
    assert manifest["source_snapshot_sha256"] == artifacts["source_snapshot_sha256"]
    assert manifest["normalized_candles_sha256"] == artifacts["normalized_candles_sha256"]
    assert manifest["data_candle_count"] == len(_candles())

    with pytest.raises(FileExistsError, match="never overwritten"):
        archive_historical_run(
            tmp_path,
            symbol="XAUUSD.std",
            timeframe="M5",
            start=datetime(2025, 1, 1, tzinfo=UTC),
            end=datetime(2025, 1, 2, tzinfo=UTC),
            candles=_candles(),
            specs=_specs(),
            account_context={
                "broker": "Lirunex", "server": "Lirunex-Demo", "account_currency": "USD",
            },
            code_revision="abc123",
        )


def test_archive_rejects_missing_broker_context_or_unknown_revision(tmp_path):
    common = {
        "symbol": "XAUUSD.std",
        "timeframe": "M5",
        "start": datetime(2025, 1, 1, tzinfo=UTC),
        "end": datetime(2025, 1, 2, tzinfo=UTC),
        "candles": _candles(),
        "specs": _specs(),
        "account_context": {
            "broker": "Lirunex", "server": "Lirunex-Demo", "account_currency": "USD",
        },
        "code_revision": "abc123",
    }
    with pytest.raises(ValueError, match="code revision"):
        archive_historical_run(tmp_path, **{**common, "code_revision": "unknown"})
    with pytest.raises(ValueError, match="Broker, server"):
        archive_historical_run(
            tmp_path, **{**common, "account_context": {"broker": "", "server": "", "account_currency": ""}},
        )
