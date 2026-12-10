# MoleculeTrace 0.10.1

## Download and install (Windows)

- **Download MoleculeTrace 0.10.1 (Windows ZIP):** [Download the source bundle](https://github.com/imy096/MoleculeTrace/archive/c5063327f3103a4eacfc7fadfdfef024f90286ee.zip)
- **Installation and user instructions:** [MoleculeTrace 0.10.1 User Guide](USER_GUIDE.md)
- **Full source code:** [GitHub repository](https://github.com/imy096/MoleculeTrace)
- **Automated Windows build and test results:** [GitHub Actions](https://github.com/imy096/MoleculeTrace/actions/workflows/windows-acceptance.yml)

The Windows download is a source bundle with a scripted installer, not a standalone `.exe`. It requires 64-bit Windows and Python; Python 3.12 is the recommended baseline. Read the User Guide before installation.

---

MoleculeTrace is a local-first research workbench for **molecular structure inspection and scientific document intelligence**. It combines RDKit structure parsing and descriptor reporting with multi-format scientific-document ingestion, OCR-assisted extraction, source-linked procedure review, and reproducible document exports.

This distribution is deliberately limited to structure inspection and document/evidence workflows. Predictive toxicity modelling, harmful-substance ranking, and related model-training interfaces are not included in the application or Windows release bundle.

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

### Document Intelligence
Upload scientific papers, patents, supplementary files, or structured documents. Supported formats include PDF, DOCX, TXT, Markdown, HTML, XML, RTF, CSV/TSV, XLSX, PPTX, JSON, ODT/ODS/ODP, common image formats, and bounded ZIP archives containing supported files.

The workflow extracts text and available page, slide, sheet, row, paragraph, or segment locations; uses Tesseract OCR for scanned/image-only pages when the required language data is installed; identifies candidate experimental procedures, chemical mentions, quantities, conditions, work-up, and purification details; presents source quotations and locations for human review; allows candidate text edits, reviewer notes, and review-status tracking; and preserves extraction diagnostics in a session export.

Extraction is a candidate-finding aid. It can miss or misread tables, diagrams, spectra, handwriting, and complex layouts. Check every important statement against the original source.

### Reports & Export
Generate document-review outputs:
- PDF report with configurable detail and evidence quotations.
- CSV source-linked evidence register.
- JSON document-review session.

### Workspace and About
Use the illustrated navigation, session-level workspace, method notes, and documented limitations.

## Quick start — Windows 10/11

Requirements: 64-bit Windows 10 or Windows 11; 64-bit Python 3.12 is the CI-validated baseline. The Windows installer also detects Python 3.11–3.15 when compatible dependency wheels are available; internet access is required during initial dependency installation. Tesseract OCR is optional for scanned documents.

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

For Linux/macOS, use the CI-validated Python 3.12 runtime, create and activate a virtual environment, install `requirements.txt` and the system Tesseract packages from `packages.txt`, then run `python scripts/run_safe_tests.py` and `streamlit run app.py`.

## Privacy and session model

The public demonstration does not require researcher accounts. Uploaded files are processed by the hosting server. Working results and extraction cache are scoped to the active Streamlit session and may disappear when a session disconnects, the app restarts, or the hosting service sleeps. Download important outputs before leaving.

Do not upload confidential, unpublished, personal, regulated, or access-restricted material to a public hosted instance. Use a locally managed installation for sensitive work. Session isolation is not a substitute for a hardened confidential multi-tenant data service.

## Scientific scope and limitations

RDKit parsing and canonicalization do not provide complete salt, tautomer, protonation-state, or stereochemical standardization. QED is a heuristic drug-likeness measure, not a prediction of efficacy or safety. Document extraction proposes candidates and source-linked matches; it does not independently verify scientific meaning or experimental validity. Source locations depend on the input format. OCR quality depends on scan quality, language data, layout, and Tesseract configuration.

This application does not provide toxicity prediction, harmful-substance ranking, safety assessment, regulatory classification, or a substitute for experimental testing.

## Testing

Run the included workbench regression suite:

~~~powershell
python scripts/run_safe_tests.py
~~~

The suite covers the distributed application, document ingestion and extraction, source review, reporting, session handling, navigation, and release configuration. It intentionally excludes archived model-training and toxicity-prediction test modules, which are not part of this distribution.

## Release and deployment

- Entry point: `app.py`
- Runtime: Python 3.12
- Dependencies: `requirements.txt`
- Linux OCR dependencies: `packages.txt`
- Windows installer: `INSTALL_MOLECULETRACE.cmd` / `INSTALL_MOLECULETRACE.ps1`
- Launcher: `RUN_MOLECULETRACE.cmd`
- Release manifest: `RELEASE_MANIFEST.json`
- Checksums: `SHA256SUMS.txt`

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) and [DEPLOYMENT_READINESS_0.10.1.md](DEPLOYMENT_READINESS_0.10.1.md).

## License and research use

Consult the repository license and the licenses of all third-party dependencies and OCR language packs before redistribution. Researchers remain responsible for document copyright, dataset rights, and local data-protection requirements.
