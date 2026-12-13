<#
.SYNOPSIS
    Runs all backend pytest and frontend vitest suites.
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

& .\.venv\Scripts\pytest.exe backend\tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Push-Location apps\web
npm test
$WebExit = $LASTEXITCODE
Pop-Location
exit $WebExit
