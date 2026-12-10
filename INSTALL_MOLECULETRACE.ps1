$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root
$VenvDir = Join-Path $Root ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$AppVersion = (Get-Content -LiteralPath (Join-Path $Root "VERSION.txt") -Raw).Trim()
if (-not $AppVersion) { throw "VERSION.txt is missing or empty." }

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host " MoleculeTrace $AppVersion - Windows installation" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "Project folder: $Root"
Write-Host ""

# Find a supported 64-bit Python interpreter. Prefer direct executable paths
# before consulting the Python Launcher: some Windows installations expose
# python.exe correctly while py.exe has no registered runtime.
function Invoke-PythonRuntimeProbe {
    param(
        [Parameter(Mandatory = $true)][string]$Executable,
        [string[]]$PrefixArguments = @()
    )

    $PreviousErrorActionPreference = $ErrorActionPreference
    $ProbeOutput = $null
    $ProbeExitCode = 1
    try {
        # A launcher may write "No suitable Python runtime found" to stderr.
        # Treat that as a failed probe, not a terminating installer error.
        $ErrorActionPreference = "Continue"
        $ProbeOutput = & $Executable @PrefixArguments -c "import sys, struct; print(sys.version_info.major, sys.version_info.minor, struct.calcsize('P') * 8)" 2>&1
        $ProbeExitCode = $LASTEXITCODE
    } catch {
        return $null
    } finally {
        $ErrorActionPreference = $PreviousErrorActionPreference
    }

    if ($ProbeExitCode -ne 0) { return $null }
    $ProbeLine = @(
        $ProbeOutput |
            ForEach-Object { "$_".Trim() } |
            Where-Object { $_ -match "^\d+\s+\d+\s+64$" } |
            Select-Object -Last 1
    )
    if ($ProbeLine.Count -eq 0) { return $null }
    return $ProbeLine[0]
}

$PythonCommand = $null
$PythonArgs = @()
$SupportedVersions = @("3.12", "3.13", "3.11", "3.14", "3.15")
$Candidates = @()

foreach ($Version in @("312", "313", "311", "314", "315")) {
    $Candidates += "C:\Python$Version\python.exe"
}

if ($env:LOCALAPPDATA) {
    $UserPythonRoot = Join-Path $env:LOCALAPPDATA "Programs\Python"
    if (Test-Path -LiteralPath $UserPythonRoot) {
        $Candidates += Get-ChildItem -LiteralPath $UserPythonRoot -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match "^Python3\d+$" } |
            ForEach-Object { Join-Path $_.FullName "python.exe" }
    }
}

foreach ($CommandName in @("python", "python3")) {
    $CommandCandidates = Get-Command -Name $CommandName -All -CommandType Application -ErrorAction SilentlyContinue
    foreach ($CommandCandidate in $CommandCandidates) {
        if ($CommandCandidate.Source) { $Candidates += $CommandCandidate.Source }
    }
}

$Candidates = @($Candidates | Where-Object { $_ } | Select-Object -Unique)
foreach ($Candidate in $Candidates) {
    if (-not (Test-Path -LiteralPath $Candidate)) { continue }
    $VersionOutput = Invoke-PythonRuntimeProbe -Executable $Candidate
    if (-not $VersionOutput) { continue }
    $Parts = "$VersionOutput".Trim() -split "\s+"
    if ($Parts.Count -ge 3 -and $Parts[0] -eq "3" -and [int]$Parts[1] -ge 11 -and [int]$Parts[1] -le 15 -and $Parts[2] -eq "64") {
        $PythonCommand = $Candidate
        $PythonArgs = @()
        Write-Host "Found Python $($Parts[0]).$($Parts[1]) at $Candidate."
        break
    }
}

