# MoleculeTrace 0.11.0 — Release readiness

## Release scope
- Application version: 0.11.0
- Runtime: Python 3.12, 64-bit
- Entry point: app.py
- Workspaces: Workspace, Molecular Analyzer, Molecular Learning Lab, Toxicology AI, Document Intelligence, Reports & Export, About & Methods.
- The Toxicology AI workspace restores the previously archived binary QSAR, quantitative endpoint regression, model selection, dataset audit, project archive, and toxicology PDF report modules.
- No universal pre-trained model or fabricated experimental labels are bundled. Researchers supply the endpoint-specific experimental dataset and assay metadata.

## Restored and integrated modules
- Binary QSAR: Morgan radius-2 fingerprints, selected RDKit descriptors, six classifier families, training-only model selection, separate training/calibration/test partitions, conformal prediction sets, similarity context, and external validation.
- Quantitative QSAR: six regression families, numeric endpoint curation, optional log10 target transformation, training-only cross-validation, held-out MAE/RMSE/R²/Spearman metrics, conformal intervals where calibration sample size permits, and external validation.
- Research dataset audit: structure validity, duplicate and conflicting labels, study overlap, assay metadata, source provenance, missing values, and unit consistency flags.
- Literature toxicity evidence: endpoint and keyword candidate extraction with source quote/page provenance. Recognized chemical aliases are associated only when they occur in the same sentence.
- Structural alerts: user-supplied SMARTS records with source attribution. No unverified built-in alert library is included.
- Reproducible projects: .mtproject and .mtregproject archives contain validated CSV + JSON only and retrain on restore. They do not load executable pickle/joblib estimators.

## Automated verification coverage
- Compilation of all application and engine modules.
- The complete Python 3.12 regression suite, including toxicology, model-selection, research-audit, and project-archive tests.
- Streamlit AppTest navigation checks for all seven workspaces.
- Direct dependency verification and `pip check`.
- Windows 10/11 x64 installation, module imports, regression tests, Streamlit HTTP 200 startup, release archive construction, manifest checks, and SHA-256 verification.
- CodeQL security analysis.

The merge criteria are a green result for all required checks on the exact PR head and inclusion of the Toxicology AI modules in the Windows release archive.

## Manual owner acceptance
- Open the app and visit all seven workspaces.
- In Toxicology AI, confirm the Binary QSAR and Quantitative QSAR tabs render and their CSV templates download.
- Confirm the project restore uploaders and project save controls are visible.
- Confirm the Literature evidence tab defaults to recognized same-sentence chemical-name candidates and can display endpoint-only evidence when its filter is disabled.
- Confirm Structural alerts requires a user-supplied source-attributed SMARTS file.
- Use a properly licensed, endpoint-consistent research dataset. Review the audit warnings, endpoint definition, source, units, class mapping, and split strategy before training.
- Inspect model comparison, baseline metrics, untouched held-out metrics, calibration/conformal diagnostics, and nearest-training similarity.
- Evaluate on a genuinely independent external dataset. Check study, assay, publication, and scaffold overlap. Exact-structure exclusion alone does not establish full independence.
- Download and inspect the evaluation PDF, CSV predictions, .mtproject or .mtregproject archive. Restore an archive and confirm that it validates and retrains.
- Re-test molecular analysis, educational molecule lab, document ingestion/OCR, document reports, and session isolation.
- If using Streamlit Community Cloud, verify the deployed commit and repeat the hosted smoke tests.

## Scientific limitations
- A model is endpoint- and assay-specific. It is not a universal toxicity score.
- A model trained from a researcher-uploaded dataset is not scientifically validated merely because software tests pass.
- Synthetic test fixtures validate software behaviour only. They do not establish predictive performance.
- Internal scaffold or similarity splits can still be affected by distribution shift and conformal exchangeability assumptions.
- Dataset audits flag metadata and consistency issues. They do not certify experimental validity or regulatory suitability.
- Literature extraction and same-sentence chemical alias matching are candidate-finding aids, not verified compound-to-endpoint relationships or full chemical named-entity recognition.
- Structural-alert matches are flags for expert review, not proof of toxicity.
- Do not upload confidential, unpublished, personal, regulated, or access-restricted data to the public hosted demonstration.

## Release status
Version 0.11.0 remains a candidate release while PR #14 is open. The release tag and hosted deployment are separate from the pull-request branch. The deployment record should identify the merged commit and the commit actually running in Streamlit Community Cloud.
