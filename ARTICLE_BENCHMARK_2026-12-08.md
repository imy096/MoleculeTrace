# MoleculeTrace — External Article Benchmark (2026-12-08)

## Scope and sampling

- Candidate frame: 14 open-access articles in environmental monitoring, ecology, land-cover mapping, and remote sensing.
- Sample: 10 articles, selected by stratified random sampling without replacement across five publisher groups.
- Random seed: 20261208.
- Publisher allocation: PLOS 3, Frontiers 2, PubMed Central 2, Springer 2, Nature 1.
- No article was replaced after sampling or after a failed download.
- OCR was disabled to isolate native selectable-text PDF extraction.
- Downloaded PDFs and extracted full text were not retained in the benchmark report.

## Results

- Successfully downloaded and processed: **8 / 10**.
- Source-download failures: **2 / 10**. The two PubMed Central endpoints returned non-PDF responses. These are access/download failures, not document-parser failures; the sampled articles were not replaced.
- PDF pages processed: **167**.
- Pages with at least 80 extracted characters: **167 / 167 (100%)**.
- Procedure candidates: **0**.
- Candidate toxicity-evidence mentions: **0**.
- Procedure extraction engine version: **0.6.5**.
- GitHub Actions benchmark: https://github.com/imy096/MoleculeTrace/actions/runs/48179886353
- GitHub Actions regression suite: **157 tests passed**: https://github.com/imy096/MoleculeTrace/actions/runs/48179886414

## Randomly selected articles

| Publisher | Article | DOI | Result |
|---|---|---|---|
| PLOS | Deep learning workflow to support in-flight processing of digital aerial imagery for wildlife population surveys | 10.1371/journal.pone.0288121 | Processed |
| PLOS | Automated mapping of land cover in Google Earth Engine platform using multispectral Sentinel-2 and MODIS image products | 10.1371/journal.pone.0312585 | Processed |
| PLOS | Mapping, intensities and future prediction of land use/land cover dynamics using Google Earth Engine and CA-artificial neural network model | 10.1371/journal.pone.0288694 | Processed |
| Frontiers | An integrated hierarchical classification and machine learning approach for mapping land use and land cover in complex social-ecological systems | 10.3389/frsen.2023.1188635 | Processed |
| Frontiers | Comparison of machine and deep learning algorithms using Google Earth Engine and Python for land classifications | 10.3389/fenvs.2024.1378443 | Processed |
| PubMed Central | Automated Mapping of Land Cover Type within International Heterogeneous Landscapes Using Sentinel-2 Imagery with Ancillary Geospatial Data | 10.3390/s24051587 | Download failed |
| PubMed Central | Deep learning models map rapid plant species changes from citizen science and remote sensing data | 10.1073/pnas.2318296121 | Download failed |
| Springer | Artificial Intelligence in Landscape Ecology: Recent Advances, Perspectives, and Opportunities | 10.1007/s40823-024-00103-7 | Processed |
| Springer | Artificial intelligence in environmental monitoring: in-depth analysis | 10.1007/s44163-024-00198-1 | Processed |
| Nature | Challenges in data-driven geospatial modeling for environmental research and practice | 10.1038/s41467-024-55240-8 | Processed |

## Interpretation

This is a **non-chemistry negative-control benchmark**. It provides evidence that the PDF loader handled the 167 pages in the eight accessible articles and that the procedure and toxicity-evidence detectors did not produce off-domain candidates in this sample.

The 100% page-text coverage means each page yielded at least 80 characters. It does **not** mean every character, table, figure, or scientific statement was extracted correctly.

The zero candidate count is a useful specificity check for unrelated environmental/remote-sensing papers. It does **not** measure recall on genuine chemistry procedures, precision on positive chemistry examples, or the scientific validity of toxicity predictions. Source-link integrity could not be evaluated on procedure records because no procedure candidates were produced.

A separate, independently annotated positive-control benchmark would be required to measure chemistry-procedure extraction recall and field-level accuracy. This report must not be used to claim that MoleculeTrace is scientifically validated or suitable for regulatory toxicology decisions.
