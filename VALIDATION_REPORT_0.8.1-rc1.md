# MoleculeTrace 0.8.1-rc1 — Validation report

## Scope

This release candidate refines the 0.8.0 baseline. It is not a declaration of universal file-format support or scientific accuracy.

## Changes implemented

- Cross-page document-level General Information / General Methods context, with source location, quotation and an explicit warning that it is not confirmed as a condition for an individual procedure.
- Expanded curated chemical aliases for selected inorganic and azide reagents in the current Supporting Information benchmark. This is not universal chemical NER.
- Standalone PNG, JPG/JPEG, TIFF, BMP and WEBP OCR using the installed Tesseract executable, requested language data, a process timeout and source-labelled output.
- DOCX header/footer paragraphs and tables retained as separate source segments.
- PPTX speaker notes retained as separate source segments.
- XLSX formulas retained, with cached values alongside formulas when available.
- Bundled DejaVu Sans font files and license notice for Greek/scientific symbol coverage in PDF reports.
- Corrected table-header text contrast in generated PDF reports.
- Expanded regression tests for context attribution, image OCR, DOCX headers/footers, PPTX notes and Unicode PDF output.

## Automated validation

- `pytest -q`: **85 passed**.
- `python -m unittest discover -s . -p "test_*.py" -q`: **85 passed**.
- `python -m compileall -q app.py diagnostics.py engine`: passed.
- PDF report generation and reopening: passed.
- Unicode report text check (`δ`, `−30 °C`, `μL`): passed.
- Visual inspection of generated report page 1: table header contrast and page layout acceptable.

## Independent 52-page PDF benchmark

Input: `SC-016-D5SC03416G-s002.pdf` (SHA-256 recorded in `BENCHMARK_REPORT_0.8.1-rc1.md`).

- Pages processed: 52 / 52.
- Native-text pages: 29.
- OCR pages: 23.
- Extracted characters: 77,280.
- Ingestion warnings in this environment: 0.
- Candidate synthesis procedures detected: 7, matching the seven numbered synthesis entries in the source contents.
- Source-linked document-level general-method context was attached separately to all seven candidate procedures.
- Reaction monitoring, purification, chemical mentions, quantities, solvent mentions, work-up, pressure, temperature, duration and yield evidence were detected where present by the current rules.

The detailed field counts, context counts, runtime and input hash are in `BENCHMARK_REPORT_0.8.1-rc1.md`. The generated source-linked PDF is `BENCHMARK_SC-016-D5SC03416G-s002.pdf`.

## Important limits and unverified acceptance items

- The benchmark ran in a Linux development container with Python 3.13.5, PyMuPDF 1.26.7 and Tesseract 5.5.0. This is not the user's Windows environment.
- Streamlit was not installed in this environment; the interactive browser UI was not launched here.
- The Windows PowerShell installer and Windows startup script have not been executed on the target PC.
- The release dependencies are pinned to the supplied Windows environment, but this container used different versions of some libraries. Windows dependency resolution and RDKit runtime behavior still require target-PC acceptance.
- OCR reads visible text; it does not turn molecular drawings/reaction schemes into validated structures or digitize spectra/plots reliably.
- Chemical recognition remains a curated alias dictionary. Unknown chemical names/formulas may be missed; matched names and contextual roles require human verification.
- Unsupported formats and embedded objects include legacy DOC/XLS/PPT, ODT/ODS/ODP, audio/video, CAD, archives, encrypted/password-protected files, spreadsheet macros, Word comments, and arbitrary embedded binary objects.
- A detected match is not proof of correctness. A field marked not detected is not proof of absence. No extraction-accuracy percentage, safety assessment, experimental success or reproducibility claim is made.

## Release decision

**Release candidate only.** Suitable for controlled local evaluation with human review. Do not describe it as universally compatible or scientifically validated. Final publication requires successful Windows installation, application launch, OCR setup and benchmark rerun on the target computer.
