# MoleculeTrace 0.9.6

**Molecular Evidence Workbench · Cheminformatics · Toxicity Research**  
Application version: `0.9.6`  
Procedure extraction engine: `0.6.5`

MoleculeTrace is a local Windows research-support application for source-linked scientific document extraction, SMILES analysis with RDKit, endpoint-specific binary molecular modelling from researcher-supplied experimental data, and structured evidence exports.

> **Scientific boundary:** MoleculeTrace does not establish chemical identity beyond its configured recognition, reaction safety, toxicity risk, regulatory classification, experimental success, yield validity or reproducibility. Candidate extraction and model outputs require human review against the original evidence.

## 1. Windows installation

The 0.9.6 interface refines the hand-drawn watercolor-and-ink identity with eight custom illustrated navigation icons, clearer editorial typography, stronger text contrast, and a cleaner application header with Streamlit's Deploy toolbar hidden. The pinned laboratory note and laptop screen now show the RDKit-generated aspirin structure (acetylsalicylic acid, C9H8O4) in comic-mode ink linework; the chemistry is generated from the canonical aspirin SMILES rather than hand-drawn as an approximate decorative formula. The banner contains no human characters. Existing chemistry, document-extraction and toxicity-model workflows are retained.

The 0.9.6 header refinement keeps the Menu/Hide sidebar control and simplifies the four main header actions into quiet paper-like tabs. The controls use the same Aptos/Segoe UI body typography, regular-medium text weight, fine warm-paper borders and a subtle active state. Decorative dots, gradients, heavy shadows and hover lift have been removed. The molecular, document and toxicity workflows remain unchanged.

Requirements:
- Windows 10/11, 64-bit.
- Python 3.11–3.15, 64-bit.
- Internet access for the first dependency installation.
- scikit-learn `>=1.8,<2.0` is installed automatically; the resolver selects a Python-compatible release.

Steps:

1. Extract the release ZIP into a normal folder, for example `C:\MoleculeTrace_0.9.6`.
2. Double-click `INSTALL_MOLECULETRACE.cmd` and wait for dependency installation, Python compilation and the regression suite.
3. Double-click `RUN_MOLECULETRACE.cmd`.
4. The browser opens at `http://localhost:8501`. Keep the command window open; press `CTRL+C` there to stop the app.

The release ZIP intentionally excludes the old `.venv`. The installer creates a fresh environment and installs all requirements. See `START_HERE.txt` and `ROLLBACK_GUIDE.md` for the short installation and recovery instructions.

Open `MOLECULETRACE_ILLUSTRATED_PREVIEW.html` for a static browser preview of the new layout; it is a design preview, not the live application.

## 2. Main workspaces

### Molecular Analyzer

- Validate and canonicalize SMILES using RDKit.
- Calculate molecular formula, molecular weight, calculated LogP, TPSA, hydrogen-bond donors/acceptors, rotatable bonds, ring counts, aromatic rings, Fraction Csp3, formal charge and QED drug-likeness.
- Generate a 2D molecular depiction and downloadable results.

### Document Intelligence

Supported inputs include PDF, DOCX, TXT/Markdown, HTML/HTM, XML, RTF, CSV/TSV, XLSX, PPTX, JSON, PNG/JPG/JPEG/TIFF/BMP/WEBP, ODT/ODS/ODP and bounded ZIP archives containing supported files.

- Extract document text with page, slide, sheet, row or segment locations where available.
- Inspect ingestion diagnostics, OCR status and reading-order warnings.
- Review candidate experimental procedures, chemical mentions, quantities, irradiation, atmosphere/gas-handling sequence, purification and work-up.
- Review source quotations, edit candidate text, add reviewer notes and set human review status.
- Extract candidate toxicity endpoint mentions such as IC50, EC50, LC50, LD50, CC50, GI50, NOAEL, LOAEL and BMDL with the exact sentence and available source location.
- Export PDF reports, CSV evidence registers and JSON sessions.

