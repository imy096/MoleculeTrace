@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Run INSTALL_MOLECULETRACE.cmd first.
    pause
    exit /b 2
)
".venv\Scripts\python.exe" scripts\run_safe_tests.py
set "RESULT=%ERRORLEVEL%"
echo.
if "%RESULT%"=="0" (echo All tests passed.) else (echo Some tests failed.)
pause
exit /b %RESULT%
