# MoleculeTrace 0.11.0 — Toxicology AI modelling guide

## Purpose

The Toxicology AI workspace contains four tabs: Binary QSAR for endpoint classification, Quantitative QSAR for numeric endpoint regression, Literature evidence for source-linked extraction, and Structural alerts for user-supplied SMARTS rules. Single and batch prediction and independent external validation are available within the corresponding QSAR tab. MoleculeTrace does not include a pre-trained universal toxicity model or fabricated training data. In the hosted version, uploaded datasets are processed on the hosting server and remain in the active session. Do not upload confidential or unpublished datasets.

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

## 2. Train and evaluate in Toxicology AI

The current workflow supports binary classification using:

- Morgan radius-2 fingerprints (2048 bits).
- Selected RDKit descriptors: molecular weight, calculated LogP, TPSA, hydrogen-bond donors/acceptors, rotatable bonds, ring count, aromatic ring count, heavy atoms and fraction Csp3.
- Random Forest, Extra Trees, Logistic Regression, Support Vector Machine, HistGradientBoosting and Gradient Boosting classifiers.
- Auto mode compares all six model families; manual mode tunes the selected family.
- Compact grid search optimizes a small, predeclared hyperparameter grid using only the development training partition.
- Study-level mode uses study-linked connected components for disjoint training, calibration and test partitions, then class-complete StratifiedGroupKFold cross-validation.
- Bemis–Murcko mode uses class-complete StratifiedGroupKFold folds with scaffold groups kept separate; Morgan similarity-cluster mode uses the same grouped CV design with Butina clusters built from Morgan radius-2 fingerprints at Tanimoto 0.60; random mode uses StratifiedKFold.
- The selected model is sigmoid-calibrated from out-of-fold training predictions. The separate conformal-calibration and held-out test partitions are not used for model selection or probability calibration.

Choose a study-level grouped split when stable study/publication identifiers are available. Compounds from the same study stay together; studies sharing a canonical compound are conservatively connected into one component. Missing identifiers are rejected for this mode. If a few large connected components dominate the dataset, the split may be infeasible; the application does not silently fall back to another method.

Choose a Bemis–Murcko scaffold split or Morgan similarity-cluster split when analogue separation is important. The Morgan option groups structures using radius-2/2048-bit fingerprints and Butina clustering at Tanimoto 0.60; it is limited to 2,000 unique compounds because pairwise distances require quadratic memory. Butina clusters are leader-centred and are not a guarantee that every cross-cluster pair is dissimilar. Acyclic compounds can be especially problematic for Bemis–Murcko grouping because each empty-scaffold structure receives an individual key. The reported test fraction is approximate for grouped splits because groups, not individual rows, are assigned.

The algorithm-selection table reports cross-validated ROC-AUC (mean and standard deviation), balanced accuracy and average precision for each candidate. The selected model's held-out test metrics include ROC-AUC, average precision, balanced accuracy, accuracy, precision, sensitivity, specificity, F1, Matthews correlation coefficient, Brier score and a confusion matrix. A prior-probability dummy classifier is reported as a baseline. Cross-validation scores are used for selection and are not unbiased final performance estimates; the untouched test set and independent external validation remain primary.

MoleculeTrace also reserves a separate calibration partition (15% by default) and builds class-conditional split-conformal prediction sets. For a selected error level α, a query may return the positive class, negative class, both classes (ambiguous) or an empty set. The report gives held-out empirical coverage, mean set size and class-conditional coverage. Small calibration classes can produce maximally conservative, uninformative sets; the interface warns when the calibration sample is too small for a useful finite-sample quantile (about 19 examples per class at α=0.10). Coverage is not guaranteed under chemical distribution shift, and scaffold splits can violate the exchangeability assumption behind standard split-conformal guarantees. Internal held-out performance remains distinct from independent external validation.

## 2A. Quantitative endpoint regression

Use the **Quantitative QSAR** tab in Toxicology AI when the experimental endpoint is a continuous numeric measurement rather than a binary class. Upload a UTF-8 CSV containing a SMILES column and a numeric measurement column. Record the endpoint name, assay definition, source/DOI, and one consistent unit.

