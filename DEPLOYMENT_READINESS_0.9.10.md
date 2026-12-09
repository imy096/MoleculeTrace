# MoleculeTrace 0.9.10 — Release readiness

## Release scope

- Application version: 0.9.10
- Runtime validated by CI: Python 3.12, 64-bit
- Windows distribution: source bundle with scripted installer; not a standalone executable
- Main entry point: app.py
- Binary project archive: .mtproject (JSON + curated CSV; retrain on restore)
- Quantitative project archive: .mtregproject (JSON + curated CSV; retrain on restore)
- Modelling: endpoint-specific binary classification and continuous regression using researcher-supplied experimental measurements

## Changes in 0.9.10

- Add Morgan radius-2 Butina similarity-cluster splitting at Tanimoto 0.60 for classification and regression.
- Keep Bemis–Murcko scaffold and random split choices.
- Use grouped cross-validation for similarity-cluster evaluation; persist the split choice in both project archive formats.
- Limit pairwise similarity clustering to 2,000 compounds to bound quadratic memory use.
- Correct even-replicate log10 aggregation so the model target is the log10 transform of the reported original-unit median.
- Report regression metrics in original measurement units as well as the transformed model scale.
- Report conformal interval width in original units.
- Add external regression scaffold-overlap counts and nearest-training similarity summaries.
- Pass the selected random seed through regression cross-validation.
- Disable random internal early-stopping splits in HistGradientBoosting estimators for clearer split separation.
- Update application, installer, launcher, dependency metadata, guide, changelog and release asset name.

## Automated verification status

The 0.9.10 main commit `ee47623ca8c6cb27aa17fc871b61b553584f4a77` passed:

1. Python 3.12 full regression suite (177 tests).
2. Windows 10/11 x64 installer and full regression suite.
3. Streamlit startup and health endpoint (HTTP 200).
4. CodeQL security analysis.
5. Dependency consistency check.
6. Release manifest, SHA-256 sidecar and Windows source ZIP generation.

The Windows artifact was downloaded and independently inspected: the artifact contained the correctly named `MoleculeTrace-0.9.10-Windows-Source.zip`, the manifest and checksum sidecar. The source ZIP contained 148 members; all 146 manifest-inventoried source files matched their SHA-256 hashes, the embedded and sidecar manifests matched, and the package checksum matched the sidecar.

PR #8 adds a strict automated package verifier and version-derived artifact naming to both acceptance and tagged-release workflows. Those checks must pass on the final merged commit before creating tag `v0.9.10`.

## Scientific validation requirements

- Use an appropriately licensed, independently sourced experimental dataset with one harmonized endpoint, assay context and measurement unit.
- Check that training, calibration, held-out and external sets are independent at the study/source level, not only by exact canonical SMILES.
- Compare Bemis–Murcko and Morgan similarity-cluster splits; document the split choice and inspect cross-partition similarity distributions.
- Butina similarity clusters are leader-centred groups and do not guarantee every pair across clusters is dissimilar.
- Review chemical standardization, stereochemistry, salt/tautomer handling, endpoint definitions and unit harmonization.
- Treat cross-validation scores as model-selection evidence, not final performance estimates.
- Report both model-scale and original-unit metrics when log10 is used.
- Prediction intervals and conformal coverage can degrade under chemical distribution shift.
- Do not describe a model score or numeric estimate as a safety determination or regulatory classification.

Synthetic fixtures are used only for software-path tests. They are not experimental toxicology data and do not validate predictive accuracy.

## Manual acceptance still required

- Owner verifies the live Streamlit Community Cloud deployment after merge.
- Owner installs and tests the 0.9.10 Windows source bundle on an ordinary Windows 10/11 computer outside CI.
- Owner tests the binary classifier, quantitative regression, all three split designs, project save/restore, document extraction, OCR, PDF/CSV/JSON exports and session isolation in the target environment.
- Hosted anonymous sessions are temporary. Do not upload confidential, unpublished, personal, regulated or access-restricted data.

## Release gate

Create tag v0.9.10 only after all required GitHub Actions checks pass on the exact main commit, the release bundle and SHA-256 manifest are produced, and the owner completes hosted-app and physical Windows acceptance.
