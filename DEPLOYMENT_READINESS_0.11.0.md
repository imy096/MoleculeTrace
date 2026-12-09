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
- Literature toxicity evidence: endpoint and keyword candidate extraction with source quote/page provenance; recognized chemical aliases are associated only when they occur in the same sentence.
- Structural alerts: user-supplied SMARTS records with source attribution; no unverified built-in alert library.
- Reproducible projects: .mtproject and .mtregproject archives contain validated CSV + JSON only and retrain on restore. They do not load executable pickle/joblib estimators.

## Automated release gates
1. Compile all application and engine modules.
2. Run the complete Python 3.12 regression suite, including previously excluded toxicology, model-selection, research-audit, and project-archive tests.
3. Run Streamlit AppTest navigation smoke tests for all seven workspaces.
4. Check direct dependencies and pip check.
5. Run Windows 10/11 x64 installation, module imports, complete regression suite, Streamlit HTTP 200 startup, release archive build, manifest checks, and SHA-256 verification.
6. Run CodeQL security analysis.

All required checks must pass on the exact PR head before merge. The Windows release archive must contain the Toxicology AI modules and must not exclude them.

## Manual owner acceptance
- Open the app and visit all seven workspaces.
- In Toxicology AI, confirm the Binary QSAR and Quantitative QSAR tabs render and their CSV templates download.
- Confirm the project restore uploaders and project save controls are visible.
- Confirm the Literature evidence tab defaults to recognized same-sentence chemical-name candidates and can display endpoint-only evidence when its filter is disabled.
- Confirm Structural alerts requires a user-supplied source-attributed SMARTS file.
- Use a properly licensed, endpoint-consistent research dataset. Review the audit warnings, endpoint definition, source, units, class mapping, and split strategy before training.
- Inspect model comparison, baseline metrics, untouched held-out metrics, calibration/conformal diagnostics, and nearest-training similarity.
- Evaluate on a genuinely independent external dataset. Check study, assay, publication, and scaffold overlap; exact-structure exclusion alone does not establish full independence.
- Download and inspect the evaluation PDF, CSV predictions, .mtproject or .mtregproject archive. Restore an archive and confirm that it validates and retrains.
- Re-test molecular analysis, educational molecule lab, document ingestion/OCR, document reports, and session isolation.
- If using Streamlit Community Cloud, verify the deployed commit and repeat the hosted smoke tests.

## Scientific limitations
- A model is endpoint- and assay-specific. It is not a universal toxicity score.
- A model trained from a researcher-uploaded dataset is not scientifically validated merely because software tests pass.
- Synthetic test fixtures validate software behaviour only; they do not establish predictive performance.
- Internal scaffold or similarity splits can still be affected by distribution shift and conformal exchangeability assumptions.
- Dataset audits flag metadata and consistency issues; they do not certify experimental validity or regulatory suitability.
- Literature extraction and same-sentence chemical alias matching are candidate-finding aids, not verified compound-to-endpoint relationships or full chemical named-entity recognition.
- Structural-alert matches are flags for expert review, not proof of toxicity.
- Do not upload confidential, unpublished, personal, regulated, or access-restricted data to the public hosted demonstration.

## Release gate
Merge only after Linux regression tests, Windows acceptance, release-package verification, and CodeQL pass on the exact PR head. Publish the 0.11.0 tag only after the merge commit passes the release workflow. Streamlit Community Cloud normally redeploys after the configured branch changes; verify the actual deployed commit and hosted application before declaring the update live.
