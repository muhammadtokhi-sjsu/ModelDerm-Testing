# Pilot: build a tiny test set and send ONE image through ModelDerm with Selenium.
# Run from the ModelDerm folder:   powershell -ExecutionPolicy Bypass -File .\pilot.ps1
# Needs: Python 3, Google Chrome. Selenium Manager downloads the matching chromedriver.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$tools = Join-Path $PSScriptRoot "Claude outputs"

Write-Host "== 1/5 install selenium"
python -m pip install --quiet --upgrade selenium

Write-Host "== 2/5 fetch Fitzpatrick17k CSV"
if (-not (Test-Path fitzpatrick17k.csv)) {
    Invoke-WebRequest "https://raw.githubusercontent.com/mattgroh/fitzpatrick17k/refs/heads/main/fitzpatrick17k.csv" -OutFile fitzpatrick17k.csv
}

Write-Host "== 3/5 prepare manifest + 1-per-label pilot sample (114 rows)"
python "$tools\f17k_testset.py" prepare fitzpatrick17k.csv out
python "$tools\f17k_testset.py" sample out\manifest.csv out\pilot_candidates.csv --per-cell 1 --strata label

Write-Host "== 4/5 download only those ~114 images, then export with neutral names"
python "$tools\f17k_testset.py" download out\pilot_candidates.csv out\images
python "$tools\f17k_testset.py" sample out\manifest.csv out\pilot.csv --per-cell 1 --strata label --images out\images --export upload

Write-Host "== 5/5 ONE image through ModelDerm (visible browser so you can watch)"
python "$tools\modelderm_runner.py" run out\pilot.csv upload predictions_pilot.csv --limit 1 --evidence evidence

Write-Host ""
Write-Host "Done. Check: predictions_pilot.csv, evidence\T00001.png, evidence\T00001.html, out\download_status.csv"
