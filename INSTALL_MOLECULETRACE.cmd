@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0INSTALL_MOLECULETRACE.ps1"
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
    echo Installation failed. Read the error above, correct it, and run this installer again.
) else (
    echo MoleculeTrace is installed. You can now run RUN_MOLECULETRACE.cmd.
)
pause
exit /b %RESULT%
