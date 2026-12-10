# MoleculeTrace 0.11.0

MoleculeTrace is a local-first research workbench for **molecular toxicology evidence extraction and endpoint-specific QSAR research**. It combines RDKit structure processing, scientific-document ingestion, source-linked toxicity evidence extraction, binary classification, quantitative endpoint regression, dataset provenance audits, external validation, and reproducible project archives.

The Toxicology AI workspace does not bundle a universal pre-trained model or fabricated experimental labels. Researchers provide endpoint-specific experimental data, define the assay context, train and evaluate a model, and retain source and validation information with the results.

## Included workspaces

### Molecular Analyzer
- Parse and canonicalize researcher-supplied SMILES using RDKit.
- Display a 2D structure depiction.
- Calculate formula, molecular weight, calculated LogP, TPSA, hydrogen-bond donors/acceptors, rotatable bonds, ring counts, Fraction Csp3, formal charge, heavy-atom count, and QED.
- Export a molecular analysis record as JSON.

Descriptors are calculated properties or heuristics. They do not establish safety, toxicity, efficacy, exposure, or regulatory status.

### Molecular Learning Lab
- Explore a curated library of water, acetic acid, glycine, alanine, lactic acid, citric acid, and glucose.
- Validate SMILES and InChI syntax with RDKit. Detailed analysis and 3D rendering are restricted to the curated educational examples.
- View a 2D depiction and interactive 3D conformer generated with RDKit ETKDGv3 and UFF optimisation when available.
- Inspect atom and bond records, bond distances, functional-group pattern counts, and calculated molecular descriptors.
- Export a complete educational molecule record as JSON.

The 3D conformer is an illustrative computed geometry, not an experimental structure. Calculated descriptors are not experimental measurements or safety assessments. Valid identifiers outside the curated library are syntax-checked only and are not rendered or analysed in this lab.

### Toxicology AI
- Extract candidate toxicity endpoint and keyword mentions from uploaded scientific documents, retaining source quotations and page locations.
- Link a candidate chemical name only when it matches the project's curated alias dictionary in the same sentence as the toxicity-related mention. This is not comprehensive chemical named-entity recognition or verified compound-to-assay linkage.
- Audit researcher-supplied endpoint datasets for invalid structures, duplicate compounds, conflicting labels, study overlap, assay metadata, source traceability, and mixed units.
- Train endpoint-specific binary QSAR classifiers using Morgan fingerprints and selected RDKit descriptors, with Random Forest, Extra Trees, Logistic Regression, SVM, HistGradientBoosting, and Gradient Boosting model families.
- Train endpoint-specific quantitative QSAR regressors using six regression model families, held-out evaluation, and conformal intervals where sample size permits.
- Use scaffold, similarity-cluster, or study-grouped validation where supported. Compare against baselines and run independent external validation.
- Review source-attributed SMARTS alerts supplied by the researcher. No unvalidated built-in toxicophore list is presented as authoritative.
- Export evaluation reports, prediction CSVs, and reproducible `.mtproject` / `.mtregproject` archives. Project archives contain curated CSV and JSON settings, not executable model objects. Restoring an archive retrains the model.

A QSAR estimate is specific to its endpoint, assay, training data, and applicability domain. It is not a universal toxicity score, safety determination, or regulatory classification.

### Document Intelligence
Upload scientific papers, patents, supplementary files, or structured documents. Supported formats include PDF, DOCX, TXT, Markdown, HTML, XML, RTF, CSV/TSV, XLSX, PPTX, JSON, ODT/ODS/ODP, common image formats, and bounded ZIP archives containing supported files.

The workflow extracts text and available page, slide, sheet, row, paragraph, or segment locations. It uses Tesseract OCR for scanned or image-only pages when the required language data is installed. It identifies candidate experimental procedures, chemical mentions, quantities, conditions, work-up, and purification details. It also extracts toxicity-related endpoint and keyword mentions with same-sentence candidate chemical names where the curated alias dictionary recognizes them. Source quotations and locations are presented for human review. Candidate text edits, reviewer notes, and review-status tracking are available, and extraction diagnostics are preserved in a session export.

