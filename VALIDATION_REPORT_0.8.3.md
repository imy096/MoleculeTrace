# MoleculeTrace 0.8.3 — Validation Report

## Release identity
- Application: 0.8.3
- Procedure extraction engine: 0.6.5
- Baseline: supplied MoleculeTrace 0.8.2 Windows release source package
- Release type: maintenance build for installation testing; not yet accepted on the target Windows computer

## Code changes
- Reworked the Streamlit structured-experiment panel to render reagent/component entries, irradiation, ordered atmosphere/gas-handling events, purification and work-up as readable source-linked records.
- Added source-quotation expanders and explicit final-atmosphere non-inference messaging.
- Added sentence-aware source quotation excerpts to structured records and field-level evidence. Long excerpts are capped and marked as shortened.
- Added quotation truncation metadata to JSON records and the CSV evidence register.
- Clarified that extraction coverage refers only to the candidate procedure text, not the entire publication or supplementary information.
- Added tested backward-compatible session handling: missing structured records are backfilled, and machine-generated records from an older extraction engine are reprocessed from preserved source segments. The previous structured record is retained separately; human review fields are preserved.
- Updated the user guide, release notes and Windows launcher labels.

## Automated validation
- Python compileall: passed.
- Full unittest suite: **119 passed, 0 failed**.
- Existing 108-test baseline suite retained and passed.
- Eleven additional tests cover sentence-aware quotes, quote truncation metadata, report/CSV content, older-session backfilling and version-aware refresh.
- User-provided MoleculeTrace JSON session export reprocessed with engine 0.6.5: one `Experimental` candidate on PDF page 4; six configured chemical mentions; seven linked quantity values; three ordered gas-handling events; one light condition; one purification record; one work-up record.
- Regenerated PDF report and CSV evidence register: created and content-checked. PDF pages 3–4 visually inspected.

## Development environment and limitations
- Python 3.13.5, Linux development container.
- Streamlit is not installed in the development container; the live Streamlit UI was not launched here. The updated UI code passed Python compilation but still requires a live Windows/browser acceptance test.
- Windows installer acceptance, dependency installation, Tesseract OCR acceptance and a fresh upload of the original raw PDF on Windows remain pending.
- The source article fixture is extracted page text from the user's JSON session export, not the original PDF bytes. This release therefore does not claim a fresh raw-PDF layout or OCR validation.
- The development environment contains different dependency versions from the Windows package pins. The target Windows `.venv` must be checked by the supplied installer and diagnostics.

## Release decision
The package is suitable for Windows installation testing. It is not a claim of universal scientific-document accuracy, production acceptance or experimental reproducibility. Unknown chemical names, unusual syntax, complex tables, diagrams, reaction schemes, spectra, graphs, handwriting and ambiguous layouts may be missed or require specialist processing and human review.
