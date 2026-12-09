# MoleculeTrace 0.8.2 — Validation Report

## Release identity
- Application: 0.8.2
- Procedure extraction engine: 0.6.4
- Baseline: complete MoleculeTrace 0.8.1 RC2 source package

## Code changes
- Added conservative reagent/component-to-quantity relationships using immediate parenthetical syntax only.
- Kept unlinked quantities unassigned.
- Combined explicit irradiation power and LED source.
- Preserved initial atmosphere, vessel sealing and gas exchange as ordered source events.
- Parsed explicit chromatography method, eluent components and source ratio.
- Separated vacuum concentration work-up from purification.
- Added source page/location metadata to structured values.
- Added structured information to the review UI, PDF report and CSV evidence export.
- Added ODT, ODS and ODP readers.
- Added ZIP archive ingestion with entry-count, per-file size, total uncompressed-size and path traversal safeguards.
- Added a real extracted-text session fixture and new regression coverage.

## Automated validation
- Python compileall: passed.
- Full unittest suite: 108 passed, 0 failed.
- Structured extraction fixture: one Experimental candidate on PDF page 4; quantity association, LED source/power, atmosphere sequence, eluent ratio and work-up assertions passed.
- Structured PDF and CSV exports: generated and content-checked.
- ODT, ODS, ODP and ZIP adapter tests: passed.

## Development environment and caveats
- Python: 3.13.5, Linux development container.
- The development container does not have Streamlit installed, so the live Streamlit UI was not launched here.
- `pip check` in the shared development environment reports an unrelated global conflict: preinstalled `moviepy 2.2.1` requires Pillow below 12, while the shared environment has Pillow 12.3.0. The Windows installer creates/uses an isolated project `.venv`; this shared-environment result does not establish the dependency state inside the user's Windows `.venv`.
- Windows installer acceptance, live UI launch, OCR acceptance and a fresh re-upload of the original raw PDF on Windows remain pending.
- The supplied article fixture is extracted text from the RC2 session JSON, not the original PDF bytes.

## Release decision
This is a complete development package suitable for installation testing, not a claim of universal scientific-document accuracy or production validation. The application remains evidence-first and requires human review. Unknown chemical entities, unusual table structures, reaction schemes, spectra, graphs, handwriting and ambiguous layouts may be missed or require specialized processing.
