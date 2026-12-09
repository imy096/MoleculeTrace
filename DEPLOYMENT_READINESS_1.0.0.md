# MoleculeTrace 1.0.0 — Release readiness

## Scope

This release is a general document-ingestion, OCR, manual-review, and export workbench. It intentionally excludes automated chemical procedure extraction, molecular analysis, toxicity prediction, model training, and experimental instructions.

## Automated checks

The release candidate is subject to:
- Python 3.12 compilation.
- Unit tests for document ingestion and file-safety limits.
- Streamlit navigation and session-isolation tests.
- PDF, CSV, and JSON export tests.
- Dependency consistency checks.
- pip-audit dependency vulnerability checks.
- CodeQL security analysis.
- A randomized loader-only PDF benchmark for parsing, page anchors, readable-page coverage, and repeatability.

Results must be read from GitHub Actions for the exact release commit. Earlier branch results do not automatically apply.

## Operational acceptance still required

The repository owner must complete the Streamlit deployment and verify:
1. The hosted app starts without import errors.
2. All four workspaces render.
3. PDF, DOCX, and XLSX ingestion works in a real browser.
4. OCR works when Tesseract is available.
5. PDF, CSV, and JSON downloads open correctly.
6. Two independent browser sessions do not display each other's session data.
7. Hosted logs do not reveal document content or exception details.

Until those checks are completed, the hosted deployment status remains **not verified**.

## Data handling boundary

The application has no researcher accounts or persistent private database. A public anonymous deployment is not approved for confidential, unpublished, personal, regulated, or access-restricted documents. Session-scoped state is not equivalent to a hardened multi-tenant security boundary.

## Release decision

Automated CI passing is necessary but not sufficient for a production release. Do not claim that the hosted app is deployed or operationally accepted until the owner completes the live acceptance checks.
