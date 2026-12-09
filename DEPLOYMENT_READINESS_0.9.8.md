# MoleculeTrace 0.9.8 — Release readiness

## Release scope

- Application version: 0.9.8
- Python runtime validated by CI: 3.12, 64-bit
- Windows distribution: source bundle with scripted installer; not a standalone EXE
- Main entry point: app.py
- Research model persistence: .mtproject archive (JSON metadata + curated CSV, retrained on restore)

## Completed in this release branch

- Preserve the eight-workspace research interface and existing molecular analysis, document intelligence, endpoint-specific binary modelling, model evaluation, single/batch prediction, external validation and PDF/CSV/JSON reports.
- Add portable .mtproject save/restore. The archive contains JSON and CSV only; no executable pickle/joblib payload is loaded.
- Validate archive contents, schema, dataset checksum, compound count, labels, and molecular structures before retraining.
- Align application and installer version references to 0.9.8.
- Add a generated release manifest and SHA-256 checksums.
- Add Windows installation and application-start acceptance workflow.
- Add CodeQL security analysis workflow.
- Add a versioned release pipeline: pull requests validate without publishing; pushes to main run Linux regression, Windows installation/startup acceptance, and CodeQL, then create the version tag and GitHub release with the source ZIP, manifest, and SHA-256 file only after all three checks pass.

## Automated verification

The previous main commit 0e1cb29810122f61f8eeaffd0f5eee8279dbbf4c passed:
- 162/162 Python regression tests on Linux/Python 3.12.
- Randomized article benchmark workflow.
- Randomized PDF/OCR/document stress workflow.

The release-branch Linux regression, Windows installer/startup acceptance, and CodeQL workflows passed on commit 67b45a02. The changes have been merged to main as 874e368b. Main-branch checks are run again after merge. The release pipeline is configured to publish v0.9.8 only after its own Linux, Windows, and CodeQL jobs all pass.

## Manual acceptance still required

- Owner must verify the live Streamlit Community Cloud deployment after merge.
- Owner must run the Windows installer on at least one ordinary Windows 10/11 computer outside CI.
- Owner must confirm the public app URL, OCR language packs, and downloadable artifacts in the target environment.
- Scientific validity remains endpoint- and dataset-specific. Use independently sourced experimental datasets and report the limits of each assay. Automated software tests do not establish toxicological validity or regulatory suitability.

## Release gate

The automated pipeline creates the v0.9.8 tag and GitHub release only when all required software checks pass. The remaining owner-side acceptance checks below are still required before treating the hosted deployment and a physical Windows installation as personally accepted.
1. Linux regression workflow passes.
2. Windows installer, complete regression suite, and Streamlit health check pass.
3. CodeQL workflow completes without unresolved high-severity findings.
4. Release manifest and SHA-256 files are generated.
5. The owner completes the live hosted-app and local-Windows manual acceptance checklist.
