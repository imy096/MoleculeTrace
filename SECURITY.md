# Security and responsible use

## Application scope

MoleculeTrace 1.0.0 is a general document-ingestion, OCR, manual-review, and export workbench. It does not provide chemical procedure extraction, experimental instructions, molecular analysis, toxicity prediction, model training, or automated scientific conclusions.

## Public hosted application

The hosted version is anonymous and does not provide researcher accounts, identity-based access control, a persistent private database, or institutional data-governance controls. Uploaded files are sent to and processed on the hosting server. Parsing cache and working review state are scoped to the active Streamlit session.

**Do not upload confidential, unpublished, personal, regulated, export-controlled, or access-restricted documents to a public anonymous deployment.** Use an institutionally managed environment for sensitive documents.

## File-processing safeguards

- Direct uploads are limited to 50 MB.
- PDF page counts and OCR raster dimensions are bounded.
- Office and ZIP archive members are checked for unsafe paths, duplicate names, encryption, excessive entry counts, and uncompressed-size limits.
- OCR language and resolution inputs are validated.
- Application error messages do not expose exception details or uploaded text.

These controls reduce common file-processing risks; they do not guarantee that every malformed file is harmless or that the application is suitable for confidential multi-tenant use.

## Reporting a security issue

Do not publish exploit details, credentials, private documents, or sensitive data in a public issue. If private vulnerability reporting is enabled, use the repository's Security tab. Otherwise, contact the repository owner through an appropriate private channel.

## Maintainer checklist

- Never commit API keys, passwords, access tokens, or private research documents.
- Keep uploaded-document caching session-scoped.
- Review file-size, archive, PDF, and OCR limits when changing ingestion code.
- Run the regression suite and dependency audit before a release.
- Do not describe extracted text as verified or complete without manual source review.
