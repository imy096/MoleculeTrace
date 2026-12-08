# MoleculeTrace 0.9.6 — Validation Report

## 1. UI refinement

The overall watercolor-and-ink layout, illustrated navigation and scientific workspaces are retained. The header is simplified to match the page:

- Replaced heavily rounded, decorated buttons with flat paper-like navigation tabs.
- Removed decorative pseudo-elements, extra dots, gradients, large shadows and hover lift.
- Reduced corner radius to 4–6 px and used fine warm-paper borders.
- Matched button text to the page's Aptos/Segoe UI body font with regular-medium weight and normal letter spacing.
- Kept a subtle cream active state and a restrained orange underline/accent.
- Kept the Menu/Hide sidebar control, using the same understated visual language.
- Updated the static HTML preview to match the new button style.

## 2. Software validation

- Automated regression suite: **144 tests passed, 0 failures, 0 errors**.
- Python AST syntax validation: **40 Python files passed**.
- Navigation smoke test: **8 of 8 destinations passed** with a lightweight Streamlit stub.
- Header shortcut callback checks: **4 of 4 passed**.
- Sidebar open → closed → open callback: **passed**.
- Static HTML preview parsing: **passed**.
- `.streamlit/secrets.toml` is now ignored by `.gitignore`.

## 3. Runtime limitation

Streamlit is not installed in the available build environment. A live Streamlit server and actual browser rendering could not be run here. The stubbed navigation tests are not a substitute for target-Windows acceptance.

## 4. Online deployment status

This release is **not production-ready for public online use**. The supplied `.streamlit/config.toml` binds to `127.0.0.1`; the application has no login/identity flow or role-based authorization; it has no persistent database or per-user research storage; model state is held in Streamlit session state; and no public rate limiting, monitoring, backup or abuse-control setup is included.

On a hosted deployment, uploaded documents are processed by the hosting server, not only on the researcher's own computer. A privacy notice and data-retention design are required before inviting external users.

See `DEPLOYMENT_READINESS_0.9.6.md` for the complete gap analysis and launch sequence.

## 5. Scientific boundary

This is a visual/navigation refinement. It does not validate the scientific accuracy of document extraction, toxicity prediction, QSAR applicability or regulatory suitability. Researcher-supplied endpoint-specific data and expert review remain necessary.
