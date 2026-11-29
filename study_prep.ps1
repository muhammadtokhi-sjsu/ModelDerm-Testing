# Study set, step 2 of PLAN.md: download the candidate images, then pick the final test set.
# Run from the ModelDerm folder:   powershell -ExecutionPolicy Bypass -File .\study_prep.ps1
# Safe to re-run: images already in out\images are skipped.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$tools = Join-Path $PSScriptRoot "Claude outputs"

Write-Host "== 1/2 download candidate images (about 700, roughly 10-20 min) -> out\images"
python "$tools\f17k_testset.py" download out\study_candidates.csv out\images

Write-Host "== 2/2 pick 43 per category x skin-type group (>= 250 px), export to upload3\"
if (Test-Path upload3) { Write-Host "upload3\ already exists: delete or rename it first"; exit 1 }
python "$tools\f17k_testset.py" finalize out\study_candidates.csv out\images out\study.csv --per-cell 43 --export upload3

Write-Host "`nNext (step 3): python modelderm_runner.py run out\study.csv upload3 predictions_study.csv --evidence evidence3"
