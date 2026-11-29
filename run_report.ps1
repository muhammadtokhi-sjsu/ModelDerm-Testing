# Steps 6-9 of PLAN.md in one go: score, pass/fail rules, charts, dashboard.
# Run from the ModelDerm folder:
#   powershell -ExecutionPolicy Bypass -File .\run_report.ps1                      # final results -> reports\
#   powershell -ExecutionPolicy Bypass -File .\run_report.ps1 -Out reports_partial # while the run is still going
param([string]$Out = "reports")
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot "Claude outputs\study_analysis.py"

Write-Host "== 1/4 score (step 6) -> $Out\"
python $py score --out $Out
if ($LASTEXITCODE -ne 0) { Write-Host "scoring failed; stopping"; exit 1 }

Write-Host "`n== 2/4 pass/fail rules (step 7) -> $Out\validation.md"
python $py validate --out $Out
$verdict = $LASTEXITCODE   # 1 = a gated rule failed; that is a result, not a crash, so keep going

Write-Host "`n== 3/4 charts (step 8) -> $Out\charts\"
python -c "import matplotlib" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Host "installing matplotlib"; python -m pip install matplotlib }
python $py report --out $Out

Write-Host "`n== 4/4 dashboard (step 9) -> $Out\dashboard.html"
python $py dashboard --out $Out

Write-Host "`nDone. Open $Out\summary.md, $Out\validation.md, $Out\charts\README.md and $Out\dashboard.html"
if ($verdict -ne 0) { Write-Host "Validation verdict: FAIL (see $Out\validation.md)" } else { Write-Host "Validation verdict: PASS" }
