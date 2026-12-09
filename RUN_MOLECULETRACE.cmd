@echo off
setlocal
title MoleculeTrace 1.0.0
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo MoleculeTrace is not installed yet. Starting the installer...
    call "%~dp0INSTALL_MOLECULETRACE.cmd"
    if errorlevel 1 goto failed
)

".venv\Scripts\python.exe" -c "import streamlit,pymupdf,docx,pptx,openpyxl,reportlab,PIL" >nul 2>&1
if errorlevel 1 (
    echo The Python environment is incomplete. Starting repair/install...
    call "%~dp0INSTALL_MOLECULETRACE.cmd"
    if errorlevel 1 goto failed
)

echo.
echo Starting MoleculeTrace 1.0.0...
echo Keep this window open while using the application.
echo Open http://localhost:8501 in your browser.
echo To stop it, press CTRL+C in this window.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo MoleculeTrace could not be started. Run DIAGNOSTICS.cmd and share its output.
pause
exit /b 1
