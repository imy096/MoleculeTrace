# MoleculeTrace 0.9.4 — Validation Report

## 1. Scope of this update

This release responds to the supplied 0.9.3 dashboard screenshot. It refines the visual design without changing the molecular-analysis, document-intelligence or toxicity-model algorithms.

### Visual changes

- Replaced emoji-style sidebar markers with eight custom watercolor-and-ink illustrations for Workspace, Molecular Analysis, Document Intelligence, Toxicity Prediction, Model Evaluation, Datasets, Reports & Export, and About & Methods.
- Rebuilt the sidebar as aligned illustration-and-label rows, with clearer text, spacing, hover feedback and a distinct active state.
- Improved typography: stronger heading hierarchy, an editorial serif for major titles, a clean sans-serif for body text and controls, larger labels and stronger contrast.
- Hid Streamlit's header, toolbar, Deploy button and decoration layer using both the minimal toolbar setting and CSS selectors, so the application brand header is unobstructed.
- Replaced the inaccurate molecule drawings on the pinned laboratory note and laptop screen with a chemically correct RDKit depiction of aspirin (acetylsalicylic acid, C9H8O4). The structure is rendered from `CC(=O)Oc1ccccc1C(=O)O` using RDKit comic-mode linework and placed into the watercolor artwork.
- Kept the cream paper, navy ink, soft blue, orange, sage and lavender palette. No people or character illustrations were added.

## 2. Software validation

- Automated regression suite: **136 tests passed, 0 failures, 0 errors**.
- Python AST syntax validation: **39 Python files passed**.
- Sidebar navigation smoke test: **8 of 8 destinations passed** using a lightweight Streamlit stub.
- Header shortcut callback checks: **4 of 4 destinations passed** using the same stub.
- Visual-asset regression tests cover all eight PNG icons, image dimensions and alpha channels, banner dimensions, aspirin SMILES/formula, RDKit-generated aspirin artwork, and hidden-toolbar configuration.
- RDKit confirms the aspirin reference SMILES is valid and its molecular formula is C9H8O4.
- Release archive, manifest entries and SHA-256 checksums are verified during packaging.

## 3. Runtime limitation

Streamlit is not installed in the available development environment, so a live Streamlit server and real-browser rendering could not be run here. The navigation checks use a lightweight stub and are not a substitute for Windows browser acceptance. Launch the release on the target Windows computer and confirm the Deploy toolbar is hidden in the installed Streamlit version.

## 4. Scientific boundary

The corrected banner structure is a chemically valid aspirin depiction. This does not imply that any toxicity result, QSAR model or literature extraction has been scientifically validated by this visual update. No pre-trained toxicity model or fabricated training data is included. Researcher-supplied endpoint-specific data and expert review remain necessary.

## 5. Windows acceptance checklist

1. Extract the ZIP into a new folder such as `C:\\MoleculeTrace_0.9.4`, separate from the previous release.
2. Run `INSTALL_MOLECULETRACE.cmd` and confirm installation and all regression tests complete.
3. Run `RUN_MOLECULETRACE.cmd`.
4. Confirm the Deploy toolbar is hidden and the logo/header is fully visible.
5. Inspect all eight illustrated sidebar entries and test their navigation.
6. Confirm the aspirin structure and C9H8O4 formula are visible on the banner and laptop screen.
7. Test SMILES analysis, RDKit depiction, document upload/review/export, toxicity training/prediction, external validation and report downloads.

## 6. Release status

MoleculeTrace 0.9.4 passes the software regression, syntax, visual-asset and stubbed navigation checks listed above. The release ZIP integrity and SHA-256 checks have been verified. Live Streamlit rendering and Windows acceptance remain pending on the target computer. This is a visual/interface release, not a scientific or regulatory validation.
