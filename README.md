<p align="center">
  <img src="assets/moleculetrace-github-banner.svg" alt="MoleculeTrace — Molecular Evidence Workbench" width="100%">
</p>

<p align="center"><strong>Evidence-driven molecular analysis, scientific document intelligence, and endpoint-specific toxicity research.</strong></p>

<p align="center">
  <a href="https://github.com/imy096/MoleculeTrace/actions/workflows/tests.yml"><img src="https://github.com/imy096/MoleculeTrace/actions/workflows/tests.yml/badge.svg" alt="Regression tests"></a>
  <a href="https://share.streamlit.io/deploy?repository=imy096/MoleculeTrace&branch=main&mainModule=app.py"><img src="https://static.streamlit.io/badges/streamlit_badge_black_white.svg" alt="Deploy on Streamlit Community Cloud"></a>
  <img src="https://img.shields.io/badge/Python-3.12-blue" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Cheminformatics-RDKit-4B8B72" alt="RDKit">
</p>

# MoleculeTrace 0.9.11

MoleculeTrace is a research-support workbench for chemists, cheminformaticians, toxicologists, and experimental researchers. It brings together molecular structure analysis, source-linked scientific document extraction, endpoint-specific molecular toxicity modelling, and structured evidence reporting.

The application is built with Python, Streamlit, and RDKit. It can run locally on Windows or be hosted as a public web application. The intended public model is deliberately simple: **researchers do not need to create accounts**. Each visitor works in an independent Streamlit session.