The regression workflow:
- Rejects invalid SMILES, missing/non-numeric values, non-finite values and non-positive values when log10 transformation is selected.
- Canonicalizes structures and collapses repeated measurements for the same canonical structure using the median in original measurement units; the optional log10 transform is applied to that median. Replicate count, range and standard deviation are retained in the curated export. The CSV also stores `model_scale_target` so the exact transformed target can be validated and restored.
- Supports the optional log10 transform for positive measurements. The app does not infer or convert units. Metrics are calculated on the modelled scale; predictions and intervals are back-transformed to the original measurement scale when log10 is selected.
- Compares six regressor families: Random Forest, Extra Trees, Gradient Boosting, HistGradientBoosting, Support Vector Regression and Elastic Net.
- Tunes compact, predeclared parameter grids using only the development training partition. Auto mode selects by mean cross-validated MAE.
- Uses GroupKFold with Bemis–Murcko groups for scaffold evaluation, GroupKFold with Morgan similarity clusters for analogue-aware evaluation, or KFold for the explicitly selected random evaluation. The random seed is passed to the split and cross-validation generators.
- Reserves separate training, calibration and held-out test partitions. Calibration and test data are not used for model selection.
- Reports held-out MAE, RMSE, R², Spearman correlation and median absolute error, alongside a median-prediction baseline. When log10 is selected, metrics are reported both on the transformed model scale and in original measurement units; interval width is also summarized in original units.
- Uses absolute calibration residuals to construct a split-conformal prediction interval. If the calibration sample is too small for a finite-sample quantile at the selected alpha, the app reports that no finite interval is available rather than inventing one.
- Provides single-structure predictions with nearest-training Tanimoto similarity context. It also reports the fifth percentile of leave-one-out nearest-neighbour similarities within the training partition as a dataset-specific screening reference; this is not a validated applicability-domain boundary or a guarantee of prediction quality.
- Supports independent external regression evaluation. Exact canonical structures already present in the development dataset are excluded; the report additionally counts external compounds sharing development Bemis–Murcko scaffolds and summarizes nearest-training Morgan similarity. This does not establish study-, assay-, publication- or source-level independence.

The numeric endpoint, assay context and measurement units must be harmonized before training. Do not mix IC50 values from different biological systems, exposure times, protocols or units without a documented conversion and scientific justification. A model trained on one endpoint does not become a universal toxicity model. A predicted numeric value is a research estimate, not a safety determination or an experimental result.

### Quantitative regression project archive

After training, the Quantitative QSAR tab can save a .mtregproject archive. It contains a curated numeric dataset and JSON training settings with a SHA-256 integrity check. It contains no executable pickle/joblib object. Restore it from the Quantitative QSAR tab to validate the archive and retrain the model. It preserves the curated measurements and configuration, not the fitted estimator binary or excluded raw rows.
## 3. Independent external validation in Toxicology AI

After training, upload a separate labelled CSV from an independent experiment, publication or dataset release. Select its SMILES and label columns and map the external positive/negative labels to the model endpoint. MoleculeTrace canonicalizes structures and excludes exact canonical SMILES already present anywhere in the model development dataset (training, calibration or internal test). Same-label duplicates are collapsed; conflicting duplicate structures are excluded. The report includes held-out metrics, conformal prediction-set coverage, nearest-training Tanimoto similarity and per-compound predictions. Exact-structure exclusion does not establish study-level, assay-level, source-level or scaffold-level independence. Researchers must verify endpoint harmonization and provenance. Small external datasets produce unstable estimates.

## 4. Interpret predictions in Binary QSAR

For each query compound, MoleculeTrace reports:

- Sigmoid-calibrated positive-class model score. Calibration is fitted from out-of-fold training predictions; it is not a calibrated probability of real-world harm or a safety determination.
- Class-conditional conformal prediction set and its calibration error level α.
- Class decision at the selected threshold.
- Nearest training compound and Morgan-fingerprint Tanimoto similarity.
- A user-selected similarity screening threshold (not a validated applicability-domain boundary).
- Standard deviation of tree-level scores (ensemble disagreement, not a calibrated uncertainty interval).

The model's endpoint, assay definition, label mapping, data source and split method must accompany any prediction report. Use the download controls in the active QSAR tab to export evaluation reports, curated data, project archives, and prediction CSV files. Conformal coverage may deteriorate under chemical distribution shift, especially across scaffolds. Predictions outside the training domain should be treated cautiously.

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

Document Intelligence can identify candidate mentions of terms such as IC50, EC50, LC50, LD50, CC50, GI50, NOAEL, LOAEL and BMDL, plus selected toxicity-related keywords. It retains the matching sentence and available page/segment location. The extractor additionally matches names from the curated chemical-alias dictionary when they occur in the same sentence. This is a candidate association only, not comprehensive chemical named-entity recognition or proof that the endpoint value belongs to that molecule. It does not infer assay meaning, normalize units, or decide whether a reported value indicates toxicity. Verify each item against the original publication and supplementary information.

## 8. Exported files

- Curated classification dataset CSV: canonical structures, binary labels and scaffold keys after the stated curation rules.
- Curated regression dataset CSV: canonical structures, original numeric measurements, replicate summaries and scaffold keys.
- Binary model evaluation PDF: endpoint metadata, label mapping, model parameters, held-out metrics, baseline metrics and test-set diagnostics.
- Binary external-validation PDF/CSV: overlap counts, external metrics, conformal coverage diagnostics, similarity summaries and per-compound results.
- Single/batch prediction CSV: model scores, class decisions, nearest-neighbour information and warnings.
- Literature toxicity evidence CSV: candidate endpoint/keyword mentions, same-sentence candidate chemical aliases, quotations and source locations.

