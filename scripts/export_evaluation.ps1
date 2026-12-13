$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"
Set-Location $Backend

& $Python -m scripts.finalize_stale_interactions
& $Python -m scripts.export_interaction_evaluation --output-dir ./exports
Write-Host "Evaluation artifacts are in backend\exports."
