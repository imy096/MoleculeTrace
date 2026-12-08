# MoleculeTrace 0.9.6 — Endpoint-specific toxicity workflow guide

## Purpose

The Datasets workspace is used to prepare an endpoint-specific QSAR model from experimental labels supplied by the researcher. Model Evaluation is used to inspect held-out performance and run independent external validation. Toxicity Prediction is used for single-compound and batch screening. MoleculeTrace does not include a pre-trained universal toxicity model or fabricated training data. In the hosted version, uploaded datasets are processed on the hosting server and remain in the active session. Do not upload confidential or unpublished datasets.

## 1. Prepare an endpoint-consistent dataset

Upload a UTF-8 CSV with at least:

- `smiles`: a valid SMILES representation of each compound.
- `endpoint_label`: the experimentally assigned binary class.

Optional columns can preserve context such as compound ID, assay, concentration, unit, source publication and DOI. The application asks you to select the SMILES and label columns, and to map the positive and negative class labels.

Before uploading:

1. Use one endpoint and one clearly described assay definition per model.
2. Do not combine unrelated cell lines, assay protocols, exposure times or endpoint types without a defensible harmonization protocol.
3. Define the positive/negative threshold from the experimental method or a cited source.
4. Harmonize salts, tautomers, protonation states, stereochemistry and duplicate records as required by the scientific question. RDKit canonical SMILES does not perform complete chemical standardization.
5. Keep the original source and a record of every transformation.

### Public benchmark to get started

