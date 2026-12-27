param(
    # Install or update everything, then stop without starting the server.
    [switch]$InstallOnly
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

# The check prints what is missing; stop here rather than start a server
# that cannot prepare recordings.
& "$PSScriptRoot\check_windows.ps1"
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "PopEx was not started. Fix the items marked above, reopen PowerShell, and run this script again." -ForegroundColor Red
    exit 1
}

$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $venvPython)) {
        Write-Host "The Python virtual environment could not be created in $repoRoot\.venv." -ForegroundColor Red
        exit 1
    }
}

& $venvPython -c "pass"
if ($LASTEXITCODE -ne 0) {
    Write-Host "The Python that .venv was made with is no longer there. Delete the folder $repoRoot\.venv and run this script again. Your recordings are in the folder data and stay." -ForegroundColor Red
    exit 1
}

# Installing needs the internet, and PopEx does not. So it is done the first time, and again when an update asks for
# other packages. The file is written last, so an installation that broke off is repeated.
$installedFile = Join-Path $repoRoot ".venv\popex-installed.txt"
$wanted = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $repoRoot "pyproject.toml")).Hash
$installed = (Test-Path $installedFile) -and ((Get-Content -LiteralPath $installedFile -TotalCount 1) -eq $wanted)
if ($InstallOnly -or -not $installed) {
    Write-Host "Installing what PopEx needs. This takes the internet, and is not repeated at the next start..." -ForegroundColor Cyan
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        Write-Host "pip could not be updated; check the network connection and try again." -ForegroundColor Red
        exit 1
    }
    & $venvPython -m pip install -e ".[dev]"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "What PopEx needs could not be installed. The messages above say which package failed. Check the internet connection and run this script again." -ForegroundColor Red
        exit 1
    }
    Set-Content -LiteralPath $installedFile -Value $wanted -Encoding ASCII
}

New-Item -ItemType Directory -Force -Path (Join-Path $repoRoot "data") | Out-Null

if ($InstallOnly) {
    Write-Host "PopEx is installed. Run this script again without -InstallOnly to start it." -ForegroundColor Green
    exit 0
}

Write-Host ""
Write-Host "Starting PopEx at http://localhost:8000" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop it." -ForegroundColor DarkGray
& $venvPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
