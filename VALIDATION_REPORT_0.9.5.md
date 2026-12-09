# MoleculeTrace 0.9.5 — Validation Report

## 1. Scope of this update

This release responds to the latest user screenshot. The overall 0.9.4 watercolor research-workbench layout is retained; this update focuses on navigation usability and visual finish.

### Header and sidebar changes

- Added a dedicated **Menu / Hide** button inside the custom application header.
- The button toggles the illustrated left navigation panel and keeps its state during the Streamlit session.
- The sidebar is forced open or closed from the custom header state marker, so the custom control can restore it after hiding it.
- Added a small left-panel open/close Material icon to the control.
- The four main header actions now have scientific Material icons: Analyze, Toxicity, Literature and Evaluate.
- Gave each action its own watercolor accent (blue, orange, sage and lavender), a dimensional paper-like border, subtle shadow, hover lift and selected-workspace state.
- Kept the previous logo, banner, hand-drawn sidebar illustrations, serif heading hierarchy, chemistry tools, document workflows, toxicity workflow and export paths unchanged.

## 2. Software validation

- Automated regression suite: **143 tests passed, 0 failures, 0 errors**.
- Python AST syntax validation: **40 Python files passed**.
- Sidebar callback test: **open → closed → open passed**.
- Header shortcut callback tests: **4 of 4 passed**.
- All existing 0.9.4 visual-asset and aspirin-structure tests retained.
- Release manifest, file hashes and ZIP integrity are checked during packaging.

## 3. Runtime limitation

Streamlit is not installed in the available development environment, so a live Streamlit server and real-browser rendering could not be run here. The application entry point and navigation callbacks were smoke-tested with a lightweight Streamlit stub. This is useful regression coverage but is not a substitute for live browser acceptance on the target Windows computer.

The custom sidebar visibility uses the modern CSS `:has()` selector, supported by current Microsoft Edge and Chrome. Confirm the show/hide behavior in the installed browser.

## 4. Scientific boundary

This is a navigation and interface refinement. It does not change molecular descriptors, toxicity-model algorithms, document extraction, literature screening or scientific validation. No pre-trained toxicity model or fabricated training data is bundled. Researcher-supplied endpoint-specific data and expert review remain necessary.

## 5. Windows acceptance checklist

1. Extract the ZIP into a new folder such as `C:\\MoleculeTrace_0.9.5`, separate from previous releases.
2. Run `INSTALL_MOLECULETRACE.cmd` and confirm dependency installation and regression tests complete.
3. Run `RUN_MOLECULETRACE.cmd`.
4. Click **Hide** in the application header; confirm the left navigation closes and the workspace expands.
5. Click **Menu**; confirm the left navigation reappears.
6. Test Analyze, Toxicity, Literature and Evaluate; confirm the selected action is highlighted and the intended workspace opens.
7. Check the same behavior at the normal desktop browser width and a narrower window.

## 6. Release status

MoleculeTrace 0.9.5 passes its 143-test regression suite, source syntax checks, sidebar toggle callback and header shortcut callback checks. Live Streamlit browser rendering and Windows acceptance remain pending on the target computer.