The toxicity literature finder is regex-based candidate screening. It does not resolve compound identity, assay semantics, unit conversion or biological interpretation. Scanned pages require Tesseract OCR and the appropriate language data. Complex tables, chemical drawings, spectra, plots, handwriting and malformed documents may need manual review.

### Toxicity Research

This is the principal research workflow in 0.9.6. It is designed around a KnowTox-inspired combination of molecular machine learning, source-attributed structural alerts, nearest-neighbour read-across and conformal prediction. It is not a reproduction of KnowTox or its trained models.

**Dataset curation**
- Upload a UTF-8 CSV containing one SMILES column and one binary endpoint-label column.
- Choose the positive and negative labels and provide endpoint/assay definition and dataset source/DOI.
- RDKit validates and canonicalizes structures; invalid SMILES are excluded, same-label duplicates are collapsed, conflicting labels for the same canonical structure are excluded, and unmapped labels are not silently converted.
- Only selected columns are loaded from wide CSV files to reduce memory use.

**Molecular modelling**
- Morgan radius-2 fingerprints (2048 bits) plus selected RDKit physicochemical descriptors.
- Random Forest and Extra Trees classifiers.
- Three disjoint partitions: training, calibration (15% by default) and held-out test.
- Bemis–Murcko scaffold split (preferred) or random stratified split.
- Held-out metrics: ROC-AUC, average precision, balanced accuracy, accuracy, precision, sensitivity, specificity, F1, MCC, Brier score and confusion matrix, compared with a dummy baseline.
- Class-conditional split-conformal prediction sets, with empirical held-out coverage, class-conditional coverage and prediction-set size.
- Global permutation-feature analysis, nearest-training-compound Tanimoto similarity/read-across context, and ensemble-tree disagreement diagnostics.
- Single-compound and batch prediction.
- Independent external validation using a separate labelled dataset; exact canonical structures already used in training, calibration or internal testing are excluded and reported.
- External metrics, conformal coverage diagnostics, nearest-training similarity summaries and per-compound CSV/JSON exports.

**Structural alerts**
- Upload a researcher-supplied SMARTS alert library with `alert_name`, `smarts`, `source` and optional `notes` columns.
- MoleculeTrace does not ship an unvalidated built-in toxicophore library. A SMARTS match is a screening flag, not proof of toxicity; matched atoms are now highlighted in the 2D depiction for review.

**Exports**
- Curated canonical dataset CSV.
- Model evaluation PDF and JSON, including endpoint provenance, label mapping, split design, calibration diagnostics, held-out metrics and test predictions.
- Single/batch prediction CSV.
- Independent external-validation PDF, JSON and CSV reports, including curation counts, held-out metrics, conformal coverage, similarity summaries and per-compound results.
- Literature toxicity evidence CSV.

