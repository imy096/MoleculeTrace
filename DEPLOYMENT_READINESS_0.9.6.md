# MoleculeTrace 0.9.6 — Online Deployment Readiness

## Decision

**Not approved for public online production deployment yet.**

The current 0.9.6 package is a local Windows research-support application. It can be deployed to a controlled private test environment after deployment configuration, but it should not be advertised as a production-ready public multi-user service.

## What the repository confirms

| Area | Current state | Consequence |
|---|---|---|
| Network binding | `.streamlit/config.toml` binds to `127.0.0.1` | Local-only by default; not configured for a remote host |
| Authentication | No application login or identity-provider flow is implemented | A public deployment would not have application-level user sign-in |
| Authorization | No user roles or per-user permissions | No private researcher/admin workspaces or access policy |
| Persistence | Toxicity models and working results are held in Streamlit session state | Session data is not a durable research record and may disappear when the session ends |
| Database | No database or durable per-user storage layer is configured | No managed user history, saved projects, or recovery |
| Upload handling | Streamlit upload limit is set to 250 MB | Needs a lower, task-appropriate limit and server-side resource controls for public use |
| Privacy | Current README describes local processing and no external AI API | On a hosted deployment, uploaded files are processed by the hosting server; users must be told this clearly |
| Transport security | Local configuration does not define a public TLS endpoint | Production hosting needs HTTPS, normally terminated by a reverse proxy or managed platform |
| Operations | No public monitoring, rate limiting, backups, abuse controls or incident workflow is configured | Reliability and operational readiness are not established |
| Validation | Automated tests and simulated navigation pass, but no live server or Windows browser acceptance was run in the build environment | Target-device and deployment acceptance remain outstanding |

## What passed in this release

- 144 automated regression tests passed.
- Python syntax checks passed for 40 Python files.
- Eight navigation destinations passed a lightweight Streamlit-stub smoke test.
- Four header shortcut callbacks passed.
- Sidebar open → closed → open callback passed.
- Static HTML preview parsed successfully.
- These checks do not constitute a security audit, load test, penetration test, scientific validation or live browser acceptance.

## Required before a public launch

### 1. Choose the deployment model

Decide whether the first online release is:
- **Private pilot:** invited researchers only, with sign-in and explicit access control.
- **Public service:** anyone can register or use the app, requiring stronger abuse prevention, quotas, support and privacy controls.

A private pilot is the safer first release.

### 2. Add identity and authorization

- Implement sign-in with a supported identity provider (OIDC).
- Enforce authorization in the Python application, not only by hiding UI elements.
- Define roles such as researcher and administrator if needed.
- Ensure each researcher's uploaded documents, datasets, trained models, reports and saved sessions are isolated.
- Add logout and account/session lifecycle handling.

Streamlit's OIDC authentication identifies a user; its documentation notes that authentication alone does not provide authorization. The application must enforce permissions.

### 3. Decide what data is retained

- Define whether documents and datasets are transient or saved.
- If saved, add a durable database/object-storage layer with per-user access controls.
- Encrypt stored data and backups.
- Define retention, deletion, export and recovery procedures.
- Do not promise local-only processing after hosting the application: uploaded content is sent to and processed by the server.

### 4. Harden the hosted service

- Use a managed HTTPS endpoint or terminate TLS at a reverse proxy/load balancer.
- Keep secrets out of source control and use the hosting provider's secret manager.
- Set upload limits based on expected research workflows.
- Add CPU/memory limits, per-user quotas, rate limiting and timeouts for expensive document and model operations.
- Add structured logs, health checks, error monitoring, backup/restore tests and dependency vulnerability monitoring.
- Test malicious, malformed and oversized files in a controlled security review.

### 5. Validate the production environment

- Run the app on the chosen host using the exact pinned dependencies.
- Test concurrent users and large but permitted files.
- Test session expiry, login/logout, role restrictions and data isolation.
- Verify PDF/CSV/JSON exports and RDKit depictions on the hosted environment.
- Perform security review and user acceptance testing.
- Publish a privacy notice, acceptable-use terms and research limitations.

## Recommended sequence

1. Keep 0.9.6 as the local desktop release.
2. Build a private online pilot with OIDC login and server-side authorization.
3. Add persistent per-user research storage only if users need to save projects across sessions.
4. Complete privacy, security, concurrency and deployment tests.
5. Open a public registration flow only after the private pilot passes acceptance.

## Official Streamlit guidance

- HTTPS support and reverse-proxy TLS termination: https://docs.streamlit.io/develop/concepts/configuration/https-support
- Authentication and user information (OIDC): https://docs.streamlit.io/develop/concepts/connections/authentication
- `st.login` API: https://docs.streamlit.io/develop/api-reference/user/st.login
- Secrets management: https://docs.streamlit.io/deploy/concepts/secrets
- Trust and security on Community Cloud: https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/trust-and-security

## Final status

**Local research prototype:** software regression checks passed; local Windows acceptance is still required.

**Private online pilot:** not ready until authentication, authorization, hosted data handling and HTTPS are configured and tested.

**Public online production:** not ready. Do not expose the current local configuration directly to the public internet.
