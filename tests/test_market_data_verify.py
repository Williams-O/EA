import json
from datetime import UTC, datetime, timedelta

import pytest

from forex_bot.market_data.archive import archive_historical_run
from forex_bot.market_data.models import Candle, SymbolSpecifications
from forex_bot.market_data.verify import verify_archive_bundle


def _archive(directory):
    start = datetime(2025, 2, 1, tzinfo=UTC)
    candles = [
        Candle(
            start + timedelta(minutes=5 * i),
            2700.0 + i, 2701.0 + i, 2699.0 + i, 2700.5 + i,
            100 + i, 16, 0,
        )
        for i in range(8)
    ]
    specs = SymbolSpecifications(
        symbol="XAUUSD.std", digits=2, point=0.01, trade_tick_size=0.01,
        trade_tick_value=1.0, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_stops_level=0,
        trade_freeze_level=0, currency_base="XAU", currency_profit="USD",
        currency_margin="USD",
    )
    return archive_historical_run(
        directory,
        symbol="XAUUSD.std",
        timeframe="M5",
        start=start,
        end=start + timedelta(days=1),
        candles=candles,
        specs=specs,
        account_context={
            "broker": "Lirunex Ltd", "server": "Lirunex-Demo", "account_currency": "USD",
        },
        code_revision="def456",
    )


def test_verifier_accepts_intact_archive_and_returns_verified_context(tmp_path):
    artifacts = _archive(tmp_path)
    result = verify_archive_bundle(artifacts["manifest"])
    assert result["valid"] is True
    assert result["candle_count"] == 8
    assert result["broker"] == "Lirunex Ltd"
    assert result["server"] == "Lirunex-Demo"
    assert result["symbol"] == "XAUUSD.std"
    assert result["timeframe"] == "M5"
    assert result["source_snapshot_sha256"] == artifacts["source_snapshot_sha256"]
    assert result["data_quality"]["zero_spread_bars"] == 0
    assert "weekday_only_gaps" in result["data_quality"]
    assert "calendar_weekend_overlap_gaps" in result["data_quality"]


def test_verifier_rejects_modified_source_or_normalized_files(tmp_path):
    artifacts = _archive(tmp_path)
    artifacts["source_snapshot"].write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_archive_bundle(artifacts["manifest"])

    other = tmp_path / "other"
    other.mkdir()
    artifacts = _archive(other)
    with artifacts["normalized_candles"].open("a", encoding="utf-8") as handle:
        handle.write("tampered")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_archive_bundle(artifacts["manifest"])


def test_verifier_rejects_manifest_metadata_tampering(tmp_path):
    artifacts = _archive(tmp_path)
    manifest = json.loads(artifacts["manifest"].read_text(encoding="utf-8"))
    manifest["broker"] = "Unverified broker"
    artifacts["manifest"].write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="Manifest SHA-256 mismatch"):
        verify_archive_bundle(artifacts["manifest"])


def test_verifier_rejects_missing_archive_artifact(tmp_path):
    artifacts = _archive(tmp_path)
    artifacts["source_snapshot"].unlink()
    with pytest.raises(FileNotFoundError, match="source snapshot is missing"):
        verify_archive_bundle(artifacts["manifest"])
