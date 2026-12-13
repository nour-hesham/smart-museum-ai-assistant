$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Backend virtual environment not found. Create backend\.venv with Python 3.10 first."
}

Set-Location $Backend
Write-Host "Validating FFmpeg configuration..."
& $Python -c "from services.speech_service import _ffmpeg_available; import sys; print('FFmpeg available:', _ffmpeg_available()); sys.exit(0 if _ffmpeg_available() else 1)"

Write-Host "Starting Museum Kiosk API on http://127.0.0.1:8000"
Write-Host "Readiness: http://127.0.0.1:8000/api/readiness"
& $Python -m uvicorn main:app --host 127.0.0.1 --port 8000
