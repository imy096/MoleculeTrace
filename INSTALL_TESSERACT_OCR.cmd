@echo off
setlocal
title MoleculeTrace - Install and verify Tesseract OCR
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
    echo Include English (eng) and, if needed, French (fra), German (deu), Spanish (spa), or Arabic (ara).
    echo MoleculeTrace checks the standard Tesseract installation path automatically.
    pause
    goto verify
)

echo Installing Tesseract OCR from the UB Mannheim Windows package...
winget install --id UB-Mannheim.TesseractOCR --exact --accept-source-agreements --accept-package-agreements
if errorlevel 1 (
    echo.
    echo The package-manager installation did not complete.
    echo Opening the UB Mannheim installer page as a manual alternative.
    start "" "https://github.com/UB-Mannheim/tesseract/wiki"
    pause
    goto verify
)

echo.
echo Tesseract installation command completed.
echo Restart MoleculeTrace, then check the OCR status in Document Intelligence.
echo If the English language is missing, rerun the Tesseract installer and add English language data.
goto verify

:verify
set "TESSERACT_EXE="
for %%P in ("%ProgramFiles%\Tesseract-OCR\tesseract.exe" "%ProgramFiles(x86)%\Tesseract-OCR\tesseract.exe" "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe") do if exist "%%~P" set "TESSERACT_EXE=%%~P"
if not defined TESSERACT_EXE (
    for /f "delims=" %%P in ('where tesseract 2^>nul') do if not defined TESSERACT_EXE set "TESSERACT_EXE=%%P"
)
if not defined TESSERACT_EXE (
    echo.
    echo Tesseract was not found in the standard installation paths or PATH.
    echo Complete the installer manually, then reopen this command file.
    pause
    exit /b 0
)
echo.
echo Detected Tesseract:
"%TESSERACT_EXE%" --version
echo.
echo Installed language data:
"%TESSERACT_EXE%" --list-langs
echo.
"%TESSERACT_EXE%" --list-langs | findstr /x /c:"eng" >nul
if errorlevel 1 (
    echo WARNING: English language data (eng) is missing. OCR will not be ready for English documents.
) else (
    echo English OCR language data is available.
)
echo Optional language data: fra, deu, spa, ara.
echo Restart MoleculeTrace and check OCR status in Document Intelligence.
pause
exit /b 0
