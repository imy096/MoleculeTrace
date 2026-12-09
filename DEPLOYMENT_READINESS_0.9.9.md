# MoleculeTrace 0.9.9 — Release readiness

## Release scope

- Application version: 0.9.9
- Python runtime targeted by CI: 3.12, 64-bit
- Windows distribution: source bundle with scripted installer; not a standalone executable
- Main entry point: app.py
- Binary research projects: .mtproject (JSON metadata + curated CSV; retrain on restore)
- Quantitative regression projects: .mtregproject (JSON metadata + curated numeric CSV; retrain on restore)
- Modelling: endpoint-specific binary classification and quantitative regression using researcher-supplied experimental data

## Completed in this branch

- Preserve the existing eight-workspace interface and binary endpoint-classification workflow.
- Add a separate continuous-endpoint regression workflow with six regressor families, training-only cross-validation, parameter tuning, held-out metrics and median baseline.
- Reserve separate training, calibration and held-out test partitions for regression.
- Add split-conformal residual intervals when calibration sample size supports a finite interval.
- Add single-structure quantitative predictions, nearest-training similarity context and independent external regression evaluation.
- Add safe, integrity-checked .mtregproject save/restore using JSON and CSV only; restoration retrains without deserializing executable Python objects.
- Add regression unit tests using synthetic fixtures solely for software-path testing.
- Update the Streamlit UI, README, user guide, installer, launcher, version metadata and tagged-release asset name to 0.9.9.

## Automated verification

The pre-existing 0.9.8 main commit passed its Linux regression suite, Windows acceptance workflow and CodeQL analysis.

The 0.9.9 feature branch must independently pass:
1. Linux Python 3.12 full regression suite, including new regression and project-archive tests.
2. Windows installer, complete regression suite and Streamlit health-check workflow.
3. CodeQL security analysis.
4. Dependency consistency check.

Synthetic test values demonstrate software execution only. They are not experimental toxicology evidence and do not validate predictive accuracy.

## Scientific acceptance still required

- Obtain an appropriately licensed, independently sourced continuous-endpoint dataset with harmonized assay context and units.
- Verify that training, calibration, held-out and external datasets are independent at the study/source level, not merely by exact canonical SMILES.
- Review chemical standardization, scaffold grouping and applicability-domain limitations with a cheminformatics/toxicology specialist.
- Report metrics and uncertainty on the correct measurement scale; inspect the log10 back-transformation and unit labels.
- Do not interpret cross-validation selection scores as final performance estimates.
- Do not describe a model score or regression estimate as a safety determination or regulatory classification.

## Manual operational acceptance still required

- Owner must verify the live Streamlit Community Cloud deployment after merge.
- Owner must run the 0.9.9 Windows installer on at least one ordinary Windows 10/11 computer outside CI.
- Owner must test document extraction, OCR, PDF/CSV/JSON exports, binary model workflow, quantitative regression workflow, project save/restore, and session isolation in the target environment.
- Hosted anonymous sessions are temporary. Do not upload confidential, unpublished, personal, regulated or access-restricted data.

## Release gate

Create tag v0.9.9 only after all three required GitHub Actions checks pass on the exact main commit, the release bundle is built with its manifest and SHA-256 checksums, and the owner completes the live hosted-app and physical Windows acceptance checks.
