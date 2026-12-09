# MoleculeTrace 1.0.0 — Release readiness

## Scope

This release is a general document-ingestion, OCR, manual-review, and export workbench. It intentionally excludes automated chemical procedure extraction, molecular analysis, toxicity prediction, model training, and experimental instructions.

## Automated validation

All GitHub Actions checks passed for release code commit 098d7897092f9e3ed8109c7f0ce6bf80328c3366:

- Linux Python 3.12 regression suite: **73/73 passed**.
- Windows 11 Python 3.12 regression suite: **73/73 passed**.
- Dependency vulnerability audit: **passed**.
- CodeQL security analysis: **passed**.
- Loader safety and benchmark unit tests: **29/29 passed**.
- Randomized loader-only PDF benchmark: **20/20 papers passed**.
- Readable-page coverage in the benchmark: **100%**.
- Source-page anchors and repeated-ingestion consistency: **passed**.
- Publisher URL allowlist and redirect validation tests: **passed**.
- Generic PDF, CSV, and JSON export tests: **passed**.
- Four-workspace Streamlit AppTest and session-isolation tests: **passed**.

GitHub Actions runs:
- Regression and ingestion benchmark: https://github.com/imy096/MoleculeTrace/actions/runs/48297032050
- CodeQL: https://github.com/imy096/MoleculeTrace/actions/runs/48297031863

The loader-only benchmark measures file retrieval, parsing, readable-page coverage, source-page anchors, and repeatability. It does not establish the accuracy of scientific interpretation or the correctness of document contents.

## Live deployment

The configured Streamlit Community Cloud app is:

https://imy096-moleculetrace-app-yj7fez.streamlit.app/

The deployment uses repository imy096/MoleculeTrace, branch main, and app.py. Main-branch changes trigger the hosted rebuild. The live app must be checked after the release commit is merged; this readiness document does not claim that post-merge deployment has already completed.

Post-merge checks:
1. Confirm the app starts and all four workspaces render.
2. Upload a small non-sensitive PDF, DOCX, and XLSX.
3. Verify OCR when Tesseract language data is available.
4. Add a review correction and note.
5. Download and open PDF, CSV, and JSON exports.
6. Check two independent browser sessions for separation.
7. Review hosted logs for startup errors.

## Data handling boundary

The application has no researcher accounts or persistent private database. A public anonymous deployment is not approved for confidential, unpublished, personal, regulated, or access-restricted documents. Session-scoped state is not equivalent to a hardened multi-tenant security boundary.

## Release decision

The source code has passed automated CI. Final hosted acceptance depends on the post-merge Streamlit smoke checks above. Do not describe the live deployment as verified until those checks have actually been completed.
