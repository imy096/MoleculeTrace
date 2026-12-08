# MoleculeTrace 0.9.3 — Validation Report

## 1. Release scope

MoleculeTrace 0.9.3 applies the approved person-free watercolor-and-ink visual identity across the Streamlit workspaces. The visual system includes:
- Cream paper surfaces with soft blue, orange, green and lavender watercolor washes.
- A hand-drawn flask-and-molecule brand mark; no hexagonal lettermark.
- A laboratory still-life banner containing a laptop, books, plants, flask and molecular sketch; no person or character.
- Coordinated sidebar navigation and working header shortcuts for molecular analysis, toxicity prediction, literature/document intelligence and model evaluation.
- Restyled forms, buttons, metrics, tables, expanders, alerts and molecular images.
- A real RDKit quick-reference depiction in the molecular workspace.
- Explicit literature and toxicity status messages that do not fabricate records or imply a toxicity model exists before training.

The redesign retains the 0.9.2 scientific workflows:
- RDKit SMILES parsing, canonicalization, descriptors, QED and 2D depiction.
- Scientific document ingestion, OCR status, experimental-procedure extraction, human review and evidence exports.
- Endpoint-specific binary toxicity dataset curation and model training.
- Scaffold/random splitting, held-out evaluation, conformal diagnostics, single/batch prediction and independent external validation.
- Source-attributed user-supplied SMARTS alert screening and PDF/JSON/CSV reporting.

## 2. Software validation completed

- Python AST syntax validation: **38 Python files passed**.
- Automated regression suite: **129 tests passed, 0 failures, 0 errors**.
- UI navigation smoke checks with a lightweight Streamlit stub: **8 navigation destinations passed**, covering Workspace, Molecular Analysis, Document Intelligence, Toxicity Prediction, Model Evaluation, Datasets, Reports & Export, and About & Methods.
- Brand SVG parsed successfully.
- Approved no-character watercolor banner asset exists and is embedded locally in the app.
- RDKit aspirin reference depiction generated successfully for the static preview and the application reference panel.
- The current user guide PDF was regenerated from the 0.9.3 README.

## 3. Development environment limitation

Streamlit is not installed in the available development container. The application was therefore not launched as a live Streamlit server in a browser here. The UI checks exercised page rendering paths using a lightweight stub; this is useful regression coverage but is not a substitute for a real browser session. The target Windows computer must complete live acceptance.

## 4. Scientific validation status

This release changes the interface, not the scientific validity of the underlying methods. No real endpoint-specific experimental dataset was supplied for this UI release, so no new toxicity-model performance, scientific validation, calibration assessment, regulatory applicability or real-world predictive accuracy is asserted. The application still requires researcher-supplied endpoint-specific labels and human review.

## 5. Target-Windows acceptance checklist

1. Extract the release ZIP into a new folder separate from previous versions.
2. Run `INSTALL_MOLECULETRACE.cmd`; confirm dependencies install and all regression tests pass.
3. Run `RUN_MOLECULETRACE.cmd`; confirm the application opens at `http://localhost:8501`.
4. Check the person-free banner, logo, watercolor colors, sidebar and header navigation.
5. Test SMILES analysis, RDKit structure display, descriptors and JSON/PNG downloads.
6. Test document upload, extraction, review/editing and PDF/CSV/JSON exports.
7. Test toxicity dataset curation, model training, internal evaluation, single/batch prediction, external validation and SMARTS screening using appropriate research data.
8. Confirm reports download and open correctly.

## 6. Release decision

MoleculeTrace 0.9.3 passes its 129-test software regression suite, source syntax checks and stubbed navigation smoke checks. It is ready for installation and live-browser acceptance on the target Windows computer. It is not certified as scientifically validated, regulatory QSAR software or a production toxicology assessment system.
