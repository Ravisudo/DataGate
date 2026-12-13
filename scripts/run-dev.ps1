<#
.SYNOPSIS
    Starts the FastAPI backend (127.0.0.1:8420) and Vite React frontend (127.0.0.1:5173) for local development.
#>
$Root = Split-Path -Parent $PSScriptRoot
$BackendCmd = "Set-Location '$Root'; & '.\.venv\Scripts\uvicorn.exe' datagate.api.app:app --host 127.0.0.1 --port 8420 --reload"
$FrontendCmd = "Set-Location '$Root\apps\web'; npm run dev"

Start-Process powershell -ArgumentList "-NoExit", "-Command", $BackendCmd
Start-Process powershell -ArgumentList "-NoExit", "-Command", $FrontendCmd
Write-Host "Launched backend on http://127.0.0.1:8420 and frontend on http://127.0.0.1:5173" -ForegroundColor Cyan
