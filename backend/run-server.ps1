$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Backend virtual environment is missing. Run ..\start-dev.ps1 first.' }
& $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
