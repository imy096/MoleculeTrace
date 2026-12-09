# MoleculeTrace 0.9.12 — Release readiness

## Release scope
- Application version: 0.9.12
- Runtime: Python 3.12, 64-bit
- Distribution: Windows source bundle with scripted installer; not a standalone executable
- Entry point: app.py
- Included workspaces: Workspace, Molecular Analyzer, Document Intelligence, Reports & Export, About & Methods
- Predictive toxicity modelling, harmful-substance ranking, and related model-training interfaces are excluded from the application interface and release archive.

## Required automated checks
1. Python 3.12 safe workbench regression suite.
2. Windows 10/11 x64 installation and safe regression suite.
3. Streamlit startup and HTTP 200 health check.
4. Release archive build, manifest consistency, excluded-module check, and SHA-256 verification.
5. CodeQL analysis.

These checks must pass on the exact release commit. Earlier 0.9.11 results do not substitute for 0.9.12 checks.

## Manual owner acceptance
- Open the local Windows app and visit all five included workspaces.
- Test a non-confidential PDF or DOCX and inspect source locations and extraction warnings.
- Test OCR with a non-sensitive scanned page and relevant language data.
- Generate document PDF, CSV, and JSON exports.
- Verify separate browser sessions do not show each other's working document.
- Confirm that no excluded modelling or toxicity-prediction page is present in the app.
- If Streamlit Community Cloud is used, verify its deployed commit and repeat the smoke tests.

## Privacy and scientific limitations
The public app is anonymous and session-scoped. Uploaded files are processed on the hosting server. Do not upload confidential, unpublished, personal, regulated, or access-restricted material to the public demonstration. Document extraction produces candidates and requires human verification. RDKit descriptors are calculated descriptors, not safety or efficacy conclusions.

## Release gate
Publish v0.9.12 only after the automated checks pass on the exact tag commit, the Windows package and checksums are generated and verified, and the owner completes manual Windows and hosted-app acceptance. The release is a research-document workbench, not a scientifically validated prediction system.
