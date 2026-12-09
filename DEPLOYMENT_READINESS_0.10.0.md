# MoleculeTrace 0.10.0 — Release readiness

## Release scope
- Application version: 0.10.0
- Runtime: Python 3.12, 64-bit
- Entry point: app.py
- Workspaces: Workspace, Molecular Analyzer, Molecular Learning Lab, Document Intelligence, Reports & Export, About & Methods.
- The new learning lab uses a curated educational molecule allow-list. Other valid SMILES/InChI identifiers may be syntax-checked, but are not rendered or analysed in that lab.
- No toxicity, hazard, safety, or biological-activity prediction is provided by the new lab.

## New Molecular Learning Lab
- Curated examples: water, acetic acid, glycine, alanine, lactic acid, citric acid, and glucose.
- SMILES and InChI syntax validation.
- RDKit 2D depiction and interactive 3D conformer.
- ETKDGv3 conformer generation and UFF geometry optimisation when force-field parameters are available.
- Atom and bond records, computed bond distances, SMARTS functional-group counts, and selected RDKit descriptors.
- JSON export of the educational structure and generated coordinates.
- 3D conformers are illustrative computed geometries, not experimental structures.

## Required automated checks
1. Python 3.12 safe workbench regression suite, including educational molecule tests.
2. Windows 10/11 x64 installation, dependency checks, safe regression suite, and app startup.
3. Streamlit startup and HTTP 200 health check.
4. Release archive build, manifest consistency, excluded-module check, and SHA-256 verification.
5. CodeQL analysis.

All automated checks must pass on the exact release commit before creating a tagged release.

## Manual owner acceptance
- Open the updated app and visit all six workspaces.
- In Molecular Learning Lab, test Water, Glycine, and Glucose.
- Rotate and inspect the 3D views, compare the 2D depictions, and review atom, bond, functional-group, and descriptor tables.
- Validate the SMILES and InChI identifiers for Water.
- Confirm that a valid identifier outside the curated library is syntax-checked but not analysed or rendered by the learning lab.
- Download and inspect an educational molecule JSON record.
- Re-test the existing Molecular Analyzer, Document Intelligence, Reports & Export, and About & Methods pages.
- If using Streamlit Community Cloud, verify the deployed commit and repeat the hosted smoke tests.

## Privacy and scientific limitations
The public app is anonymous and session-scoped. Uploaded documents are processed on the hosting server. Do not upload confidential, unpublished, personal, regulated, or access-restricted material to the public demonstration. Document extraction produces candidates and requires human verification. RDKit descriptors are calculated values, not safety or efficacy conclusions. 3D conformers are model-generated illustrations, not experimental geometries.

## Release gate
Merge only after Linux regression tests, Windows acceptance, and CodeQL all pass on the PR head. Publish a 0.10.0 tag only after the exact tagged commit passes the release workflow. Streamlit Community Cloud normally redeploys after the change reaches the configured branch; verify the actual deployed commit and hosted app before declaring the update live.
