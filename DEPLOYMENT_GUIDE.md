# MoleculeTrace 0.10.1 — Deployment guide

This guide deploys the limited public workbench for molecular structure inspection and scientific document intelligence. It does not expose predictive toxicity modelling or harmful-substance ranking.

## 1. Owner deployment

1. Confirm that the GitHub repository is public: https://github.com/imy096/MoleculeTrace
2. Open https://share.streamlit.io/ and sign in with the repository owner's GitHub account.
3. Choose **Create app**.
4. Select repository `imy096/MoleculeTrace`, branch `main`, and main file `app.py`.
5. In Advanced settings, select Python 3.12 (the CI-validated hosted runtime). For local Windows installs, the installer detects 64-bit Python 3.11–3.15 when compatible wheels are available.
6. No Streamlit secrets are required by the included workbench.
7. Deploy, wait for the build, and open the generated `.streamlit.app` URL.
8. Complete the smoke tests below before sharing the URL.

## 2. Included configuration

The release version is read from `VERSION.txt` by the application, installer, launcher, and diagnostics utility to avoid version-label drift.

- `app.py` is the Streamlit entrypoint.
- `requirements.txt` declares Python dependencies.
- `packages.txt` declares Linux Tesseract OCR and language data.
- `.streamlit/config.toml` configures headless hosting, upload/message limits, cache, and theme.
- Uploaded document extraction cache is scoped to the active Streamlit session.

## 3. Smoke-test checklist

Use non-sensitive sample material only.

1. Confirm the Workspace page loads without a Python import error.
2. Visit all six workspaces: Workspace, Molecular Analyzer, Molecular Learning Lab, Document Intelligence, Reports & Export, and About & Methods.
3. In Molecular Learning Lab, select Water and Glycine, rotate their interactive 3D views, inspect atom/bond and functional-group tables, and download an educational JSON record.
4. Validate the Water SMILES `O` and its InChI. Confirm a valid structure outside the curated library is syntax-checked but not analysed in this lab.
5. In Document Intelligence, upload a small non-confidential PDF or DOCX and inspect extracted text, source locations, diagnostics, and candidate procedures.
6. Upload a non-sensitive scanned page and confirm OCR status and language support.
7. Generate PDF, CSV, and JSON document-review exports.
8. Open two separate browser sessions and verify that each session shows only its own working document.
9. Close one session and confirm a fresh session starts without the prior session's working results.

## 4. Privacy — read before sharing

The public demonstration is anonymous and does not provide researcher accounts or a permanent document archive. Uploaded files are sent to and processed on the hosting server. Working state and extraction cache are session-scoped. Results may disappear when a session disconnects, the app restarts, or the host sleeps.

Do not upload confidential, unpublished, personal, regulated, or access-restricted material to the public hosted instance. Use the local Windows installation for sensitive work. Session isolation is not a hardened multi-tenant confidentiality guarantee.

## 5. Resource expectations

The app has a 50 MB upload limit. This is not a guarantee that every file of that size can be processed within shared hosting memory or execution limits. Large PDFs, archives, complex layouts, and concurrent uploads may exceed demonstration capacity. Use a managed host with explicit CPU, memory, storage, monitoring, and rate limits for institutional workloads.

## 6. Updating the hosted app

The repository is the source of truth. After the owner merges a change into `main`, Streamlit Community Cloud detects the update and redeploys. Review build logs and repeat the affected smoke tests after each release.

## Official documentation

- [Deploy an app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- [App dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- [Manage and update your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)
- [Session-scoped caching](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data)
