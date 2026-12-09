# MoleculeTrace Changelog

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