> **Live hosted application:** [Open MoleculeTrace](https://imy096-moleculetrace-app-yj7fez.streamlit.app/). The repository owner can use the deployment badge above to manage the Streamlit Community Cloud deployment. The hosted service is an anonymous, session-based research demonstration. Do not upload confidential, unpublished, personal, regulated, or access-restricted material.

## What MoleculeTrace does

### 1. Molecular Analyzer

Enter a SMILES string to validate and canonicalize the structure with RDKit, calculate molecular descriptors, and generate a two-dimensional depiction.

Available descriptors include molecular formula, molecular weight, calculated LogP, topological polar surface area (TPSA), hydrogen-bond donors and acceptors, rotatable bonds, ring counts, aromatic rings, Fraction Csp3, formal charge, and QED drug-likeness.

A valid SMILES string or a favourable descriptor profile is **not** evidence that a compound is safe, effective, active, or suitable for a particular use.

### 2. Scientific Document Intelligence

Upload scientific documents and inspect extracted text with source locations where the format supports them. The application identifies candidate experimental procedures, chemical mentions, quantities, conditions, work-up and purification details, and candidate toxicity-endpoint mentions.

Supported formats include PDF, DOCX, TXT, Markdown, HTML/HTM, XML, RTF, CSV/TSV, XLSX, PPTX, JSON, ODT/ODS/ODP, common image formats, and bounded ZIP archives containing supported files.

The review workflow supports source quotations, page/slide/sheet/row or segment locations where available, editable candidate text, reviewer notes, and human review status. Scanned or image-only pages need Tesseract OCR and installed language data. Native selectable-text PDF extraction does not require OCR.

Exports include structured JSON sessions, CSV evidence registers, and PDF reports.

### 3. Endpoint-specific toxicity research

MoleculeTrace provides two researcher-supplied, endpoint-specific modelling workflows: **binary classification** for experimentally defined classes and **quantitative regression** for continuous measurements. It does not include a pre-trained universal toxicity model or fabricated experimental labels. Researchers supply the experimental CSV and define the endpoint, assay context, measurement units or class labels, and source.

The current workflow includes:

- RDKit SMILES validation and canonicalization, duplicate handling, and exclusion of invalid or conflicting records.
- Morgan radius-2 fingerprints (2048 bits) and selected RDKit physicochemical descriptors.
- Random Forest, Extra Trees, Logistic Regression, Support Vector Machine, HistGradientBoosting and Gradient Boosting classifiers.
- Automatic algorithm comparison and compact hyperparameter grid search. Auto mode compares all six model families; manual mode tunes the selected family.
- StratifiedGroupKFold cross-validation keeps Bemis–Murcko scaffold groups or Morgan similarity clusters intact; random mode uses StratifiedKFold. Similarity-cluster mode uses Morgan radius-2 Tanimoto distance and Butina clustering at 0.60 (up to 2,000 compounds).
- Sigmoid probability calibration from out-of-fold predictions in the development training partition. The separate conformal-calibration and held-out test partitions are not used for model selection or probability calibration.
- Four explicit evaluation designs: study-level grouped split, Bemis–Murcko scaffold split, Morgan similarity-cluster split (Tanimoto 0.60), or random stratified split. Study-level mode requires a complete study/publication identifier column and conservatively links studies that share a canonical compound. Similarity clustering is an analogue-aware complement to scaffold splitting, not a universal independence guarantee.
- Separate training, calibration, and held-out test partitions.
- ROC-AUC, average precision and balanced accuracy for cross-validated model selection; held-out ROC-AUC, average precision, balanced accuracy, accuracy, precision, sensitivity, specificity, F1, MCC, Brier score and confusion-matrix reporting, with a dummy baseline.
- Cross-validation scores are model-selection evidence, not final generalization estimates. The untouched held-out test set and independent external datasets remain essential.
- Class-conditional split-conformal prediction sets and empirical coverage diagnostics.
- Nearest-training-compound Tanimoto similarity and read-across context.
- Global permutation-feature analysis and tree-disagreement diagnostics.
- Single-compound and batch prediction.
- Independent external validation using a separate labelled dataset.
- Researcher-supplied, source-attributed SMARTS structural-alert libraries with matched-atom highlighting.
- Quantitative regression for continuous measurements, with six candidate families: Random Forest, Extra Trees, Gradient Boosting, HistGradientBoosting, Support Vector Regression and Elastic Net.
- Regression model comparison and compact hyperparameter search using only the development training partition; selection is based on cross-validated MAE.
- Separate training, calibration and held-out test partitions, with scaffold-aware or explicitly selected random evaluation.
- Regression metrics include MAE, RMSE, R², Spearman correlation and a median baseline, reported on original measurement units as well as the log10 model scale when that transform is selected.
- Split-conformal residual intervals are reported when the calibration sample supports a finite interval.
- Single-structure quantitative estimates, nearest-training Tanimoto similarity warnings, a training-derived leave-one-out similarity reference for applicability screening, and independent external regression evaluation with original-unit metrics, scaffold overlap counts and similarity summaries. The reference is descriptive, not a validated domain boundary.
- Reproducible .mtregproject archives store curated measurements and settings as JSON/CSV, then validate and retrain on restore.

A SMARTS alert match is a screening flag, not proof of toxicity. Similarity is context, not a validated applicability-domain boundary. Model scores are not calibrated probabilities of harm. Conformal coverage can deteriorate under chemical distribution shift.

### 4. Evaluation, evidence, and export

The workbench produces structured reports that retain endpoint provenance, label mapping, split design, calibration diagnostics, held-out metrics, external-validation results, and per-compound evidence where available.

Available outputs include curated classification and regression dataset CSVs, single and batch prediction CSV, classification evaluation PDF/JSON, regression evaluation JSON, external-validation PDF/JSON/CSV, literature-toxicity evidence CSV, document-session JSON, and portable .mtproject / .mtregproject research archives.

## Quick start

### Public web application

Once the owner has deployed the repository, the resulting Streamlit URL can be opened by researchers directly. **Visitors do not need GitHub or Streamlit accounts to use a public app.**

To deploy the app for the first time, follow [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md), or use the [Streamlit deployment page](https://share.streamlit.io/). Select repository `imy096/MoleculeTrace`, branch `main`, main file `app.py`, and Python `3.12` in Advanced settings.

No Streamlit secrets are required by the current application.

### Local Windows installation

Local execution is recommended for confidential, unpublished, or otherwise sensitive research material.

1. Clone or download this repository.
2. Use 64-bit Python 3.12 (the CI-validated release runtime).
3. Run `INSTALL_MOLECULETRACE.cmd` and wait for dependency installation and regression tests.
4. Run `RUN_MOLECULETRACE.cmd`.
5. Open `http://localhost:8501` in your browser.
6. Optional: run `INSTALL_TESSERACT_OCR.cmd` to enable scanned-page OCR.

The installer creates a local `.venv`. Keep the command window open while using the app. Press Ctrl+C in that window to stop it. See [START_HERE.txt](START_HERE.txt), [README_USER_GUIDE.pdf](README_USER_GUIDE.pdf), and [ROLLBACK_GUIDE.md](ROLLBACK_GUIDE.md).

## How to use the main workflows

### Molecular analysis

1. Open **Molecular Analyzer**.
2. Paste a valid SMILES string or select an example provided in the interface.
3. Run the analysis.
4. Review the canonical SMILES, formula, descriptors, and 2D depiction.
5. Export the result if needed.

### Document intelligence

1. Open **Document Intelligence**.
2. Upload a supported scientific file.
3. Check the ingestion diagnostics and OCR status.
4. Review extracted segments and their source locations.
5. Inspect candidate procedures and endpoint mentions against the original document.
6. Correct candidate text, add reviewer notes, and set review status where needed.
7. Download the JSON session, CSV evidence register, or PDF report.

### Toxicity modelling

1. Open **Datasets** and download the labelled-dataset CSV template.
2. Prepare one endpoint-consistent dataset with a SMILES column and one binary label column.
3. Upload the dataset and select the correct columns and positive/negative labels.
4. Record the endpoint definition, assay context, and dataset source/DOI.
5. Choose the split design and evaluation settings, then train the endpoint-specific model.
6. Open **Model Evaluation** to review curation counts, held-out metrics, calibration diagnostics, conformal sets, and model-behaviour summaries.
7. Open **Toxicity Prediction** to run single-compound or batch screening with the trained model.
8. Where possible, evaluate against a separate, independently sourced labelled dataset in **Model Evaluation**.
9. Open **Reports & Export** to download the evaluation, prediction, and external-validation files.
10. In Reports & Export, save a reproducible .mtproject archive. Later, open Datasets, upload the archive, and select Restore project and retrain model. The archive contains a curated CSV and JSON training settings—not executable Python objects—and retraining reproduces the workflow rather than loading a binary estimator snapshot.
11. Preserve the original data, endpoint definition, and source provenance with every report.

Do not combine unrelated assays or endpoints simply to increase dataset size. Use binary classification only when a scientifically justified threshold and class definition exist. Use the quantitative regression workflow when continuous measurements are available and comparable; specify one measurement unit and do not mix assay systems without a defensible harmonization protocol.

### Structural alerts

1. Download the SMARTS alert-library template.
2. Provide an alert name, SMARTS pattern, and source; notes are optional.
3. Upload the CSV and inspect each match and highlighted atom set.
4. Treat every match as a candidate flag that needs expert review.

## Data, privacy, and anonymous sessions

The public deployment is designed to work **without researcher accounts**:

- No researcher registration, login, profile, or subscription is required.
- The application does not configure a persistent user database or permanent project archive.
- Document extraction cache is session-scoped. Toxicity models, working results, and review state are held in the active Streamlit session.
- Session data may disappear when the browser session disconnects, the app restarts, or the hosting service sleeps. Download important results before leaving.
- In the hosted version, uploaded documents and datasets are sent to and processed by the hosting server. They are not processed exclusively on the visitor's own computer.
- Do not upload confidential, unpublished, personal, regulated, or access-restricted material to the public hosted version. Use the local Windows installation for sensitive documents.

Session isolation is appropriate for a public research demonstration, but it is not a substitute for a hardened confidential multi-tenant data service. The hosted app has no user identity or per-user authorization layer.

## Scientific scope and limitations

- No pre-trained toxicity model or fabricated experimental dataset is bundled.
- Toxicity modelling supports endpoint-specific binary classification and quantitative regression, but not a universal toxicity score or a pre-trained universal model.
- RDKit canonicalization is not complete salt, tautomer, protonation-state, or stereochemical standardization.
- Model scores are not calibrated probabilities of harm; tree disagreement is not a calibrated uncertainty interval.
- Conformal coverage is empirical and may deteriorate under chemical distribution shift; scaffold splits can violate exchangeability assumptions.
- Nearest-neighbour similarity is a screening aid, not a validated applicability-domain boundary.
- Permutation feature analysis is not causal attribution.
- Literature toxicity extraction is regex-based candidate screening; it does not resolve compound identity, assay semantics, units, or biological interpretation.
- Structural-alert libraries are supplied by researchers and should include traceable sources.
- Document extraction can miss or misinterpret complex tables, reaction schemes, chemical drawings, spectra, plots, handwriting, and malformed files.
- Page numbers are not available for every format; some formats use slide, sheet, row, paragraph, or segment anchors.
- Extraction and QSAR outputs are not a safety assessment, regulatory classification, risk assessment, yield prediction, reproducibility determination, or experimental validation. Expert review remains essential.

See [TOXICITY_MODELING_GUIDE.md](TOXICITY_MODELING_GUIDE.md) for dataset preparation, curation, classification, quantitative regression, conformal prediction, interpretation, validation, and reproducible project archives.

## Deployment and maintenance

The public web deployment uses Streamlit Community Cloud:

- Python dependencies are declared in [requirements.txt](requirements.txt).
- Linux OCR packages are declared in [packages.txt](packages.txt).
- Streamlit server, upload, cache, and theme settings are in [.streamlit/config.toml](.streamlit/config.toml).
- The app entrypoint is `app.py`.
- GitHub Actions runs Linux regression, Windows installation/server acceptance, CodeQL security analysis, article benchmarks, and randomized document stress checks.

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) and [DEPLOYMENT_READINESS_0.9.11.md](DEPLOYMENT_READINESS_0.9.11.md). Streamlit Community Cloud has shared resource limits; large datasets and heavy concurrent use may exceed the capacity of a free demonstration deployment. It is not an always-on high-availability research service.

## Research background

The research direction is informed by published work on machine-learning-based toxic-endpoint prediction, structural alerts, read-across, interpretability, and prediction reliability. The combination of endpoint-specific model outputs, researcher-supplied source-attributed alerts, nearest-neighbour evidence, and conformal prediction is conceptually aligned with themes described by the [Volkamer Lab](https://volkamerlab.org/research/) and its [KnowTox project](https://volkamerlab.org/projects/knowtox/).

MoleculeTrace is an independent research-support project. It is **not** a reproduction of KnowTox, does not contain the Volkamer Lab's trained models, and is not affiliated with or endorsed by the Volkamer Lab or Saarland University. Further context: [ECHA QSAR guidance](https://echa.europa.eu/support/registration/how-to-avoid-unnecessary-testing-on-animals/qsar-models) and the [OECD QSAR Toolbox](https://www.oecd.org/en/data/tools/oecd-qsar-toolbox.html).

## Tests and project files

Run the regression suite locally with:

~~~powershell
python -m unittest discover -s . -p "test_*.py" -v
~~~

The Windows installer also runs the suite after installation. GitHub Actions repeats the checks on each push and pull request. Passing software tests does not establish scientific validity or guarantee correct extraction for every document.

Useful files:

- `app.py` — Streamlit application.
- `engine/chemistry/` — RDKit analysis and toxicity modelling.
- `engine/extraction/` — document ingestion, OCR diagnostics, and procedure extraction.
- `engine/reports/` — PDF and evidence-register generation.
- `assets/` — logo, banner, illustrations, and fonts.
- `tests/` — test fixtures.
- `CHANGELOG.md` — release history.

## License

No software license has been added yet. Public visibility on GitHub does not by itself grant permission to reuse, modify, or redistribute the source code. The repository owner should select and add a license before accepting external code contributions or advertising the code as open source.

## Support

For reproducible bugs or feature requests, open a GitHub Issue. Do not attach confidential research documents, credentials, or private datasets to public issues.

<p align="center"><strong>MoleculeTrace · Molecular Evidence Workbench</strong></p>
