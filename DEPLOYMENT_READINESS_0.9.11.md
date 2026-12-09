# MoleculeTrace 0.9.11 — Release readiness

## Release scope

- Application version: 0.9.11
- Runtime target: Python 3.12, 64-bit (CI validated)
- Distribution: Windows source bundle with scripted installer; not a standalone executable
- Main entry point: app.py
- Modelling: endpoint-specific binary classification and continuous regression using researcher-supplied experimental measurements
- No pre-trained universal toxicity model and no fabricated experimental labels

## Changes in 0.9.11

- Added a researcher-facing provenance and consistency audit for binary and continuous endpoint datasets.
- Added study/publication-level grouped evaluation for binary classification.
- Study-linked connected components prevent compounds from the same study, and compounds shared between studies, crossing train/calibration/test partitions.
- Added class-complete StratifiedGroupKFold within study-linked training groups.
- Requires complete stable study identifiers and enough independent groups; no silent fallback.
- Preserves study IDs in curated CSV exports and reproducible .mtproject archives.
- Added tests for missing study IDs, connected components, group-disjoint partitions, grouped CV and project round-trip.
- Quantitative regression continues to support Bemis–Murcko scaffold, Morgan similarity-cluster and random splits; study-level regression grouping is not yet implemented.

## Automated verification

The prior 0.9.10 baseline passed 182 Python regression tests, Windows installation and Streamlit health checks, and CodeQL analysis.

The 0.9.11 changes require fresh checks on the exact final commit:
1. Full Python 3.12 regression suite.
2. Windows 10/11 x64 installation, full tests and Streamlit HTTP 200 health check.
3. CodeQL analysis.
4. Release archive generation and checksum verification.

Do not reuse earlier CI results as evidence for the final 0.9.11 commit.

## Scientific validation status

The software provides endpoint-specific binary classification and quantitative regression, but this release does not claim that predictive accuracy has been established across real toxicology endpoints.

Before describing a model as scientifically validated, the researcher must:
- Use a properly licensed, independently sourced experimental dataset.
- Define and harmonize one endpoint, assay protocol, units, exposure conditions and label thresholds.
- Retain publication/study identifiers and review the provenance audit.
- Compare study-level grouping with scaffold and similarity-cluster evaluation where the dataset permits.
- Perform external validation on a distinct study/publication and exclude development overlap.
- Report class balance, sample sizes, uncertainty, metrics, applicability-domain limitations and all exclusions.
- Have a qualified toxicology/cheminformatics researcher review the experimental interpretation.

The current study-level split is implemented for binary classification only. Regression external validation reports exact-structure overlap, scaffold overlap and nearest-training similarity, but does not yet enforce study-level separation.

The built-in literature endpoint extraction remains candidate extraction. It does not reliably resolve a reported value to a specific compound, assay, biological system or unit. Manual verification against the source paper and supplementary information remains mandatory.

Synthetic fixtures are software tests only. They are not experimental data and do not validate predictive performance. A model score is not a safety determination, regulatory classification or replacement for experimental testing.

## Manual owner acceptance required

- Open the live Streamlit deployment and confirm it points to the intended release commit.
- Test the dataset audit with a non-confidential sample CSV.
- Test study-level classification with a dataset containing complete study IDs and at least four usable study-linked components.
- Confirm that missing IDs and insufficient study groups fail with clear messages.
- Save and restore a .mtproject configured for study-level evaluation.
- Test binary and quantitative workflows, external validation, document extraction, OCR and PDF/CSV/JSON exports.
- Install the generated Windows source package on a normal Windows 10/11 machine outside CI.
- Do not upload confidential, unpublished, personal, regulated or access-restricted research material to the public hosted demonstration.

## Release gate

Publish tag v0.9.11 only after all automated checks pass on the exact final commit, the Windows source package and SHA-256 checksums are generated and verified, and the owner completes hosted-app and physical Windows acceptance.

If real independent experimental validation has not been completed, describe 0.9.11 as a software release candidate / research-support tool, not a scientifically validated toxicity prediction system.
