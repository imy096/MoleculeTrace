$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root
$VenvDir = Join-Path $Root ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host " MoleculeTrace 1.0.0 - Windows installation" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan

$PythonCommand = $null
$PythonArgs = @()
$Launcher = Get-Command py -ErrorAction SilentlyContinue
if ($Launcher) {
    & $Launcher.Source -3.12 -c "import sys,struct; raise SystemExit(0 if sys.version_info[:2] == (3,12) and struct.calcsize('P') == 8 else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { $PythonCommand = $Launcher.Source; $PythonArgs = @("-3.12") }
}
if (-not $PythonCommand) {
    $PythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($PythonCmd) {
        & $PythonCmd.Source -c "import sys,struct; raise SystemExit(0 if sys.version_info[:2] == (3,12) and struct.calcsize('P') == 8 else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { $PythonCommand = $PythonCmd.Source; $PythonArgs = @() }
    }
}
if (-not $PythonCommand) {
    throw "Python 3.12 (64-bit) was not found. Install Python 3.12 from https://www.python.org/downloads/ and rerun this installer."
}

$ReuseVenv = $false
if (Test-Path -LiteralPath $VenvPython) {
    & $VenvPython -c "import sys,struct; raise SystemExit(0 if sys.version_info[:2] == (3,12) and struct.calcsize('P') == 8 else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { $ReuseVenv = $true; Write-Host "Reusing the existing Python 3.12 environment." }
}
if ((Test-Path -LiteralPath $VenvDir) -and (-not $ReuseVenv)) {
    $BackupName = ".venv_backup_" + (Get-Date -Format "yyyyMMdd_HHmmss")
    Rename-Item -LiteralPath $VenvDir -NewName $BackupName
    Write-Host "The previous environment was preserved as $BackupName."
}
if (-not $ReuseVenv) {
    & $PythonCommand @PythonArgs -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Python could not create the virtual environment." }
}
if (-not (Test-Path -LiteralPath $VenvPython)) { throw "Virtual-environment Python was not created." }

Write-Host "Installing runtime dependencies..."
& $VenvPython -m pip install --disable-pip-version-check --retries 8 --timeout 45 -r (Join-Path $Root "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. Check the internet connection and rerun the installer." }

Write-Host "Checking required imports..."
& $VenvPython -c "import streamlit,pymupdf,docx,pptx,openpyxl,reportlab,PIL"
if ($LASTEXITCODE -ne 0) { throw "One or more runtime dependencies could not be imported." }

Write-Host "Compiling application modules..."
& $VenvPython -m compileall -q app.py engine
if ($LASTEXITCODE -ne 0) { throw "Python compilation failed." }

Write-Host "Running regression tests..."
& $VenvPython -m unittest discover -s . -p "test_*.py" -v
if ($LASTEXITCODE -ne 0) { throw "The regression suite failed. Do not use this installation until the failure is resolved." }

Write-Host "Checking dependency consistency..."
& $VenvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw "The installed Python dependencies have conflicts." }

Write-Host ""
Write-Host "INSTALLATION COMPLETED SUCCESSFULLY." -ForegroundColor Green
Write-Host "Next: run RUN_MOLECULETRACE.cmd."
exit 0
