# MoleculeTrace 0.10.1 — Release readiness

## Release status

- Version: 0.10.1
- Status: release candidate; not yet merged, tagged, or published.
- Base release: 0.10.0.
- Scope: molecular structure inspection, the curated educational molecule lab, scientific-document ingestion, OCR-assisted extraction, source-linked review, and PDF/CSV/JSON exports.
- Excluded scope: predictive toxicity modelling, harmful-substance ranking, and related model-training interfaces.

## Changes in this release candidate

- Python discovery checks explicit installation paths and PATH-discovered Python executables before trying the Python Launcher.
- Python Launcher stderr is captured as a failed probe instead of terminating the PowerShell installer.
- The installer accepts 64-bit Python 3.11–3.15 when compatible dependency wheels are available; Python 3.12 remains the CI-validated baseline.
- The application, installer, Windows launcher, and diagnostics utility read the release version from VERSION.txt.
- Windows acceptance CI runs on Python 3.12 and 3.14.
- Linux hosted OCR dependencies include English, French, German, Spanish, and Arabic language data.
- The Windows Tesseract helper reports its detected version and installed language data.
- The regression suite includes a generated-image OCR integration check; CI is configured to fail if English Tesseract OCR is unavailable.

## Automated release gates

The following checks must pass on the exact pull-request head:

1. Linux Python 3.12 regression suite, compilation, and dependency consistency.
2. Windows 10/11 x64 installer, regression suite, Streamlit health check, and release archive verification on Python 3.12.
3. The same Windows acceptance checks on Python 3.14.
4. CodeQL security analysis.
5. Manifest, archive membership, excluded-module, and SHA-256 verification.

CI results are not considered complete until the workflows have finished successfully on the final pull-request commit.

## Owner-side acceptance

These checks require a real Windows browser session and cannot be certified by repository CI alone:

- Open all six workspaces and verify there are no visible application errors.
- Verify Molecular Analyzer structure parsing, descriptors, depiction, and JSON export.
- Verify the curated educational examples, 2D/3D rendering, tables, and JSON export in Molecular Learning Lab.
- Process a non-confidential PDF and DOCX in Document Intelligence and inspect source locations and extraction diagnostics.
- Verify OCR using the installed language packs; include a scanned sample only if OCR is installed.
- Generate and open PDF, CSV, and JSON exports.
- Open two independent browser sessions and confirm that working documents are session-scoped.
- Run the local diagnostics command and review the reported runtime and OCR status.

## Hosted deployment

The repository contains Streamlit Community Cloud configuration and deployment instructions. Actual deployment requires the repository owner's Streamlit account:

1. Create or update the app from repository imy096/MoleculeTrace, branch main, entry point app.py.
2. Select Python 3.12 for the hosted runtime.
3. Wait for the build and inspect the deployment logs.
4. Verify the deployed commit and repeat the hosted smoke tests with non-sensitive sample files.

No public deployment URL is claimed by this readiness record.

## Privacy and scientific limitations

The public demonstration is anonymous and session-scoped. Uploaded documents are processed by the hosting server. It does not provide researcher accounts, persistent private storage, or a hardened multi-tenant confidentiality guarantee. Do not upload confidential, unpublished, personal, regulated, or access-restricted material to the public hosted instance.

Document extraction produces candidates and source-linked quotations that require human verification. RDKit descriptors are calculated properties, not safety or efficacy conclusions. Educational 3D conformers are illustrative computed geometries, not experimental structures.

## Release decision

Do not publish 0.10.1 until all automated checks pass on the final commit and the owner-side acceptance checklist has been completed. Public deployment must be verified separately in the owner's Streamlit account.
