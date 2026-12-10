# MoleculeTrace 0.11.0 — Deployment guide

This guide deploys the MoleculeTrace research workbench, including literature toxicity evidence extraction and endpoint-specific QSAR workflows that use researcher-supplied experimental datasets.

## 1. Owner deployment

1. Confirm that the GitHub repository is public: https://github.com/imy096/MoleculeTrace
2. Open https://share.streamlit.io/ and sign in with the repository owner's GitHub account.
3. Choose **Create app**.
4. Select repository `imy096/MoleculeTrace`, branch `main`, and main file `app.py`.
5. In Advanced settings, select Python 3.12.
6. No Streamlit secrets are required by the included workbench.
7. Deploy, wait for the build, and open the generated `.streamlit.app` URL.
8. Complete the smoke tests below before sharing the URL.

## 2. Included configuration

- `app.py` is the Streamlit entrypoint.
- `requirements.txt` declares Python dependencies.
- `packages.txt` declares Linux Tesseract OCR and language data.
- `.streamlit/config.toml` configures headless hosting, upload/message limits, cache, and theme.
- Uploaded document extraction cache is scoped to the active Streamlit session.

## 3. Smoke-test checklist

Use non-sensitive sample material only.

1. Confirm the Workspace page loads without a Python import error.
2. Visit all seven workspaces: Workspace, Molecular Analyzer, Molecular Learning Lab, Toxicology AI, Document Intelligence, Reports & Export, and About & Methods.
3. In Molecular Learning Lab, select Water and Glycine, rotate their interactive 3D views, inspect atom/bond and functional-group tables, and download an educational JSON record.
4. Validate the Water SMILES `O` and its InChI. Confirm a valid structure outside the curated library is syntax-checked but not analysed in this lab.
5. In Toxicology AI, open the Binary QSAR and Quantitative QSAR tabs. Confirm that the dataset templates download and that the restore-project uploaders are visible. Do not train on fabricated or synthetic labels as evidence of scientific performance.
6. In Toxicology AI, open Literature evidence and Structural alerts. Confirm the literature tab explains that it uses a curated chemical-name alias list and the alert tab requires a source-attributed SMARTS CSV.
7. In Document Intelligence, upload a small non-confidential PDF or DOCX and inspect extracted text, source locations, diagnostics, candidate procedures, and toxicity-related evidence candidates.
8. Upload a non-sensitive scanned page and confirm OCR status and language support.
9. Generate PDF, CSV, and JSON document-review exports.
10. Open two separate browser sessions and verify that each session shows only its own working document.
11. Close one session and confirm a fresh session starts without the prior session's working results.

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