The [curated Ames mutagenicity dataset on Zenodo](https://zenodo.org/records/18937797) is available under CC BY 4.0. Its record describes canonical SMILES, binary Ames-positive/Ames-negative labels, and a pre-defined train/validation/test subset. It is a bacterial mutagenicity endpoint, not a universal toxicity label. If you upload this file, select the canonical-SMILES and binary-label columns from its header. MoleculeTrace currently creates the split selected in the application; it does not automatically reproduce the dataset's embedded subset. Cite the dataset DOI `10.5281/zenodo.18937797` and the underlying Ames dataset reference `10.1021/ci300400a` when using it.

The application validates SMILES, canonicalizes structures, removes invalid rows, collapses same-label duplicates, and excludes canonical structures with conflicting labels. Unmapped labels are not silently converted.

The Molecular Analyzer also reports QED (a heuristic drug-likeness score), rotatable bonds, ring counts, aromatic rings, Fraction Csp3 and formal charge. QED is not an efficacy or safety prediction.

## 2. Train and evaluate in Datasets and Model Evaluation

The current workflow supports binary classification using:

- Morgan radius-2 fingerprints (2048 bits).
- Selected RDKit descriptors: molecular weight, calculated LogP, TPSA, hydrogen-bond donors/acceptors, rotatable bonds, ring count, aromatic ring count, heavy atoms and fraction Csp3.
- Random Forest or Extra Trees classifiers.

Choose a Bemis–Murcko scaffold split where possible. It is intended to reduce close-ring-scaffold leakage compared with a random split. Acyclic molecules have an empty Bemis–Murcko scaffold; MoleculeTrace gives each acyclic canonical structure an individual key, so related acyclic analogues may still cross the split. The reported test fraction is approximate for scaffold splits because groups, not individual rows, are assigned.

The held-out test metrics include ROC-AUC, average precision, balanced accuracy, accuracy, precision, sensitivity, specificity, F1, Matthews correlation coefficient, Brier score and a confusion matrix. A prior-probability dummy classifier is reported as a baseline.

MoleculeTrace also reserves a separate calibration partition (15% by default) and builds class-conditional split-conformal prediction sets. For a selected error level α, a query may return the positive class, negative class, both classes (ambiguous) or an empty set. The report gives held-out empirical coverage, mean set size and class-conditional coverage. Small calibration classes can produce maximally conservative, uninformative sets; the interface warns when the calibration sample is too small for a useful finite-sample quantile (about 19 examples per class at α=0.10). Coverage is not guaranteed under chemical distribution shift, and scaffold splits can violate the exchangeability assumption behind standard split-conformal guarantees. Internal held-out performance remains distinct from independent external validation.

## 3. Independent external validation in Model Evaluation

After training, upload a separate labelled CSV from an independent experiment, publication or dataset release. Select its SMILES and label columns and map the external positive/negative labels to the model endpoint. MoleculeTrace canonicalizes structures and excludes exact canonical SMILES already present anywhere in the model development dataset (training, calibration or internal test). Same-label duplicates are collapsed; conflicting duplicate structures are excluded. The report includes held-out metrics, conformal prediction-set coverage, nearest-training Tanimoto similarity and per-compound predictions. Exact-structure exclusion does not establish study-level, assay-level, source-level or scaffold-level independence. Researchers must verify endpoint harmonization and provenance. Small external datasets produce unstable estimates.

## 4. Interpret a prediction in Toxicity Prediction

For each query compound, MoleculeTrace reports:

- Positive-class model score (not a calibrated probability of harm).
- Class-conditional conformal prediction set and its calibration error level α.
- Class decision at the selected threshold.
- Nearest training compound and Morgan-fingerprint Tanimoto similarity.
- A user-selected similarity screening threshold (not a validated applicability-domain boundary).
- Standard deviation of tree-level scores (ensemble disagreement, not a calibrated uncertainty interval).

The model's endpoint, assay definition, label mapping, data source and split method must accompany any prediction report. Use Reports & Export to collect the current model's evaluation and prediction files. Conformal coverage may deteriorate under chemical distribution shift, especially across scaffolds. Predictions outside the training domain should be treated cautiously.

## 5. Feature analysis

MoleculeTrace reports held-out permutation drops for a compact candidate feature set selected using training-set tree importance. This is a global model-behaviour summary. It is not a causal explanation, a validated toxicophore assignment or proof that a molecular fragment causes an effect.

## 6. Source-attributed SMARTS alerts

The application accepts a researcher-supplied CSV with these columns:

- `alert_name`
- `smarts`
- `source`
- `notes` (optional)

Only use alerts whose definitions, scope and references you can verify and are permitted to use. A SMARTS match is a structural flag, not proof of toxicity. MoleculeTrace can display a 2D depiction with the matched atoms highlighted for human inspection. MoleculeTrace intentionally does not present an unvalidated built-in alert list as authoritative.

## 7. Literature endpoint evidence

Document Intelligence can identify candidate mentions of terms such as IC50, EC50, LC50, LD50, CC50, GI50, NOAEL, LOAEL and BMDL, plus selected toxicity-related keywords. It retains the matching sentence and available page/segment location. The extraction is regex-based: it does not resolve which compound the value belongs to, infer assay meaning, normalize units, or decide whether a reported value indicates toxicity. Verify each item against the original publication and supplementary information.

## 8. Exported files

- Curated dataset CSV: canonical structures, binary labels and scaffold keys after the stated curation rules.
- Model evaluation JSON/PDF: endpoint metadata, label mapping, model parameters, held-out metrics, baseline metrics and test-set predictions.
- Independent external-validation PDF/JSON/CSV: overlap counts, external metrics, conformal coverage diagnostics, similarity summaries and per-compound results.
- Model evaluation reports record the SHA-256 digest of the original source CSV and a separate order-independent fingerprint of the curated unique canonical-SMILES/binary-label pairs. External-validation reports also record the external CSV digest and the development-dataset fingerprints. Retain the original CSV files alongside the reports; hashes identify files and curated data but do not replace source provenance or endpoint documentation.
- Single/batch prediction CSV: model scores, class decisions, nearest-neighbour information and warnings.
- Literature toxicity evidence CSV: candidate endpoint/keyword mentions with quotations and source locations.

The fitted estimator remains in the active Streamlit session. The evaluation JSON/PDF exports are reports, not reloadable model binaries; after restarting the app, upload the dataset and train again.

## 9. Scientific limitations

MoleculeTrace is a research-support application, not a regulatory QSAR assessment, safety determination or risk assessment. It does not calculate a universally applicable toxicity score. Predictive validity depends on data quality, endpoint definition, assay consistency, chemical standardization, split design, applicability domain and independent validation. Conformal coverage is not guaranteed under distribution shift. Expert toxicology and cheminformatics review is required.

## 10. OECD (Q)SAR validation boundary

The OECD validation principles describe five areas that should be documented when a (Q)SAR is considered for regulatory use: a defined endpoint, an unambiguous algorithm, a defined applicability domain, suitable measures of fit/robustness/predictivity, and a mechanistic interpretation where possible. See the [OECD (Q)SAR Assessment Framework, Second Edition (2024)](https://www.oecd.org/content/dam/oecd/en/publications/reports/2024/11/q-sar-assessment-framework-guidance-for-the-regulatory-assessment-of-quantitative-structure-activity-relationship-models-and-predictions-second-edition_cc89955e/bbdac345-en.pdf).

| OECD area | Current MoleculeTrace support | Remaining limitation |
|---|---|---|
| Defined endpoint | Researcher-entered endpoint name, assay definition, source, label mapping and endpoint-specific curation | Researchers must verify assay comparability, endpoint semantics and experimental data quality |
| Unambiguous algorithm | Model family, features, parameters, split strategy, random seed and dataset fingerprints | Reproduction still requires retaining the original datasets and software environment |
| Applicability domain | Nearest-training-compound similarity and a visible screening threshold | This is a screening aid, not a validated applicability-domain method |
| Fit, robustness and predictivity | Held-out metrics, dummy baseline, calibration diagnostics and external-evaluation workflow | Exact-structure exclusion does not prove independent studies, assays, publications or scaffolds |
| Mechanistic interpretation | Global permutation-feature analysis | Feature importance is not a mechanistic explanation or causal attribution |

**MoleculeTrace is not OECD-validated or regulatory-qualified.** This mapping describes current support and remaining gaps; it is not a compliance assessment. High internal metrics alone do not establish suitability for regulatory decisions.

## Research background

- [Volkamer Lab — Machine learning methods](https://volkamerlab.org/research/machine-learning/)
- [KnowTox project](https://volkamerlab.org/projects/knowtox/)
- [Cytotoxicity project](https://volkamerlab.org/projects/cytotox/)
- [ECHA — QSAR models](https://echa.europa.eu/support/registration/how-to-avoid-unnecessary-testing-on-animals/qsar-models)
- [OECD QSAR Toolbox](https://www.oecd.org/en/data/tools/oecd-qsar-toolbox.html)

MoleculeTrace is an independent project and is not affiliated with or endorsed by the Volkamer Lab, Saarland University, ECHA or OECD.

The combination of machine-learning output, source-attributed structural alerts, nearest-neighbour read-across and conformal prediction is conceptually aligned with the complementary strategy described for KnowTox; MoleculeTrace does not reproduce the KnowTox pipeline or its trained models.
