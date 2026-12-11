param(
    [switch]$UsePostgres
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw 'Python was not found. Install Python 3.12 or newer and rerun this script.'
}
if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw 'Node.js and npm were not found. Install Node.js 20 or newer and rerun this script.'
}

if (-not (Test-Path (Join-Path $root '.env'))) {
    Copy-Item (Join-Path $root '.env.example') (Join-Path $root '.env')
    Write-Host 'Created .env from the development template.' -ForegroundColor Yellow
}

if ($UsePostgres) {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker was not found. Rerun without -UsePostgres to use SQLite for local testing.'
    }
    Push-Location $root
    try { docker compose up -d db } finally { Pop-Location }
    $env:DATABASE_URL = 'postgresql+psycopg://school:school_dev_only@localhost:5432/school_results'
    Write-Host 'Using PostgreSQL from docker-compose.yml.' -ForegroundColor Cyan
} else {
    $env:DATABASE_URL = 'sqlite:///./school_results.db'
    Write-Host 'Using a local SQLite database for quick development testing.' -ForegroundColor Cyan
}

$venvPython = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) {
    Write-Host 'Creating backend virtual environment...'
    Push-Location $backend
    try { python -m venv .venv } finally { Pop-Location }
}

Write-Host 'Installing/checking backend packages...'
Push-Location $backend
try {
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }
    & $venvPython -m alembic -c alembic.ini upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
    & $venvPython -m scripts.create_admin --if-missing
    if ($LASTEXITCODE -ne 0) { throw 'Administrator setup failed.' }
} finally { Pop-Location }

$viteCommand = Join-Path $frontend 'node_modules\.bin\vite.cmd'
if (-not (Test-Path $viteCommand)) {
    Write-Host 'Installing frontend packages (this can take a few minutes)...'
    Push-Location $frontend
    try {
        npm install
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    } finally { Pop-Location }
}

Write-Host 'Starting API and frontend in separate windows...'
$backendRunner = Join-Path $backend 'run-server.ps1'
$frontendRunner = Join-Path $frontend 'run-server.ps1'
Start-Process powershell.exe -ArgumentList "-NoExit -ExecutionPolicy Bypass -File `"$backendRunner`""
Start-Process powershell.exe -ArgumentList "-NoExit -ExecutionPolicy Bypass -File `"$frontendRunner`""

Write-Host ''
Write-Host 'Frontend: http://127.0.0.1:5173' -ForegroundColor Green
Write-Host 'Backend:  http://localhost:8000' -ForegroundColor Green
Write-Host 'API docs: http://localhost:8000/docs' -ForegroundColor Green
Write-Host 'Stop each service with Ctrl+C in its window.' -ForegroundColor Yellow