Extraction is a candidate-finding aid. It can miss or misread tables, diagrams, spectra, handwriting, and complex layouts. Check every important statement against the original source.

### Reports & Export
Generate document-review outputs:
- PDF report with configurable detail and evidence quotations.
- CSV source-linked evidence register.
- JSON document-review session.

### Workspace and About
Use the illustrated navigation, session-level workspace, method notes, and documented limitations.

## Quick start — Windows 10/11

Requirements: 64-bit Windows 10 or Windows 11; Python 3.12 (recommended and CI-validated), 64-bit, internet access during initial dependency installation, and optional Tesseract OCR for scanned documents.

1. Download and extract the Windows source ZIP.
2. Run `INSTALL_MOLECULETRACE.cmd`.
3. Wait for dependency installation, compilation, the included safe regression suite, and dependency checks.
4. Run `RUN_MOLECULETRACE.cmd`.
5. Open `http://localhost:8501`.
6. For scanned documents, run `INSTALL_TESSERACT_OCR.cmd` and install the required language data.

The Windows package is a source bundle with a scripted installer, not a standalone executable.

## Run locally from source

~~~powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python scripts/run_safe_tests.py
python -m streamlit run app.py
~~~

For Linux/macOS, create and activate a Python 3.12 virtual environment, install `requirements.txt` and the system Tesseract packages from `packages.txt`, then run `python scripts/run_safe_tests.py` and `streamlit run app.py`.

## Privacy and session model

The public demonstration does not require researcher accounts. Uploaded files are processed by the hosting server. Working results and extraction cache are scoped to the active Streamlit session and may disappear when a session disconnects, the app restarts, or the hosting service sleeps. Download important outputs before leaving.

Do not upload confidential, unpublished, personal, regulated, or access-restricted material to a public hosted instance. Use a locally managed installation for sensitive work. Session isolation is not a substitute for a hardened confidential multi-tenant data service.

## Scientific scope and limitations

RDKit parsing and canonicalization do not provide complete salt, tautomer, protonation-state, or stereochemical standardization. QED is a heuristic drug-likeness measure, not a prediction of efficacy or safety. Document extraction proposes candidates and source-linked matches. It does not independently verify scientific meaning or experimental validity. Source locations depend on the input format. OCR quality depends on scan quality, language data, layout, and Tesseract configuration.

MoleculeTrace provides endpoint-specific QSAR research estimates only when a researcher supplies experimental data. It does not bundle a universal pre-trained toxicity model, establish safety or regulatory status, or replace experimental testing and expert toxicological review.

## Testing

Run the complete molecular, toxicology, modelling, document, and release regression suite:

~~~powershell
python scripts/run_safe_tests.py
~~~

The suite covers the Toxicology AI workspace, binary and quantitative QSAR engines, grouped model selection, research dataset audits, project archive integrity, source-linked toxicity extraction, document ingestion, reporting, session handling, navigation, and release configuration.

## Release and deployment

- Entry point: `app.py`
- Runtime: Python 3.12
- Dependencies: `requirements.txt`
- Linux OCR dependencies: `packages.txt`
- Windows installer: `INSTALL_MOLECULETRACE.cmd` / `INSTALL_MOLECULETRACE.ps1`
- Launcher: `RUN_MOLECULETRACE.cmd`
- Release manifest: `RELEASE_MANIFEST.json`
- Checksums: `SHA256SUMS.txt`

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md), [TOXICITY_MODELING_GUIDE.md](TOXICITY_MODELING_GUIDE.md), and [DEPLOYMENT_READINESS_0.11.0.md](DEPLOYMENT_READINESS_0.11.0.md).

## License and research use

Consult the repository license and the licenses of all third-party dependencies and OCR language packs before redistribution. Researchers remain responsible for document copyright, dataset rights, and local data-protection requirements.
