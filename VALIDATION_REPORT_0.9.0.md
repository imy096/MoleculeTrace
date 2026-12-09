# MoleculeTrace 0.9.0 — Validation Report

## Software checks completed

- Python compilation: passed (`python -m compileall -q app.py diagnostics.py engine test_toxicity.py`).
- Automated regression suite: **125 tests passed, 0 failed**. Full output is in `TEST_RESULTS_0.9.0.txt`.
- Toxicity module tests: CSV header/column selection, dataset cleaning, invalid SMILES, conflicting duplicate exclusion, disjoint scaffold train/calibration/test partitions, Random Forest training, class-conditional split-conformal calibration and prediction sets, prediction, batch invalid-row handling, source-attributed SMARTS matching, toxicity endpoint evidence provenance, and PDF report generation.
- UI import smoke test: passed with a lightweight Streamlit stub.
- UI workflow smoke test: passed for CSV upload, column selection, dataset curation, three-way scaffold train/calibration/test splitting, conformal evaluation, PDF/JSON report generation path, single prediction, batch prediction and source-attributed SMARTS screening. This checks the application flow with a Streamlit stub but is not a substitute for running the actual Streamlit server.
- Toxicity PDF report: generated and parsed successfully; expected report sections were verified.

## Development-container environment

- Python: 3.13.5
- RDKit: 2025.9.4
- scikit-learn: 1.8.0
- ReportLab: 4.4.9
- Tesseract OCR: 5.5.0
- Streamlit: not installed in this development container. A package installation attempt could not reach PyPI because DNS/network access was unavailable. Therefore, the actual Streamlit server was not launched here.

`pip check` in the shared development container reports an unrelated pre-existing conflict: the separately installed `moviepy` package requires Pillow below 12, while the shared environment has Pillow 12.3.0. `moviepy` is not a MoleculeTrace dependency and is not present in the original bundled Windows environment. A clean release virtual environment should be checked with `pip check` during target-Windows installation.

The Windows release requirements pin the existing application dependencies and add `scikit-learn>=1.8,<2.0`. The installer creates or reuses a compatible Windows virtual environment, installs requirements, compiles the application, runs all tests and checks dependency consistency.

## Scientific validation not performed

No real, endpoint-specific experimental dataset was supplied with this development task. The synthetic labels in `test_toxicity.py` are software fixtures only and are not scientific evidence. No toxicity model performance claim, real-world predictive accuracy, external validation, calibration assessment or regulatory applicability is asserted. The app links to a public CC BY 4.0 Ames mutagenicity dataset as an optional starting benchmark; the dataset itself is not bundled in this release.

## Target-platform acceptance still required

- Run `INSTALL_MOLECULETRACE.cmd` on the target Windows computer and confirm dependency installation, all 125 tests and `pip check`.
- Run `RUN_MOLECULETRACE.cmd` and verify the four tabs, document upload, toxicity CSV upload, model training, prediction and report downloads in the actual browser.
- If using scanned documents, verify Tesseract and the needed language packs on the target machine.
- Before scientific use, validate extraction quality and train/evaluate models with a well-documented, endpoint-consistent dataset, preferably including independent external validation.

## Release decision

The code and automated software tests pass in the available development environment. The release is ready for Windows installation testing, but it is **not certified as scientifically validated or production-regulatory software**.
