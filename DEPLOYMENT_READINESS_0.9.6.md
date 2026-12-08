# MoleculeTrace 0.9.6 — Public deployment readiness

## Deployment model

The intended hosted release is a **public anonymous research tool**. Researchers do not register, log in, create profiles, or subscribe. The repository owner uses GitHub and Streamlit Community Cloud to deploy and maintain the application; those owner accounts are not required for visitors.

## Changes prepared in this repository

- Removed the local-only `127.0.0.1` and fixed-port settings from Streamlit configuration so the hosting platform can provide its runtime binding.
- Enabled headless operation and retained CORS and XSRF protection.
- Reduced the application upload limit from 250 MB to 50 MB and bounded the Streamlit data-cache budget.
- Changed document extraction caching from global scope to session scope, with a limited entry count and TTL. The OCR installation-status cache remains global because it contains server capability information, not uploaded user content.
- Added Linux Tesseract packages and common English, French, German, and Spanish language data.
- Added GitHub Actions regression checks using Python 3.12.
- Added a public README banner, user instructions, deployment guide, security guidance, and contributor guidance.
- Added in-app privacy notices to document upload and toxicity dataset workflows.

## Privacy and data lifecycle

- No researcher account system or persistent user database is configured.
- Uploaded files are processed on the hosting server when the public hosted app is used.
- Document extraction cache is session-scoped. Working models, review edits, and results are held in the active Streamlit session.
- Session content may disappear on disconnect, restart, or sleep. Researchers must download outputs they want to keep.
- Session scoping reduces accidental cross-session reuse of cached documents; it is not a substitute for identity-based authorization or a hardened confidential multi-tenant platform.
- The public app must not be used for confidential, unpublished, personal, regulated, or access-restricted data. Use the local Windows installation for sensitive material.

## Runtime configuration

| Component | Configuration |
|---|---|
| Entrypoint | `app.py` |
| Python target | 3.12 |
| Python dependencies | `requirements.txt` |
| Linux dependencies | `packages.txt` |
| Streamlit settings | `.streamlit/config.toml` |
| Upload limit | 50 MB |
| Document cache | Session scope, maximum two entries, 30-minute TTL |
| Authentication | Intentionally none for visitors |
| Persistent database | None |
| Secrets | None required by the current application |

## Acceptance checks still required

The repository changes prepare the app for deployment, but they do not prove that a live hosted instance works. The owner must complete the one-time Streamlit Community Cloud deployment and run the smoke-test checklist in `DEPLOYMENT_GUIDE.md`.

The GitHub Actions workflow must also complete successfully after the deployment-preparation commit. The target-host build, actual browser behaviour, OCR installation, PDF/CSV/JSON exports, two-session isolation, and memory use during model training must be verified on the hosted service.

## Scientific and operational limits

- The application is a research-support tool, not a validated regulatory QSAR system or safety-assessment service.
- Toxicity models are endpoint-specific and trained from researcher-supplied labelled data. No universal or pre-trained toxicity model is included.
- Document extraction and toxicity-literature screening can produce candidates that require manual source review.
- Community Cloud is a shared demonstration hosting environment, not a guaranteed always-on, high-availability, high-memory research server.
- The 50 MB upload cap is not a guarantee that every permitted file can be processed within available memory.
- No application-level identity, per-user quotas, rate limiting, durable backups, or support operations are configured. Do not treat the public app as a confidential institutional service.

## Current decision

**Repository preparation:** completed when the GitHub commit containing these changes is visible.

**Live public deployment:** pending the repository owner's one-time Streamlit Community Cloud authorization and deployment.

**Public research demonstration:** suitable for controlled non-sensitive testing after the live smoke tests and GitHub Actions pass.

**Confidential or regulated research use:** not approved for the anonymous hosted service. Use the local Windows installation or an institutionally managed deployment with appropriate controls.
