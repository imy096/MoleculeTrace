# MoleculeTrace 0.8.0 — Validation Report

## Scope

This report records software checks performed against the uploaded MoleculeTrace source archive and the 0.8.0 working copy.

## Source archive audit

- Correct project archive received: `MoleculeTrace_Synthesis_Prototype_v0.1(1).zip`
- Archive entries: 17,027
- Files: 15,288
- Duplicate archive paths: 0
- Unsafe absolute or parent-traversal paths: 0
- The archive included a large, machine-specific `.venv` (Python 3.14.3) and historical backups. These are excluded from the clean release package; the installer recreates/reuses a local environment.
- The supplied Windows environment metadata listed Streamlit 1.67.0, PyMuPDF 2.1, RDKit 2026.9.2, python-docx 1.2.0, python-pptx 1.0.2, openpyxl 3.1.5, ReportLab 5.1.0, and Pillow 13.0.0. These direct runtime versions are pinned in `requirements.txt`.
- The archive did not contain the original independent 52-page source PDF. Previously generated MoleculeTrace report files were discoverable, but they are not substitutes for the original publication.

## Existing baseline

- Application version: 0.7.1
- Procedure extraction engine: 0.6.1
- Existing regression suite: 61 tests passed before the 0.8.0 changes.

## 0.8.0 changes tested

- Tesseract executable discovery and OCR readiness diagnostics.
- Graceful warnings when Tesseract or requested language data is unavailable.
- TSV row ingestion and source row locations.
- MoleculeTrace session JSON restoration, including reviewed text and review status.
- PDF report preservation of both human-reviewed text and original machine-extracted text.
- CSV evidence register review metadata.
- Chemistry analyzer tests without import-time file creation.
- Application version regression check.

## Automated results

- Python compilation: passed.
- `pytest -q`: **76 passed** after 0.8.0 code and test additions.
- `unittest discover`: **76 tests passed** after converting the legacy extraction smoke script into a unit test.
- OCR status function was exercised against the available development environment's Tesseract 5.5.0 with English language data.
- An image-only PDF integration test successfully recovered `SCANNED SYNTHESIS PROCEDURE` through Tesseract OCR.
- The test suite includes a mocked image-only PDF case to verify that missing Tesseract produces a clear warning instead of repeated OCR execution errors.

## Not yet verified

- The Streamlit application was not launched in a Windows desktop session from this environment.
- The Windows PowerShell installer was authored but not executed on the user's PC.
- Tesseract installation through `winget` was not executed on the user's PC.
- The original 52-page source PDF was not included in the source ZIP and was not available among the retrieved files. Therefore the 0.8.0 release has not been independently benchmarked against the original publication.
- No universal chemical NER, reaction-scheme image interpretation, or spectral interpretation is claimed.

## Interpretation

The automated tests verify software behavior against the included regression fixtures. They do not establish a scientific extraction-accuracy percentage, correctness of every chemical identity, reaction safety, experimental success, or reproducibility.

The final Windows acceptance test still requires running the installer and application on the target computer and processing the original source PDF with OCR enabled.
