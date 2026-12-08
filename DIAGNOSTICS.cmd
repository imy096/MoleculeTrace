@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Run INSTALL_MOLECULETRACE.cmd first.
    pause
    exit /b 2
)
".venv\Scripts\python.exe" diagnostics.py
echo.
pause
