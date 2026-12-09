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

## Last fully completed automated validation before the latest XLSX/OCR refinements

The GitHub Actions run for commit `988c10502f62e17ef37156cceed2675a549ad659` completed successfully:

- **178/178 Python regression tests passed** on Linux with Python 3.12.
- **178/178 Python regression tests passed** on Windows 11 with Python 3.12.
- **20/20 randomly selected public environmental/remote-sensing PDFs passed** the loader-only ingestion benchmark. The run covered 23 candidates across four publisher strata, processed every sampled paper, verified page anchors and repeated-ingestion stability, and reported 100% pages containing extractable text.
- **12/12 sampled public papers passed** the separate PDF layout/OCR stress benchmark, covering 238 PDF pages. Three selected OCR page cases passed the benchmark's word-recall threshold.
- The declared Python dependency audit completed successfully with no known vulnerable dependency reported by pip-audit.
- The loader safety suite passed 18/18 tests, covering upload size, Office archive paths and size limits, PDF page limits, image pixel limits, and ZIP path traversal handling.

The 20-paper benchmark measures file retrieval, PDF parsing, readable-page coverage, page numbering, and repeatability. It does **not** measure the factual accuracy of scientific interpretation or any domain-specific extraction. OCR stress checks cover a limited sample and do not establish accuracy for every language, scan quality, or layout.

Additional general-ingestion refinements are now being tested on the same branch: sequential XLSX row iteration, bounded spreadsheet dimensions, and validation of OCR language/DPI inputs. Their CI results must pass before this readiness record is updated again.

## Acceptance checks still required

The owner confirmed on 2026-12-08 that the updated workspaces are visible in the live Streamlit application. Automated repository tests do not replace hosted-service acceptance checks: representative file uploads in a real browser, OCR quality on diverse scans, two-session isolation, memory use during model training, and sustained concurrent use. Follow the smoke-test checklist in `DEPLOYMENT_GUIDE.md`.

The hardening work is on the draft pull request `reliability/research-validation-hardening`; it is not yet the deployed `main` branch. Do not treat these branch checks as proof that the currently hosted application already contains the changes.

## Scientific and operational limits

- The application is a research-support tool, not a validated regulatory QSAR system or safety-assessment service.
- Toxicity models are endpoint-specific and trained from researcher-supplied labelled data. No universal or pre-trained toxicity model is included.
- Document extraction and toxicity-literature screening can produce candidates that require manual source review.
- Community Cloud is a shared demonstration hosting environment, not a guaranteed always-on, high-availability, high-memory research server.
- The 50 MB upload cap is not a guarantee that every permitted file can be processed within available memory.
- No application-level identity, per-user quotas, rate limiting, durable backups, or support operations are configured. Do not treat the public app as a confidential institutional service.

## Current decision

**Repository preparation:** completed when the GitHub commit containing these changes is visible.

**Live public deployment:** active and owner-confirmed on 2026-12-08. Continued hosted-service acceptance testing is still required.

**Public research demonstration:** suitable for controlled non-sensitive testing after the live smoke tests and GitHub Actions pass.

**Confidential or regulated research use:** not approved for the anonymous hosted service. Use the local Windows installation or an institutionally managed deployment with appropriate controls.
