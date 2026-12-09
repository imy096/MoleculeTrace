# MoleculeTrace Changelog

## 1.0.0 — Document workbench release
- Refocused the application as a general scientific document-ingestion, OCR, manual-review, and export workbench.
- Removed the active molecular-analysis, chemical-procedure, toxicity-prediction, dataset-training, and model-evaluation workflows from the application.
- Replaced procedure-oriented reports with generic source-review PDF, CSV, and JSON exports.
- Preserved original extracted text separately from optional reviewer corrections and notes.
- Added source SHA-256 provenance to every export.
- Reduced runtime dependencies to the document-ingestion, OCR, UI, and report-generation stack.
- Kept session-scoped document parsing cache and bounded file-processing safeguards.
- Added regression tests for navigation, session isolation, exports, source hashes, and the absence of retired workflows.

## Earlier development

Earlier pre-1.0.0 commits are retained in Git history. Their experimental features and validation records are not part of this release.
