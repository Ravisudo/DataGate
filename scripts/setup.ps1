<#
.SYNOPSIS
    First-time setup script for DataGate on Windows 11.
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]" -e ".\cli"

Push-Location apps\web
npm install
npm run build
Pop-Location

& .\.venv\Scripts\python.exe scripts\generate_sample_data.py
& .\.venv\Scripts\datagate.exe doctor
Write-Host "DataGate setup complete. Run '.\.venv\Scripts\datagate.exe serve --open-browser' to start." -ForegroundColor Green
