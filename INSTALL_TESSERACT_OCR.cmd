@echo off
setlocal
title MoleculeTrace - Install Tesseract OCR
cd /d "%~dp0"

echo.
echo MoleculeTrace uses Tesseract for scanned or image-only PDF pages.
echo The OCR engine is optional; normal selectable-text PDF extraction works without it.
echo.

where winget >nul 2>nul
if errorlevel 1 (
    echo Windows Package Manager (winget) was not found.
    echo Opening the UB Mannheim Windows installer page.
    start "" "https://github.com/UB-Mannheim/tesseract/wiki"
    echo Download and install the 64-bit Tesseract installer.
    echo Include English language data (eng) and any other languages you need.
    echo MoleculeTrace checks the standard Tesseract installation path automatically.
    pause
    exit /b 0
)

echo Installing Tesseract OCR from the UB Mannheim Windows package...
winget install --id UB-Mannheim.TesseractOCR --exact --accept-source-agreements --accept-package-agreements
if errorlevel 1 (
    echo.
    echo The package-manager installation did not complete.
    echo Opening the UB Mannheim installer page as a manual alternative.
    start "" "https://github.com/UB-Mannheim/tesseract/wiki"
    pause
    exit /b 1
)

echo.
echo Tesseract installation command completed.
echo Restart MoleculeTrace, then check the OCR status in Document Intelligence.
echo If the English language is missing, rerun the Tesseract installer and add English language data.
pause
exit /b 0
