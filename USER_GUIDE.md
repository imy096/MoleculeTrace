# MoleculeTrace 0.10.1 — User Guide

## Download and source code

- **Project source code:** https://github.com/imy096/MoleculeTrace
- **Windows source bundle:** download the ZIP from the project's README. The bundle includes the Windows installer and launcher.
- **Automated Windows build and test workflow:** https://github.com/imy096/MoleculeTrace/actions/workflows/windows-acceptance.yml

This is a source distribution with a scripted installer, not a standalone `.exe` application. The first installation downloads the required Python packages from PyPI.

## 1. System requirements

- Windows 10 or Windows 11, 64-bit.
- Python 3.12, 64-bit, recommended as the validated baseline. Python 3.14 is also covered by Windows CI. The installer can detect Python 3.11–3.15 when compatible dependency wheels are available.
- Internet access during first installation, so the installer can download dependencies.
- Tesseract OCR is optional. It is needed for OCR on scanned or image-only documents.

If Python is not installed, install 64-bit Python from https://www.python.org/downloads/windows/. Restart the terminal after installation if Python was added to PATH.

## 2. Install on Windows

1. Download the Windows ZIP from the README download link.
2. Extract the ZIP to a normal folder, for example `C:\MoleculeTrace-0.10.1`. Do not run the installer from inside the ZIP preview.
3. Open the extracted folder.
4. Double-click `INSTALL_MOLECULETRACE.cmd`.
5. Wait while the installer creates a virtual environment, installs dependencies, compiles the application, runs the regression tests, and checks dependency consistency.
6. When the installer reports that installation completed successfully, double-click `RUN_MOLECULETRACE.cmd`.
7. Open http://localhost:8501 in your web browser.

Keep the command window open while using MoleculeTrace. To stop the local application, return to that window and press Ctrl+C.

The installer does not require administrator privileges in a normal user-writable folder.

## 3. Optional OCR support

For scanned PDFs or image-only documents:

1. Run `INSTALL_TESSERACT_OCR.cmd`.
2. Install the Tesseract language data required by your documents.
3. Restart MoleculeTrace.

OCR quality depends on scan quality, language data, page layout, and recognition settings. Always compare extracted text with the original document.

## 4. Main workspaces

- **Workspace:** starting page and navigation.
- **Molecular Analyzer:** parse researcher-supplied SMILES, view a 2D depiction, inspect calculated descriptors, and export a JSON record.
- **Molecular Learning Lab:** explore the curated educational molecule library with SMILES/InChI validation, 2D/3D views, atom/bond tables, functional-group screens, calculated descriptors, and JSON export.
- **Document Intelligence:** ingest supported scientific documents, extract text and source locations, run OCR when configured, identify candidate procedures and evidence quotations, and review the extracted material.
- **Reports & Export:** create PDF reports, CSV evidence registers, and JSON session exports.
- **About & Methods:** review methods, scope, and limitations.

## 5. Important scientific limitations

Calculated descriptors and illustrative 3D conformers are not experimental measurements. A valid SMILES or InChI does not establish safety, toxicity, efficacy, or regulatory status. Extracted procedures and quotations are candidates for human review; verify important information against the original source.

MoleculeTrace 0.10.1 is limited to molecular structure inspection, educational molecule exploration, and scientific document intelligence. Predictive toxicity modelling and harmful-substance ranking are not included in this distribution.

## 6. Privacy and document handling

A local Windows installation processes documents on the user's computer. Store source documents and exported reports securely.

If using a separately hosted public demonstration, uploaded documents are processed on the hosting server. Do not upload confidential, unpublished, personal, regulated, or access-restricted documents to a public hosted instance. Download important outputs before closing the browser; session results may be temporary.

## 7. Troubleshooting

### The installer cannot find Python

Install 64-bit Python 3.12, restart Windows Terminal or PowerShell, and run `INSTALL_MOLECULETRACE.cmd` again. Python 3.14 is also covered by Windows acceptance testing. Avoid relying on the Python Launcher alone; the installer checks direct Python executables and PATH entries as well.

### Dependency installation fails

Check the internet connection and confirm that the computer can access `pypi.org` and `files.pythonhosted.org`. Then rerun `INSTALL_MOLECULETRACE.cmd`.

### The application does not start

Run `DIAGNOSTICS.cmd` from the extracted project folder and keep the output. Check that the installation finished successfully and that port 8501 is not already occupied by another application.

### OCR is unavailable

Install Tesseract using `INSTALL_TESSERACT_OCR.cmd`, then install the appropriate language data and restart MoleculeTrace.

## 8. Source code and build process

The complete source code, dependency manifest, installer scripts, tests, and build scripts are in the public GitHub repository:

https://github.com/imy096/MoleculeTrace

The Windows acceptance workflow runs on GitHub-hosted Windows machines. It installs the application, starts Streamlit and checks its health endpoint, builds the source package, generates a release manifest and SHA-256 checksums, and verifies the package.

To run the project from source, use Python 3.12 in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/run_safe_tests.py
python -m streamlit run app.py
```

The automated build workflow is available at:
https://github.com/imy096/MoleculeTrace/actions/workflows/windows-acceptance.yml

## 9. Version

This guide describes MoleculeTrace 0.10.1. Check `VERSION.txt` in the repository to confirm the source version.
