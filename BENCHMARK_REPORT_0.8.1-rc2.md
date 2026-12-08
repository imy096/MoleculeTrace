# MoleculeTrace 0.8.1-rc2 — Blind Article Re-evaluation

## Source document

- Article: *Synthesis of sulfinamides via photocatalytic alkylation or arylation of sulfinylamine*
- DOI: `10.1039/d3ob01782f`
- Source type: five-page main research article (not the supplementary information)
- Exported ingestion summary: 23,681 characters, 5 segments, 5 PDF pages, 0 OCR segments, no ingestion warnings.

The original article's page 4 contains the `Experimental` heading and a single general experimental procedure. Page 2 also contains a Table 1 footnote with standard reaction conditions. These are separate contexts and must not be silently merged.

## RC1 baseline — observed failures

The 0.8.1-rc1 export contained two unlabelled candidate procedures:

- Candidate 1 (PDF page 3) was a false positive drawn from substrate-scope and mechanistic discussion.
- Candidate 2 (PDF page 4) mixed mechanistic discussion, conclusions and the actual Experimental section.
- Two-column text was interleaved line-by-line.
- Chemical entity recognition returned zero.
- Several work-up, solvent and atmosphere mentions were contextually misclassified.
- Gas handling and LED power were not recognized.

The RC1 report itself marked all values as candidates requiring human review. Its field-coverage table is not an accuracy score.

## RC2 re-evaluation basis

The original PDF bytes were not available in the development container. The re-evaluation used the source page `layout_blocks` and bounding boxes retained in the uploaded RC1 JSON session export. The RC2 two-column ordering routine reconstructed pages 2–4 by reading the left column top-to-bottom, then the right column top-to-bottom. Pages with ambiguous layouts retain native coordinate order.

This is a targeted regression check against the saved source layout, not a fresh Windows PDF-ingestion run.

## RC2 result

- Candidate procedures: **1**
- Heading: `Experimental`
- Source: PDF page 4
- Detection method: `heading_contextual`
- Candidate text length: 647 characters
- The false page-3 mechanistic candidate is no longer emitted.
- The procedure stops before `Conﬂicts of interest` after Unicode heading normalization.

### Recovered experimental evidence

| Category | Source value recovered |
|---|---|
| Reagent quantity | 0.2 mmol, 1 equiv. |
| Second reactant quantity | 0.2 mmol, 1 equiv. |
| Photocatalyst quantity | 0.002 mmol, 0.01 equiv. |
| Reaction solvent | 1,2-dichloroethane |
| Solvent volume | 2 mL |
| Atmosphere wording | `in air` |
| Gas-handling sequence | three vacuum/argon cycles |
| Light condition | 12 W white LED tube |
| Temperature | room temperature |
| Duration | 12 hours |
| Work-up | concentrated under vacuum |
| Purification | column chromatography |
| Eluent | petrol ether / EtOAc, 5:1 |

The phrase `in air` is preserved separately from the later vacuum/argon-cycle operation. The software does not infer a final atmosphere from that sequence.

### Chemical mentions recognized

1. Potassium trifluoro(organo)borates — source-defined reagent class; role requires review.
2. N-thionylaniline — source-defined sulfinylamine name.
3. Mes-Acr+ — source-defined photocatalyst abbreviation.
4. 1,2-dichloroethane — solvent.
5. Petrol ether — chromatography eluent component.
6. EtOAc — ethyl acetate, chromatography eluent component.

These are explicit aliases, not a claim of universal chemical NER.

## Table 1 context kept separate

The page 2 Table 1 footnote states standard screening conditions: 1a (0.2 mmol), 2a (0.2 mmol), photocatalyst (0.002 mmol, 1 mol%), solvent (2 mL, 0.1 M), white LED (12 W), 12 h at room temperature (25 °C), with an isolated yield reported via silica-gel chromatography using petroleum ether and ethyl acetate.

RC2 does not yet expose a fully structured table-context/general-condition record that links these values to the relevant procedure without misattribution. This is a prioritized next improvement.

## What this benchmark does not establish

- No field-level precision/recall or scientific accuracy percentage is claimed.
- The main article does not provide the full product NMR/HRMS characterization expected in its supplementary information.
- OCR, image diagrams, spectra and table-cell interpretation were not independently validated by this run.
- The Windows RC2 installer and UI still require acceptance testing on the user's computer.