# The launcher remains a fallback for installations not exposed through PATH
# or the common installation directories. Its stderr is safely captured above.
if (-not $PythonCommand) {
    $PyLauncher = Get-Command -Name py -All -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($PyLauncher) {
        foreach ($Version in $SupportedVersions) {
            $Probe = Invoke-PythonRuntimeProbe -Executable $PyLauncher.Source -PrefixArguments @("-$Version")
            if (-not $Probe) { continue }
            $Parts = "$Probe".Trim() -split "\s+"
            if ($Parts.Count -ge 3 -and $Parts[0] -eq "3" -and [int]$Parts[1] -ge 11 -and [int]$Parts[1] -le 15 -and $Parts[2] -eq "64") {
                $PythonCommand = $PyLauncher.Source
                $PythonArgs = @("-$Version")
                Write-Host "Found Python $Version through the Python launcher."
                break
            }
        }
    }
}

if (-not $PythonCommand) {
    throw "Python 3.11 to 3.15 (64-bit) was not found. Install Python from https://www.python.org/downloads/windows/ and run this installer again."
}

# Reuse a healthy supported environment. If the existing venv is broken or
# incompatible, rename it instead of deleting it.
$ReuseVenv = $false
if (Test-Path -LiteralPath $VenvPython) {
    $VenvVersion = & $VenvPython -c "import sys, struct; print(sys.version_info.major, sys.version_info.minor, struct.calcsize('P') * 8)" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $Parts = "$VenvVersion".Trim() -split "\s+"
        if ($Parts.Count -ge 3 -and $Parts[0] -eq "3" -and [int]$Parts[1] -ge 11 -and [int]$Parts[1] -le 15 -and $Parts[2] -eq "64") {
            $ReuseVenv = $true
            Write-Host "Reusing the existing virtual environment (Python $($Parts[0]).$($Parts[1]))."
        }
    }
}

if ((Test-Path -LiteralPath $VenvDir) -and (-not $ReuseVenv)) {
    $BackupName = ".venv_backup_" + (Get-Date -Format "yyyyMMdd_HHmmss")
    Rename-Item -LiteralPath $VenvDir -NewName $BackupName
    Write-Host "The old virtual environment was preserved as $BackupName."
}

if (-not $ReuseVenv) {
    Write-Host "Creating a clean virtual environment..."
    & $PythonCommand @PythonArgs -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Python could not create the virtual environment." }
}

if (-not (Test-Path -LiteralPath $VenvPython)) {
    throw "Virtual-environment Python was not created at $VenvPython."
}

Write-Host ""
Write-Host "Installing the pinned MoleculeTrace dependencies..."
& $VenvPython -m pip install --disable-pip-version-check --retries 8 --timeout 45 -r (Join-Path $Root "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Dependency installation failed after 8 retries. Verify DNS and HTTPS access to pypi.org and files.pythonhosted.org, then rerun INSTALL_MOLECULETRACE.cmd."
}

Write-Host ""
Write-Host "Checking runtime imports..."
& $VenvPython -c "import streamlit, pymupdf, rdkit, docx, pptx, openpyxl, reportlab, PIL, plotly; print('All required research-workbench runtime packages imported successfully.')"
if ($LASTEXITCODE -ne 0) { throw "One or more runtime dependencies could not be imported." }

Write-Host ""
Write-Host "Compiling application modules..."
& $VenvPython -m compileall -q app.py engine
if ($LASTEXITCODE -ne 0) { throw "Python compilation failed." }

Write-Host ""
Write-Host "Running the complete regression suite..."
& $VenvPython scripts/run_safe_tests.py
if ($LASTEXITCODE -ne 0) { throw "The regression suite failed. Do not use this installation until the failure is resolved." }

Write-Host ""
Write-Host "Checking dependency consistency..."
& $VenvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw "The installed Python dependencies have conflicts." }

Write-Host ""
Write-Host "INSTALLATION COMPLETED SUCCESSFULLY." -ForegroundColor Green
Write-Host "Next: double-click RUN_MOLECULETRACE.cmd to start the application."
Write-Host "Optional: run INSTALL_TESSERACT_OCR.cmd to enable scanned-PDF OCR."
exit 0
