# MoleculeTrace 1.0.0 — Deployment guide

## 1. Public Streamlit Community Cloud deployment

The hosted application is anonymous and does not require researcher accounts. The repository owner completes the one-time setup.

1. Confirm that the GitHub repository is accessible to the owner.
2. Open https://share.streamlit.io/ and sign in with the GitHub account that owns or can access the repository.
3. Choose **Create app**.
4. Select repository \`imy096/MoleculeTrace\`, branch \`main\`, and main file path \`app.py\`.
5. Select Python **3.12** in Advanced settings.
6. No application secrets are required by this release.
7. Deploy and wait for the build to complete.
8. Open the generated app URL and perform the acceptance checks below.

Direct deployment entry point:
https://share.streamlit.io/deploy?repository=imy096/MoleculeTrace&branch=main&mainModule=app.py

## 2. Runtime configuration

- \`app.py\` is the Streamlit entrypoint.
- \`requirements.txt\` lists the Python runtime dependencies.
- \`packages.txt\` installs Tesseract and common OCR language data on Linux.
- \`.streamlit/config.toml\` enables headless operation, XSRF protection, CORS, a 50 MB upload limit, a bounded cache, and the MoleculeTrace theme.
- Document parsing uses session-scoped caching.
- No API keys, database credentials, or Streamlit secrets are required.

## 3. Acceptance checks

Use only non-sensitive test documents.

1. Confirm the Workspace page loads without an import error.
2. Open all four workspaces: Workspace, Document Intelligence, Reports & Export, and About & Methods.
3. Upload a small selectable-text PDF and verify that page anchors and text segments appear.
4. Upload a DOCX and an XLSX file and verify that paragraph/table and sheet/row text is extracted.
5. If OCR is installed, upload a non-sensitive scanned page and verify OCR text and language status.
6. Add a correction and reviewer note to one segment.
7. Download PDF, CSV, and JSON exports. Confirm that the source SHA-256, original text, source locations, and review metadata are present.
8. Open two separate browser sessions, upload different documents, and verify that their visible working state remains separate.
9. Close one session and confirm that a fresh session starts without the prior working record.
10. Inspect the Streamlit deployment logs and repeat the checks after any dependency or application update.

These checks are an owner-operated acceptance checklist. They are not reported as passed until they have actually been performed on the deployed application.

## 4. Privacy and data handling

MoleculeTrace has no researcher accounts, identity layer, or persistent private project database. Uploaded documents are processed on the hosting server in a hosted deployment. Working state and document parsing cache are session-scoped and may disappear when a session ends, the application restarts, or the service sleeps.

Do not upload confidential, unpublished, personal, regulated, export-controlled, or access-restricted research documents to a public anonymous deployment. Session isolation is not equivalent to a hardened multi-tenant security boundary. For sensitive work, use an institutionally managed environment with appropriate identity, storage, access, backup, monitoring, and retention controls.

## 5. Resource limits

- Maximum direct upload size: 50 MB.
- PDF page limit: 2,000 pages.
- OCR page rasterization is bounded by a pixel safety limit.
- Office and ZIP archives have entry-count and uncompressed-size limits.
- PDF reports include a text/segment safeguard; JSON and CSV exports are intended for complete extracted text.

A file within the upload limit may still exceed the hosting service's memory or execution capacity. Large documents should be processed locally or on a managed host with adequate resources.

## 6. Local Windows installation

1. Install 64-bit Python 3.12.
2. Run \`INSTALL_MOLECULETRACE.cmd\`.
3. Run \`RUN_MOLECULETRACE.cmd\`.
4. Open the local URL shown in the terminal.
5. Optional: install Tesseract OCR using \`INSTALL_TESSERACT_OCR.cmd\`.

## 7. Official documentation

- Deploy an app: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- App dependencies: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies
- Streamlit configuration: https://docs.streamlit.io/develop/api-reference/configuration/config.toml
- Session-scoped caching: https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data