Fitted estimators remain in the active Streamlit session. The .mtproject and .mtregproject archives are safe reproducible project records, not reloadable executable model binaries; after restarting the app, restore the archive and retrain. Evaluation PDF/CSV exports are reports, not fitted estimators.

## 8A. Research dataset provenance audit

The Binary and Quantitative QSAR tabs include a **Research dataset provenance and consistency audit**. It accepts binary labels or continuous numeric measurements and can inspect optional study/source, assay/protocol, unit and publication-reference columns.

The audit reports invalid or missing structures and endpoints, repeated canonical structures, compounds appearing in multiple study identifiers, conflicting binary labels, multiple continuous measurements, missing metadata and mixed unit or assay identifiers. Use it before model training to identify records that require source-level review.

This is a metadata and consistency screen only. It does not resolve conflicting assay definitions, determine whether repeated measurements are valid replicates, perform unit conversions, establish independent study cohorts, infer causal relationships, or certify predictive validity. A warning-free result must not be described as scientifically validated. Preserve the original source files and document all manual curation decisions.

## 8B. Literature toxicity evidence and candidate compound mentions

Open Document Intelligence and upload a research paper or supplementary file. The extraction layer searches each source segment for configured toxicity endpoint terms and toxicity-related keywords. Each candidate retains the source quotation and available page or segment location.

The extractor also checks the same sentence against the curated chemical-alias dictionary used by the procedure-extraction engine. When a configured alias is recognized, it records the normalized candidate chemical name and marks the association as **same-sentence candidate only**. This does not establish that the reported endpoint or numeric value belongs to that chemical, and it is not comprehensive chemical named-entity recognition. Unrecognized chemical names and structures may be missed. Every candidate must be checked against the original paper and its tables or supplementary information.

The Literature evidence tab in Toxicology AI displays records with recognized chemical-name mentions by default. Turn off the filter to inspect endpoint-only records. Exported CSV files retain the quotation, page location, endpoint mention, candidate value/unit, and candidate chemical names.

## 9. Scientific limitations

MoleculeTrace is a research-support application, not a regulatory QSAR assessment, safety determination or risk assessment. It does not calculate a universally applicable toxicity score. Predictive validity depends on data quality, endpoint definition, assay consistency, chemical standardization, split design, applicability domain and independent validation. Conformal coverage is not guaranteed under distribution shift. Expert toxicology and cheminformatics review is required.

## Research background

- [Volkamer Lab — Machine learning methods](https://volkamerlab.org/research/machine-learning/)
- [KnowTox project](https://volkamerlab.org/projects/knowtox/)
- [Cytotoxicity project](https://volkamerlab.org/projects/cytotox/)
- [ECHA — QSAR models](https://echa.europa.eu/support/registration/how-to-avoid-unnecessary-testing-on-animals/qsar-models)
- [OECD QSAR Toolbox](https://www.oecd.org/en/data/tools/oecd-qsar-toolbox.html)

MoleculeTrace is an independent project and is not affiliated with or endorsed by the Volkamer Lab, Saarland University, ECHA or OECD.

The combination of machine-learning output, source-attributed structural alerts, nearest-neighbour read-across and conformal prediction is conceptually aligned with the complementary strategy described for KnowTox; MoleculeTrace does not reproduce the KnowTox pipeline or its trained models.


## Reproducible binary QSAR project files (0.11.0)

After binary model training, open the Binary QSAR tab and select "Save reproducible QSAR project (.mtproject)". The archive contains:

- project.json: endpoint definition, data source, positive/negative label mapping, model family selection, split strategy, test/calibration fractions, conformal alpha, random seed, schema version, and dataset checksum.
- dataset.csv: the curated canonical structures and endpoint labels actually used for training.

The archive deliberately contains JSON and CSV only. It does not deserialize Python pickle/joblib objects and does not contain a binary snapshot of the fitted estimator. To restore a binary project, open Toxicology AI > Binary QSAR, upload the .mtproject file, and select "Validate and retrain saved project". MoleculeTrace validates the archive structure, schema, dataset checksum, compound count, labels, and molecular structures before repeating the recorded training workflow.

The project archive preserves the curated training input and training configuration. It does not preserve excluded invalid rows, conflicting duplicates, the original raw upload, or the fitted model binary. Keep the original experimental dataset and source publication separately. Reproducibility across different library versions or platforms is not guaranteed; use the Python version and dependency versions recorded by the release, and compare the newly generated held-out metrics with the saved report.

A saved project is a research workflow record, not evidence that the model is scientifically valid. External validation on a separate, appropriately curated dataset remains necessary.

## Quantitative regression archive format

The .mtregproject archive contains project.json and dataset.csv only. The manifest records the application version, schema version, dataset SHA-256, curated compound count, curation counts, endpoint metadata, units, transform, model family, split fractions, conformal alpha and random seed. The project can preserve the scaffold, similarity_cluster or random split choice. Restoring checks the archive member list, size limits, compression ratio, ZIP integrity, schema, checksum, curated row count and settings before retraining. No Python object deserialization is performed.
