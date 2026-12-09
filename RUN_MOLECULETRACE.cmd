@echo off
setlocal
title MoleculeTrace 0.9.11
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo MoleculeTrace is not installed yet. Starting the installer...
    call "%~dp0INSTALL_MOLECULETRACE.cmd"
    if errorlevel 1 goto failed
)

".venv\Scripts\python.exe" -c "import streamlit, pymupdf, rdkit, reportlab, docx, pptx, openpyxl, PIL, sklearn" >nul 2>&1
if errorlevel 1 (
    echo The Python environment is incomplete. Starting repair/install...
    call "%~dp0INSTALL_MOLECULETRACE.cmd"
    if errorlevel 1 goto failed
)

".venv\Scripts\python.exe" -c "import importlib.metadata as m,sys; from packaging.version import Version; req={'streamlit':'1.67.0','PyMuPDF':'2.1','python-docx':'1.2.0','rdkit':'2026.9.2','python-pptx':'1.0.2','openpyxl':'3.1.5','reportlab':'5.1.0','Pillow':'13.0.0'}; sys.exit(0 if all(m.version(k)==v for k,v in req.items()) and Version(m.version('scikit-learn'))>=Version('1.8') else 1)" >nul 2>&1
if errorlevel 1 (
    echo Installed package versions differ from this release. Updating the environment...
    call "%~dp0INSTALL_MOLECULETRACE.cmd"
    if errorlevel 1 goto failed
)

echo.
echo Starting MoleculeTrace 0.9.11...
echo Keep this window open while using the application.
echo The application will open at http://localhost:8501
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
