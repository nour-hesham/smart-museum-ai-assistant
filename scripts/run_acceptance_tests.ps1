param(
    [switch]$SkipDatabaseAcceptance
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Backend virtual environment not found."
}

Set-Location $Backend
& $Python -m pytest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $Python -m scripts.validate_rag_documents

if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not $SkipDatabaseAcceptance) {
    & $Python -m scripts.validate_interaction_logging
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $Python -m scripts.run_text_acceptance
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $Python -m scripts.check_service_readiness
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

}

Set-Location $Frontend
npm.cmd run check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "All requested acceptance checks completed."
