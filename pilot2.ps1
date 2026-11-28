# Pilot 2: 1 image per disease from ALL usable images (Atlas + resolved DermaAmin),
# then send the first 3 through ModelDerm to test the result wait + parser.
# Run from the ModelDerm folder:   powershell -ExecutionPolicy Bypass -File .\pilot2.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$tools = Join-Path $PSScriptRoot "Claude outputs"

Write-Host "== 1/3 sample 1 image per disease from downloaded images -> out\pilot2.csv, upload2\"
python "$tools\f17k_testset.py" sample out\manifest.csv out\pilot2.csv --per-cell 1 --strata label --images out\images --export upload2

Write-Host "== 2/3 send 3 images through ModelDerm (visible Chrome window)"
python "$tools\modelderm_runner.py" run out\pilot2.csv upload2 predictions_pilot2.csv --limit 3 --evidence evidence2

Write-Host "== 3/3 results"
Get-Content predictions_pilot2.csv
