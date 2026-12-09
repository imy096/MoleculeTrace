# MoleculeTrace Changelog

## 0.11.0 — Toxicology AI reintegration
- Restored the previously archived binary QSAR, quantitative endpoint regression, model-selection, research-dataset audit, and reproducible project-archive modules to the distributed release.
- Added a Toxicology AI workspace with binary and quantitative model training, held-out evaluation, model comparison, single and batch prediction, and independent external validation.
- Added project save/restore using validated CSV + JSON archives; restore retrains and never deserializes executable estimator objects.
- Added literature toxicity evidence extraction with source page/quote provenance and same-sentence candidate chemical-name matching from the curated alias dictionary.
- Added source-attributed SMARTS alert review, requiring user-supplied definitions and references.
- Re-enabled the previously excluded toxicology, model-selection, dataset-audit, and project-archive tests in the full regression suite.
- Added SciPy as a direct dependency, expanded Windows import checks, and included QSAR modules in the Windows release archive and manifest.
- No universal pre-trained model or fabricated labels are bundled. Model validity remains endpoint- and dataset-specific and requires independent experimental validation.


## 0.10.0 — Curated Molecular Learning Lab
- Added a sixth workspace for educational molecule exploration while preserving the existing watercolor-and-ink interface.
- Added SMILES and InChI syntax validation with a curated-library allow-list for detailed analysis.
- Added interactive 3D conformers using RDKit ETKDGv3 and UFF optimisation where parameters are available.
- Added atom and bond records, 3D bond distances, functional-group pattern counts, selected calculated descriptors, and JSON export.
- Added Plotly as a direct dependency for interactive 3D rendering.
- Added unit tests for the curated library, identifier validation, allow-list boundaries, descriptors, functional groups, 2D images, and 3D geometry.
- Updated Windows installer checks, version metadata, user documentation, and six-workspace smoke tests.
- 3D conformers are computed illustrations, not experimental geometries. No toxicity, hazard, safety, or biological-activity prediction is provided.


## 0.9.12 — Research workbench distribution scope
- Limited application navigation to molecular structure inspection, scientific document intelligence, document reports, and methods.
- Removed prediction, model-evaluation, model-training, and toxicity-evidence extraction routes from the distributed application interface.
- Removed modelling imports and model-report controls from the Streamlit entry point.
- Added a safe regression runner and excluded archived modelling modules and their dedicated tests from the Windows source distribution.
- Updated release verification to reject excluded modelling modules in the distributable archive.
- Updated quick-start, deployment, privacy, and scientific-scope documentation.
- This release does not claim toxicity prediction or scientific validation.


## 0.9.11 — Study-level validation and research dataset quality control
- Added a provenance and consistency audit for researcher-supplied binary and continuous endpoint datasets.
- Added study/publication-level grouped evaluation for binary classification, keeping study-linked connected components disjoint across training, calibration, held-out test and grouped cross-validation.
- Conservatively joins studies that share canonical compounds to prevent compound and study leakage.
- Requires complete study identifiers for study-level splitting; no silent fallback is used.
- Preserves study identifiers in curated exports and reproducible .mtproject archives.
- Added tests for provenance checks, study-component grouping, grouped cross-validation, partition isolation and project round-trip.
- Synthetic fixtures remain software tests only and do not establish real-world predictive performance.
- Study-level splitting is currently implemented for binary classification; quantitative regression still supports scaffold, similarity-cluster and random evaluation.

## 0.9.10 — Analogue-aware validation and measurement-scale consistency
- Added optional Morgan radius-2 Butina similarity-cluster splits at Tanimoto 0.60 for binary and quantitative endpoint workflows, with grouped cross-validation and explicit 2,000-compound memory limit.
- Preserved Bemis–Murcko and random split options; project archives now retain the similarity-cluster split choice.
- Corrected replicate aggregation under log10 modelling so the model target is the transform of the reported original-unit median.
- Added held-out and external regression metrics in original measurement units alongside model-scale metrics.
- Added original-unit conformal interval width and external scaffold-overlap / nearest-training similarity diagnostics.
- Persisted and validated the exact transformed model target in quantitative project datasets for reproducible restoration.
- Passed the configured random seed through regression cross-validation and disabled random internal early-stopping splits for HistGradientBoosting.
- Added software tests for log-scale replicate consistency, dual-scale metrics, similarity clustering and group separation. Synthetic fixtures remain software tests only, not scientific validation.

