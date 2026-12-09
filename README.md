# MoleculeTrace 1.0.0

**MoleculeTrace is a source-oriented scientific document workbench.** It helps users ingest supported documents, extract readable text with available source locations, review segments, record corrections and notes, and export a traceable record.

This release is intentionally limited to general document management. It does not provide chemical procedure extraction, experimental instructions, molecular analysis, toxicity prediction, model training, or scientific conclusions.

## What it does

- Reads PDF, DOCX, TXT, Markdown, HTML, XML, RTF, CSV, TSV, XLSX, PPTX, JSON, ODT, ODS, ODP, common image formats, and bounded ZIP archives containing supported files.
- Extracts page-, slide-, sheet-, row-, paragraph-, or segment-level text locations where available.
- Uses Tesseract OCR for scanned or image-heavy pages when Tesseract and the selected language data are installed.
- Provides text search, original-text inspection, optional reviewer corrections, review status, and reviewer notes.
- Exports a PDF review report, CSV segment register, and JSON session record.
- Preserves original extracted text separately from reviewer corrections.
- Records the SHA-256 digest of the uploaded source file in every export.

## Quick start on Windows

Use 64-bit **Python 3.12**.

1. Download or clone this repository.
2. Run \`INSTALL_MOLECULETRACE.cmd\`.
3. Wait for dependency installation, compilation, and tests to finish.
4. Run \`RUN_MOLECULETRACE.cmd\`.
5. Open the local address shown in the terminal, normally \`http://localhost:8501\`.
6. Optional: install Tesseract OCR with \`INSTALL_TESSERACT_OCR.cmd\` for scanned documents.

The installer creates a local virtual environment. Keep the terminal window open while using the application. Press Ctrl+C in that window to stop it.

## Public deployment

The application can be deployed to Streamlit Community Cloud after the repository owner connects the repository. See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).

Researchers do not need to create accounts to open a public deployment. The owner must complete the one-time deployment setup.

## Typical workflow

1. Open **Document Intelligence**.
2. Select installed OCR languages if scanned pages need to be read.
3. Upload a supported document (maximum 50 MB).
4. Inspect the extracted text segments and their source locations.
5. Search for relevant passages.
6. Optionally add a correction, reviewer note, or review status to a segment.
7. Open **Reports & Export** and download the PDF, CSV, and JSON records.
8. Keep the exports with the original source file.

## Privacy and session handling

The application does not require researcher accounts and does not configure a persistent user database or project archive. Uploaded files are processed in the application environment. Document parsing cache and working review state are scoped to the active Streamlit session.

In a hosted deployment, uploaded files are sent to and processed on the hosting server. Session data may disappear when the browser session disconnects, the application restarts, or the hosting service sleeps. Download important exports before leaving.

**Do not upload confidential, unpublished, personal, regulated, export-controlled, or access-restricted material to a public anonymous deployment.** Use a properly managed institutional environment for sensitive documents. Local execution does not itself replace device encryption, access control, backups, or institutional security requirements.

## Extraction and review limitations

- PDF and office-document layouts can be complex. Text order, tables, figures, handwriting, and embedded images may not be fully represented.
- OCR can misread characters, symbols, numbers, and formatting. Quality depends on scan resolution, language data, and page condition.
- A source location helps a reviewer return to a passage; it does not prove that the extracted text is correct.
- Reviewer corrections are stored separately and do not overwrite the original extracted text.
- PDF exports apply size safeguards and may omit later segments from very large documents. JSON and CSV exports retain the full extracted text available to the application.
- MoleculeTrace does not summarize or interpret the scientific meaning of a document and does not validate claims, methods, or results.

## Supported formats

PDF, DOCX, TXT, MD, HTML, HTM, XML, RTF, CSV, TSV, XLSX, PPTX, JSON, PNG, JPG, JPEG, TIF, TIFF, BMP, WEBP, ODT, ODS, ODP, and ZIP.

Some formats may provide less complete source-location metadata than PDF. ZIP archives are subject to archive-entry and uncompressed-size limits.

## Development and tests

Use Python 3.12:

\`\`\`powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s . -p "test_*.py" -v
python -m pip install pip-audit
python -m pip_audit -r requirements.txt
\`\`\`

The GitHub Actions workflow runs compilation, regression tests, dependency consistency checks, and a randomized loader-only PDF-ingestion benchmark. The benchmark measures file retrieval, parsing, page anchors, readable-page coverage, and repeatability; it does not establish the accuracy of scientific interpretation.

## Project structure

- \`app.py\` — Streamlit application.
- \`engine/extraction/document_loader.py\` — format-aware document ingestion and OCR.
- \`engine/reports/document_report.py\` — PDF, CSV, and JSON exports.
- \`engine/ui_errors.py\` — privacy-conscious user-facing error handling.
- \`assets/\` — visual assets and bundled fonts.
- \`scripts/document_ingestion_benchmark.py\` — loader-only benchmark.
- \`.github/workflows/\` — automated tests and CodeQL.

## License

No software license is currently included. Public visibility on GitHub does not automatically grant permission to reuse or redistribute the source code. The repository owner should add an appropriate license before advertising the project as open source.
