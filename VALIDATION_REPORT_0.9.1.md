# MoleculeTrace 0.9.1 — Validation Report

## Software checks completed

- Python compilation: **passed** (`python -m compileall -q app.py diagnostics.py engine test_toxicity.py test_chemistry.py`).
- Automated regression suite: **129 tests passed, 0 failed, 0 errors**. Full verbose output is in `TEST_RESULTS_0.9.1.txt`.
- New molecular-analyzer checks: QED, rotatable bonds, ring counts, aromatic rings, Fraction Csp3, formal charge and SMARTS-highlight image generation.
- New external-validation checks: exact canonical-structure overlap exclusion, binary metric calculation, conformal coverage calculation, similarity summary and CSV export.
- Toxicity workflow tests: CSV parsing/column selection, dataset curation, invalid SMILES handling, conflicting duplicate exclusion, disjoint scaffold partitions, Random Forest training, conformal calibration and prediction sets, single/batch prediction, source-attributed SMARTS matching, toxicity-evidence provenance and PDF report generation.
- Streamlit UI workflow smoke test: **passed with a lightweight Streamlit stub**. The test exercised dataset upload, label mapping, curation, scaffold training, report generation paths, single prediction rendering and an independent external-validation upload/evaluation with 20 synthetic software-test compounds.
- Toxicity-model and independent external-validation PDF reports: generated and parsed successfully by automated tests; expected report sections were verified.

## Development-container environment and limitations

- Python: 3.13.5.
- RDKit: 2025.9.4.
- scikit-learn: 1.8.0.
- ReportLab: 4.4.9.
- PyMuPDF: 1.26.7.
- Pillow: 12.3.0.
- Streamlit: not installed in the development container. The actual Streamlit server was therefore not launched. The UI was exercised with a stub, which checks the Python UI workflow but is not a substitute for a live browser session.
- The shared development environment's `pip check` reports one unrelated pre-existing conflict: `moviepy 2.2.1` requires Pillow below 12, while the shared environment has Pillow 12.3.0. `moviepy` is not a MoleculeTrace dependency. The release installer creates a separate virtual environment and runs `pip check` there.
- The Windows release requirements remain pinned to the versions specified in `requirements.txt`; this shared Linux development environment does not match every pinned release version.

## Scientific validation not performed

No real, endpoint-specific experimental dataset was supplied for this development task. The synthetic labels used by software tests are test fixtures only and are not scientific evidence. No toxicity-model performance claim, real-world predictive accuracy, independent scientific validation, calibration assessment or regulatory applicability is asserted.

The app links to an optional public CC BY 4.0 Ames mutagenicity dataset. It is not bundled and is not a universal toxicity dataset. Researchers must verify the dataset record, licensing, endpoint definitions, assay harmonization and original references before use.

## Target-Windows acceptance still required

1. Extract the release ZIP into a normal folder on the target Windows 10/11 computer.
2. Run `INSTALL_MOLECULETRACE.cmd`; confirm dependency installation, all 129 tests and `pip check` complete successfully.
3. Run `RUN_MOLECULETRACE.cmd`; verify the four tabs and browser rendering.
4. Test a real scientific PDF/DOCX, review/edit/export workflow, toxicity CSV training, single/batch prediction, external validation and SMARTS highlighting.
5. If scanned documents are needed, install Tesseract and the required language packs, then test OCR on representative scans.

## Release decision

MoleculeTrace 0.9.1 passes compilation, automated regression tests and a stubbed end-to-end UI workflow in the available development environment. It is ready for target-Windows installation and live-browser acceptance testing. It is **not certified as scientifically validated, regulatory QSAR software or a production toxicology assessment system**.