**Public benchmark option**
The app links to the [curated Ames mutagenicity dataset on Zenodo (CC BY 4.0)](https://zenodo.org/records/18937797). It is a bacterial mutagenicity endpoint, not a universal toxicity label. The record describes canonical SMILES, binary Ames labels and an embedded train/validation/test subset. MoleculeTrace creates the split selected in the app; it does not automatically reproduce the embedded subset. Dataset DOI: `10.5281/zenodo.18937797`; underlying Ames reference: `10.1021/ci300400a`.

See `TOXICITY_MODELING_GUIDE.md` for the dataset schema, curation rules, conformal prediction, metrics and scientific limitations.

## 3. Scientific safeguards and limitations

- No pre-trained toxicity model or fabricated experimental dataset is bundled. Every model is endpoint-specific and trained from the researcher's labelled data.
- The modelling workflow supports binary classification only. Continuous values such as IC50 must be curated and thresholded using a defensible scientific rationale before use.
- RDKit canonicalization is not complete salt, tautomer, protonation-state or stereochemical standardization; harmonize the data as required by the endpoint.
- The positive-class model score is not a calibrated probability of harm. Tree disagreement is not a calibrated uncertainty interval.
- Conformal coverage is empirical and can deteriorate under chemical distribution shift; scaffold splits can violate the exchangeability assumption.
- Nearest-neighbour similarity is a screening aid, not a validated applicability-domain boundary. Permutation feature analysis is not causal attribution.
- Acyclic compounds receive individual scaffold keys because their Bemis–Murcko scaffold is empty; related acyclic analogues may still cross the split.
- Internal held-out performance does not replace independent external validation.
- The fitted estimator remains in the active Streamlit session. PDF/JSON exports are evaluation reports, not reloadable model binaries; after restarting the app, upload the dataset and train again.
- External validation excludes exact canonical compounds already used during model development, but study, assay, source and scaffold independence must still be verified by the researcher.
- The SMARTS library must be supplied with sources by the researcher; matches do not prove toxicity.

MoleculeTrace is a research-support application, not a regulatory QSAR assessment, safety determination or risk assessment. Expert toxicology and cheminformatics review is required.

## 4. OCR, local processing and privacy

Selectable-text PDFs work without Tesseract. Scanned/image-only pages require Tesseract and the relevant language data. Run `INSTALL_TESSERACT_OCR.cmd` for the Windows installation helper. See the official [Tesseract download notes](https://github.com/tesseract-ocr/tessdoc/blob/main/Downloads.md) and [UB Mannheim installer page](https://github.com/UB-Mannheim/tesseract/wiki).

The supplied Streamlit configuration binds the app to `127.0.0.1`, disables usage-stat collection and sets a 250 MB upload limit. In the local Windows build, documents are processed on the local computer and no external AI API is configured. **This does not mean a hosted version processes files locally on each user's device:** uploaded files are processed by the hosting server. The current release has no application login, role-based authorization or persistent per-user database and is not ready for public online production. See `DEPLOYMENT_READINESS_0.9.6.md` before any hosted deployment.

## 5. Diagnostics, tests and release evidence

- `DIAGNOSTICS.cmd`: Python, dependency, application and OCR information.
- `RUN_TESTS.cmd`: full regression suite.
- `INSTALL_MOLECULETRACE.cmd`: dependency installation, Python compilation and regression tests.
- `TEST_RESULTS_0.9.6.txt`: automated test output, including visual-asset and aspirin-structure checks.
- `test_visual_assets_096.py`: tests for the eight navigation illustrations, banner asset, aspirin formula, RDKit artwork and toolbar settings.
- `VALIDATION_REPORT_0.9.6.md`: software validation, environment limitations and target-Windows acceptance checklist.
- `RELEASE_MANIFEST.json` and `SHA256SUMS.txt`: release inventory and file integrity hashes.

## 6. Research background

The research direction is informed by the Volkamer Lab's work on machine-learning toxic-endpoint prediction and the complementary machine-learning, structural-alert and read-across strategy described for [KnowTox](https://volkamerlab.org/projects/knowtox/). KnowTox also discusses conformal prediction for reliability. MoleculeTrace is independent, is not a reproduction of KnowTox and is not affiliated with or endorsed by the Volkamer Lab or Saarland University. Further references: [Volkamer Lab research lines](https://volkamerlab.org/research/), [ECHA QSAR guidance](https://echa.europa.eu/support/registration/how-to-avoid-unnecessary-testing-on-animals/qsar-models) and [OECD QSAR Toolbox](https://www.oecd.org/en/data/tools/oecd-qsar-toolbox.html).

---

MoleculeTrace 0.9.6 passed 144 automated regression tests, AST syntax validation across 40 Python files, and stubbed UI navigation smoke checks across all eight sidebar destinations. These are software checks, not scientific validation of extraction accuracy or toxicity predictions. The actual Streamlit server and Windows acceptance must be completed on the target computer before local release acceptance. Public online deployment is not approved; see `DEPLOYMENT_READINESS_0.9.6.md`.