## 0.9.9 — Quantitative endpoint regression and reproducible regression projects
- Added continuous endpoint regression from researcher-supplied experimental measurements.
- Added six regressor families, training-only cross-validated comparison, compact hyperparameter tuning, and median-baseline evaluation.
- Added separate training, calibration and held-out test partitions, MAE/RMSE/R²/Spearman metrics, and split-conformal residual intervals where sample size permits.
- Added numeric endpoint prediction with original-unit back-transformation for optional log10 modelling, nearest-training similarity context, and independent external regression evaluation.
- Added integrity-checked .mtregproject archives containing curated measurements and JSON settings; restore validates and retrains without loading executable Python objects.
- Preserved the existing original interface and binary endpoint-classification workflow.
- Software fixtures use synthetic values only and do not establish experimental predictive validity.

## 0.9.8 — Reproducible research model projects and release hardening
- Added a portable `.mtproject` archive containing the curated canonical dataset, endpoint provenance, and explicit training settings.
- Added integrity-checked project restoration that revalidates the CSV and retrains the model; archives contain JSON and CSV only, not executable pickle/joblib objects.
- Preserved the existing six classifier families, model comparison, tuning, calibration, conformal diagnostics, single/batch prediction, and external validation.
- Added Windows acceptance CI and CodeQL security analysis.
- Aligned application, installer, launcher, dependency, and release-manifest versions.
- Added generated SHA-256 release checksums and reproducible package metadata.

## 0.9.7 — Multi-algorithm endpoint modelling
- Added automatic comparison and tuning across six classifier families.
- Added scaffold-aware cross-validation and endpoint-specific model selection.
- Added probability calibration, conformal prediction diagnostics, and independent external validation.
- Preserved the original eight-workspace watercolor research interface.

## 0.9.6 — Research workbench and public deployment preparation
- Preserved the watercolor-and-ink interface, eight illustrated navigation icons, restrained header controls, and sidebar toggle.
- Prepared Streamlit configuration for hosted execution without forcing a local-only address or port.
- Reduced the hosted upload limit to 50 MB and bounded the data-cache budget.
- Changed uploaded-document extraction caching to session scope to avoid shared global caching of researcher documents.
- Added Linux Tesseract packages and common OCR language data for Community Cloud.
- Added GitHub Actions regression checks on pushes and pull requests.
- Added a repository banner logo and expanded the README with project scope, scientific limitations, user instructions, and privacy guidance.
- Added deployment, security, and contribution documentation.
- Added deployment-configuration regression tests.
- No researcher accounts, persistent user database, pre-trained toxicity model, or fabricated experimental dataset were added.

## 0.9.5 — Sidebar toggle and header shortcuts
- Added a working Menu/Hide control for the illustrated sidebar.
- Added scientific icons to Analyze, Toxicity, Literature and Evaluate shortcuts.
- Preserved the illustrated watercolor research workbench.

## 0.9.4 — Illustrated navigation and scientific banner correction
- Replaced emoji navigation markers with eight custom watercolor-and-ink illustrations.
- Improved sidebar spacing, contrast and active-state styling.
- Refined heading hierarchy and body typography.
- Hid Streamlit's Deploy toolbar so the application header is unobstructed.
- Replaced decorative molecule sketches with an RDKit-generated aspirin depiction (C9H8O4).
- Preserved the existing chemistry, document extraction, toxicity modelling and report workflows.

## 0.9.3 — Watercolor Research Workbench
- Introduced the hand-drawn watercolor and ink visual identity.
- Added the no-character laboratory banner and flask-and-molecule brand mark.
- Added research workspace navigation and restyled the application components.
- Preserved the RDKit, document extraction, toxicity modelling, external validation and report-export workflows.
