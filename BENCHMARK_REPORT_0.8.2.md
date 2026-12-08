# MoleculeTrace 0.8.2 — Targeted Scientific Extraction Benchmark

## Test source and scope

The test fixture is the user-provided MoleculeTrace 0.8.1-rc2 JSON session export for the five-page RSC article *Synthesis of sulfinamides via photocatalytic alkylation or arylation of sulfinylamine*. The fixture preserves the extracted page text and source page labels. It is **not** the original PDF bytes; this run validates extraction from saved page text, not a fresh PDF layout/OCR pass.

## Results

- Candidate procedures: 1
- Heading: Experimental
- Source pages: [4]
- Source-linked evidence entries: 28
- Recognized configured chemical mentions: 6
- Structured components: 6
- Linked amount/equivalent/volume values: 7
- Combined LED condition: True
- Ordered atmosphere/gas events: initial_atmosphere, vessel_sealed, gas_exchange
- Purification records: 1
- Work-up records: 1

## Scientific interpretation safeguards

Quantity links are made only when a quantity appears in an immediate parenthetical group following a configured chemical alias. Unlinked values remain unassigned. Initial atmosphere, vessel sealing and gas exchange are presented as a sequence; a final atmosphere is not inferred. The chromatography ratio is preserved in the source-reported order. Contextual roles remain tentative.

## Important limitations

No accuracy percentage is claimed. This fixture does not test OCR, original-PDF extraction, arbitrary scientific tables, chemical diagrams, spectra, graphs, handwriting, unknown chemical NER, or all possible document formats. See `VALIDATION_REPORT_0.8.2.md` for full environment and Windows acceptance status.
