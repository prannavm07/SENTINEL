
# ==========================================
# SENTINEL 2.0 STARTUP SCRIPT
# ==========================================

$ErrorActionPreference = "Stop"

$root = $PSScriptRoot

$python = Join-Path `
    $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {

    Write-Host `
        "Python virtual environment not found." `
        -ForegroundColor Red

    exit 1

}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "      SENTINEL 2.0 CONTROL CENTRE" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "Starting monitoring worker..." `
    -ForegroundColor Green

Start-Process `
    -FilePath $python `
    -ArgumentList @(
        "-m",
        "services.scheduler"
    ) `
    -WorkingDirectory $root

Write-Host "Starting Streamlit application..." `
    -ForegroundColor Green

Start-Process `
    -FilePath $python `
    -ArgumentList @(
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.address",
        "127.0.0.1",
        "--server.port",
        "8501"
    ) `
    -WorkingDirectory $root

Write-Host ""
Write-Host "Startup commands launched." -ForegroundColor Cyan
Write-Host "Application: http://127.0.0.1:8501"
Write-Host "Check both process windows for errors."
Write-Host "Use Ctrl+C in each window to stop SENTINEL."
