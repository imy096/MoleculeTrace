# MoleculeTrace 0.8.1-rc2 — Validation Report

## Release status

**Release candidate — development validation passed; Windows acceptance still pending.**

- Application version: `0.8.1-rc2`
- Procedure extraction engine: `0.6.3`
- Development Python: `3.13.5`
- Automated regression suite: **91 tests passed**
- Python compilation: passed
- Windows installer execution for RC2: not yet performed
- Streamlit UI launch for RC2 in the development environment: not tested (Streamlit is not installed in this development environment)
- OCR acceptance: not tested; Tesseract availability is environment-dependent

## Changes validated

1. Conservative two-column PDF reading-order reconstruction.
2. Original native PDF text retained separately when reconstruction is applied.
3. Standalone `Experimental` heading recognition without treating `Experimental Section` parent headings as individual procedures.
4. Unicode ligature normalization for section-boundary matching.
5. Line-wrapped multiword chemical alias recognition.
6. Explicit source-defined chemical aliases and contextual role hints.
7. Light/irradiation conditions, LED power and vacuum/argon-cycle evidence.
8. `under vacuum` is no longer automatically classified as a reaction atmosphere.
9. UI and PDF-report diagnostics for pages whose two-column reading order was reconstructed.

## Test results

Command:

```cmd
.venv\Scripts\python.exe -m unittest discover -v
```

Development-environment result: **91 tests, OK**.

The suite includes the original 85 regression tests plus new tests covering two-column PDFs, Experimental-section boundaries, ligatures, contextual experimental fields, line-wrapped chemical aliases and PDF-report layout diagnostics.

Compilation command:

```cmd
python -m compileall -q .
```

Result: passed.

## Blind article re-evaluation

The 5-page main article uploaded during the previous test was re-evaluated using the page-level layout blocks preserved in its MoleculeTrace 0.8.1-rc1 JSON export.

This was a reconstruction-based validation of the exported layout blocks, **not a fresh run against the original PDF bytes**. The source PDF is not included in the chat attachments available to the development environment.

Result after the RC2 changes:

- One candidate procedure detected.
- Heading: `Experimental`.
- Source: PDF page 4.
- Detection method: heading-contextual.
- The candidate contains the Experimental section and stops before the ligature-encoded `Conflicts of interest` heading.
- The page 3 mechanistic discussion is no longer returned as a procedure candidate.
- Six source-defined chemical mentions are recognized.
- Temperature, duration, quantities, atmosphere mention, vacuum/argon cycles, light conditions, solvents, equipment, work-up and purification are detected with source-linked evidence.

The candidate signal remains heuristic and is not an accuracy probability.

## Important interpretation limits

- The test file was the **main research article**, not its supplementary information.
- Product NMR/HRMS characterization is not present as detailed product data in this main article; its absence from the extracted Experimental section is not counted as a missed field.
- The article's Table 1 footnote contains a separate set of standard reaction conditions. RC2 does not silently merge those document-level conditions into the Experimental procedure. A dedicated general-condition/table-context feature remains a future improvement.
- Chemical recognition is still based on explicit aliases and contextual rules, not universal chemical named-entity recognition.
- Chemical diagrams, spectra, charts and image-only scientific content are not claimed to be understood.
- Ambiguous full-width PDF layouts fall back to the native coordinate order rather than being forcefully reconstructed.

## Required Windows acceptance

On the target Windows computer:

1. Keep the existing 0.8.1 RC1 folder unchanged.
2. Extract RC2 into a separate folder.
3. Run `INSTALL_MOLECULETRACE.cmd`.
4. Confirm the installer reports all tests passed and no broken requirements.
5. Run `RUN_MOLECULETRACE.cmd`.
6. Upload the same original 5-page PDF again.
7. Compare the new output with `BENCHMARK_REPORT_0.8.1-rc2.md`.
8. Send the new JSON export and report if any discrepancy appears.

Do not replace the existing RC1 installation until RC2 passes Windows acceptance.
