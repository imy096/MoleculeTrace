# MoleculeTrace 1.0.0 — Automated test results

**Validated release code commit:** 098d7897092f9e3ed8109c7f0ce6bf80328c3366

| Check | Result |
|---|---:|
| Linux Python 3.12 regression suite | 73/73 passed |
| Windows 11 Python 3.12 regression suite | 73/73 passed |
| Dependency vulnerability audit | Passed |
| CodeQL security analysis | Passed |
| Loader safety and benchmark unit tests | 29/29 passed |
| Randomized public PDF ingestion benchmark | 20/20 passed |
| Readable-page coverage | 100% |
| Source-page anchors | Passed |
| Repeated-ingestion consistency | Passed |
| Publisher URL allowlist and redirect checks | Passed |

## What the checks cover

- File ingestion across supported formats.
- PDF page extraction and two-column reading order.
- OCR configuration validation and OCR fallback behaviour.
- Upload-size, archive-path, archive-size, page-count, image-pixel, and spreadsheet bounds.
- Streamlit workspace navigation and session-state separation.
- Source-hash, reviewer-note, original-text, and export metadata handling.
- PDF, CSV, and JSON report generation.
- Exact-host HTTPS allowlisting and redirect validation for the CI-only public-PDF benchmark.
- Python dependency consistency and known-vulnerability audit.
- Static security analysis with CodeQL.

## Scope limitation

The public PDF benchmark measures document retrieval, parsing, text availability, source anchors, and repeatability. Passing software tests does not prove that every document is extracted perfectly, that OCR is error-free, or that scientific content is true. Important quotations must be checked against the original file.

## Live deployment

The post-merge Streamlit smoke test remains pending. The hosted anonymous app must not be used for confidential or regulated documents.
