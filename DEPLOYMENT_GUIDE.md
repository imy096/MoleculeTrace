# MoleculeTrace 0.9.10 — Public deployment guide

This guide deploys the existing Streamlit application as a public, anonymous research tool. **Researchers do not create accounts.** The repository owner signs in to Streamlit Community Cloud once to connect and deploy the GitHub repository; that owner setup is not a researcher login system.

## 1. One-time owner deployment

1. Confirm that the GitHub repository is public: https://github.com/imy096/MoleculeTrace
2. Open https://share.streamlit.io/ and sign in with the GitHub account that owns or has access to the repository.
3. Choose **Create app**.
4. Select repository `imy096/MoleculeTrace`, branch `main`, and main file path `app.py`.
5. Open **Advanced settings** and select **Python 3.12**.
6. No secrets need to be entered for the current version.
7. Click **Deploy** and wait for the build to complete.
8. Open the generated `.streamlit.app` URL and complete the smoke checks below.
9. Share that URL with researchers. Visitors can open a public app without creating Streamlit or GitHub accounts.

Direct deployment entry point:
https://share.streamlit.io/deploy?repository=imy096/MoleculeTrace&branch=main&mainModule=app.py

## 2. What the repository configures automatically

- `app.py` is the Streamlit entrypoint.
- `requirements.txt` installs the pinned Python runtime dependencies.
- `packages.txt` installs Tesseract and the English, French, German, and Spanish OCR language data on Linux.
- `.streamlit/config.toml` enables headless operation, keeps CORS and XSRF protection enabled, sets a 50 MB upload limit, limits the data-cache budget, disables usage-stat collection, and applies the MoleculeTrace theme.
- Document extraction uses a session-scoped cache. Uploaded document content is not placed in a shared global document cache.
- No API keys, database credentials, or Streamlit secrets are required by the current code.

## 3. Smoke-test checklist after deployment

Use non-sensitive test material only.

1. **Application start:** confirm the Workspace page loads without a Python import error.
2. **Navigation:** open and close the left navigation; visit all eight workspaces.
3. **Molecular Analyzer:** enter aspirin SMILES `CC(=O)Oc1ccccc1C(=O)O`; verify a valid structure and formula C9H8O4.
4. **Document Intelligence:** upload a small, non-confidential text PDF or DOCX; inspect extracted text, source locations, and JSON/CSV/PDF exports.
5. **OCR:** upload a non-sensitive scanned page and confirm the OCR status lists the installed languages.
6. **Toxicity Research:** download the dataset template; use a properly curated endpoint-specific labelled dataset; train the binary classifier or quantitative regressor and inspect the appropriate held-out metrics. Use only curated experimental data; do not use fabricated labels or values as a scientific benchmark.
7. **External validation:** use a separate labelled dataset and verify endpoint, assay, source, and scaffold independence before interpreting the results.
8. **Session isolation:** open two separate browser sessions; upload different test documents and verify that each session shows only its own work.
9. **Project persistence:** save a .mtproject or .mtregproject archive from Reports & Export, upload it from Datasets in a fresh session, and confirm that checksum validation and retraining complete.
10. **Download and reconnect:** download reports and project files, close one session, and confirm that a new session starts cleanly. Other session results are not a permanent archive.

## 4. Privacy model — read before sharing the public URL

MoleculeTrace intentionally has no researcher accounts, no login flow, and no persistent project database.

In the hosted version:
- Uploaded documents and datasets are sent to the hosting server and processed there.
- Working state and document-extraction cache are scoped to the active Streamlit session.
- Results can disappear when a session disconnects, the app restarts, or the hosting service sleeps.
- Researchers should download reports, JSON session exports, and .mtproject archives before leaving. The project archive is portable and can be used to retrain a model in another session.
- Do not upload confidential, unpublished, personal, regulated, or access-restricted research data.

Session scoping reduces cross-session exposure from the document cache, but it does not turn a public anonymous app into a confidential multi-tenant research platform. Use the local Windows version for sensitive material.

## 5. Resource expectations

The configured upload limit is 50 MB. This is an application-level guard, not a guarantee that every 50 MB file can be processed within the hosting service's memory or execution limits.

Community Cloud uses shared resources and may restart or sleep an app. Large PDFs, large ZIP archives, large toxicity datasets, memory-intensive model training, and heavy concurrent use may exceed a demonstration deployment's available capacity. For sustained institutional or high-volume use, move the same application to a managed host with explicit CPU/RAM, storage, monitoring, and rate-limit controls.

## 6. Updating the hosted app

The GitHub repository is the source of truth. After the owner merges a change to `main`, Community Cloud detects the repository update and redeploys the app. Windows installation/server acceptance and Linux regression checks run through GitHub Actions. Dependency-file changes trigger dependency installation.

Before merging changes:
1. Run `python -m unittest discover -s . -p "test_*.py" -v`.
2. Check the GitHub Actions workflow.
3. Review the Streamlit deployment logs after the update.
4. Repeat the smoke-test checklist for affected workspaces.

## 7. Troubleshooting

- **Dependency build failure:** inspect the Community Cloud build logs and confirm Python 3.12 is selected.
- **RDKit import failure:** check that the selected Python version has a compatible RDKit wheel and rebuild the app.
- **OCR unavailable:** confirm `packages.txt` is in the repository root and the build logs show Tesseract installation.
- **PDF/DOCX export error:** inspect the application logs and confirm the pinned ReportLab, PyMuPDF, python-docx, and Pillow packages installed.
- **App restarts during analysis:** reduce input size or use the local Windows build; the shared host may not have enough memory for that workload.
- **A visitor sees a blank or sleeping app:** open the app URL again and allow the service to wake.

## Official documentation

- Deploy an app: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- App dependencies and Linux packages: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies
- File organization: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization
- Manage and update an app: https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app
- Session-scoped caching: https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data
