# MoleculeTrace 0.8.3 — Structured evidence and source-quotation benchmark

## Source and scope
The benchmark uses the user-provided MoleculeTrace JSON session export for the five-page RSC article *Synthesis of sulfinamides via photocatalytic alkylation or arylation of sulfinylamine*. The export preserves the extracted page text and source labels. It is not the original PDF byte stream, so this benchmark does not test a fresh PDF extraction or OCR pass.

## Extraction results
- Candidate procedures: 1
- Heading: `Experimental`
- Source page: 4
- Configured chemical mentions: 6
- Structured component mentions: 6
- Linked amount/equivalent/volume values: 7
- Combined light condition: 12 W white LED tube
- Light source quotation: complete sentence retained — “The mixture was then irradiated by using a 12 W white LED tube and stirred at room temperature for 12 hours.”
- Atmosphere/gas sequence: `in air` → tube sealed → three vacuum/argon cycles
- Purification: column chromatography; petrol ether/EtOAc = 5 : 1, source order preserved
- Work-up: reaction mixture concentrated under vacuum
- Source quotations for atmosphere/gas events, purification and work-up preserve the relevant complete sentence/clause in this fixture.

## Regression results
- Full automated test suite: 119 passed, 0 failed.
- Python compileall: passed.
- Structured PDF and CSV exports: generated and content-checked.
- Backward-compatible JSON-session handling: missing records are backfilled; records from older engines are refreshed from preserved source segments while the previous machine record and all human review fields are retained.

## Interpretation safeguards
- Quantity associations remain limited to immediate parenthetical groups after recognized chemical aliases.
- Unknown chemical names are not guaranteed to be recognized.
- Initial atmosphere, vessel sealing and gas exchange are presented in source order; no final atmosphere is inferred.
- The chromatography ratio is preserved in source-reported order; no normalization is applied.
- Coverage is scoped to the extracted candidate procedure text. Missing fields may still appear elsewhere in the publication or supplementary information.

## Limitations
No accuracy percentage is claimed. This fixture does not test OCR, original-PDF bytes, arbitrary complex tables, reaction schemes, molecular drawings, spectra, graphs, handwriting, unknown chemical NER or every supported document format. Live Windows UI, installer and OCR acceptance remain pending.
