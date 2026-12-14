$ErrorActionPreference = "Stop"

Write-Host "Lirunex XAUUSD read-only collection"
Write-Host "Ensure MT5 is open and logged in to the intended Lirunex account."
Write-Host "This process reads broker metadata and closed historical candles only."
Write-Host ""

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Confirm MT5_SYMBOL and UTC dates, then rerun."
    exit 2
}

py -3.13 -m pip install -e ".[mt5]"
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

py -3.13 -m collect_lirunex
if ($LASTEXITCODE -ne 0) { throw "Lirunex collection failed. Review the error above; no partial archive should be treated as complete." }

Write-Host ""
Write-Host "Collection finished. Open data\lirunex_collection\Lirunex_XAUUSD_Collection.zip"
