# MoleculeTrace 0.8.1-rc1 — Independent PDF benchmark

## Input

- File: `SC-016-D5SC03416G-s002.pdf`
- SHA-256: `b9c2ae6b3e7c5b6f1b83b394237910df96d11dc960cbb29f5da272a2999f2b5c`
- Pages: 52
- PDF size: 4,264,464 bytes

## Runtime used for this benchmark

- Python: 3.13.5
- Platform: Linux-6.18.57-x86_64-with-glibc2.41
- PyMuPDF: 1.26.7
- Tesseract: tesseract 5.5.0
- OCR languages available: English (`eng`)

## Ingestion results

| Metric | Result |
|---|---:|
| Pages processed | 52 / 52 |
| Extracted characters | 77,280 |
| Text segments | 52 |
| Native-text pages | 29 |
| OCR pages | 23 |
| Ingestion warnings | 0 |

## Procedure detection

| Procedure | Source pages |
|---|---|
| 2.1 Synthesis of complex 2a | 4 |
| 2.2 Synthesis of complex 2b | 5 |
| 2.3 Synthesis of complex 2c | 6 |
| 2.4 Synthesis of complex 2d | 7 |
| 2.5 Synthesis of complex 4a | 8 |
| 2.6 Synthesis of compound 5 | 9, 10 |
| 2.7 Synthesis of compound 6 | 10, 11 |

Detected 7 candidate synthesis procedures. This is consistent with the seven numbered synthesis entries in the source document's contents. This is a structural agreement, not proof that every chemical detail is correct.

## Field evidence counts (procedure text and characterization)

| Evidence type | Count |
|---|---:|
| analytical_solvent_mentions | 49 |
| atmosphere | 7 |
| characterization | 29 |
| chemical_mentions | 21 |
| duration | 17 |
| monitoring | 6 |
| pressure | 15 |
| purification | 3 |
| quantities | 67 |
| solvent_mentions | 27 |
| solvent_or_reagent_mentions | 49 |
| temperature_or_heating | 40 |
| workup | 5 |
| yield | 7 |

## General-method context

The extractor linked the labelled “1. General information” section on PDF page 3 to each candidate as **document-level context**, not as an asserted condition for each individual reaction. Context items retain their PDF page, quote and an explicit attribution warning.

| Context field | Evidence count across candidate links |
|---|---:|
| atmosphere | 7 |
| chemical_mentions | 21 |
| pressure | 7 |
| purification | 7 |
| solvent_mentions | 56 |
| solvent_preparation | 49 |
| workup | 7 |

## Export QA

- Generated a 64-page comprehensive PDF report (234,888 bytes).
- Reopened the generated PDF with PyMuPDF.
- Verified that Greek delta (`δ`) and Unicode minus/temperature text (`−30 °C`) survive extraction from the benchmark report. The separate Unicode regression test also verifies `μL`.
- Verified that the document-level general-method context section is present.
- Visually inspected the first report page: table headings have readable white-on-navy contrast.

## Automated software tests

- `pytest -q`: **85 passed**.
- `python -m unittest discover -s . -p "test_*.py" -q`: **85 passed**.
- `python -m compileall -q app.py diagnostics.py engine`: passed.

## Important limitations

- This benchmark was executed in a Linux development container with Tesseract 5.5.0 and English language data. It does **not** verify the user's Windows installation or the Windows installer.
- The PDF contains diagrams, molecular structures, plots and spectra. OCR can recover visible text, but this release does not claim to interpret chemical drawings into validated molecular structures or to numerically digitize spectra/plots.
- A detected mention is not a validated chemical identity or role. The chemical alias dictionary is curated and finite.
- General-method context is deliberately kept separate because it may not apply to every individual procedure.
- A passing software test suite is not a scientific accuracy percentage, experimental safety assessment, or reproducibility validation. Human review against the original PDF remains mandatory.
- Streamlit was not installed in this Linux test environment, so the interactive browser application was not launched here. A final Windows acceptance run remains required.
