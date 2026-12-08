# Security and responsible use

## Public hosted application

MoleculeTrace is designed for anonymous public use and does not require researcher accounts. The hosted version processes uploaded documents and datasets on the hosting server. Session-scoped caching is used for document extraction, but the application does not provide identity-based access control, a persistent private database, or institutional data-governance controls.

**Do not upload confidential, unpublished, personal, regulated, export-controlled, or access-restricted research material to the public hosted application.** Use the local Windows version for sensitive files, or deploy the software within an institutionally managed environment with appropriate controls.

## Reporting a security issue

Please do not publish exploit details, credentials, private datasets, or sensitive documents in a public GitHub issue.

If GitHub private vulnerability reporting is enabled for this repository, use the repository's **Security** tab and choose **Report a vulnerability**. Otherwise, contact the repository owner through an appropriate private channel before sharing technical details.

## Maintainer checklist

- Never commit API keys, passwords, access tokens, or `.streamlit/secrets.toml`.
- Do not commit unpublished datasets or private research documents.
- Keep document caches session-scoped; do not change uploaded-document processing to a global cache.
- Review file-upload and archive-extraction limits when changing ingestion code.
- Keep dependency versions reviewed and run the regression workflow before release.
- Treat extracted procedures, structural alerts, and toxicity predictions as candidates requiring expert review.
