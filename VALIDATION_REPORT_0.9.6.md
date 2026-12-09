# MoleculeTrace 0.9.6 — Validation Report

## 1. Workspace and navigation changes

- The sidebar now routes to eight distinct workspaces: Workspace, Molecular Analysis, Document Intelligence, Toxicity Prediction, Model Evaluation, Datasets, Reports & Export, and About & Methods.
- The former shared toxicity page is separated into dataset preparation, prediction, and model evaluation tasks.
- Document and model exports are collected in a dedicated Reports & Export workspace.
- The About page explains the workbench, its workflow, scientific interpretation, and known boundaries in a concise structure.
- The README and toxicity workflow guide now use the current workspace names.

## 2. Software validation

Latest GitHub Actions run: [157-test regression suite](https://github.com/imy096/MoleculeTrace/actions/runs/48175333674).

- Automated regression suite: **157 tests passed, 0 failures, 0 errors**.
- Python compilation of app.py and engine: **passed**.
- Dependency consistency check (pip check): **passed**.
- Streamlit AppTest: **all eight sidebar workspaces rendered without exceptions**.
- Reports integration smoke test: **document PDF, CSV, and JSON download generation completed without a Streamlit exception**.
- Model retraining invalidation test: **passed**. Predictions and external-validation results from a previous model are cleared when a new model is installed.
- Toxicity and external-validation PDF tests: **current application version metadata verified**.
- Existing chemistry, document-loader, extraction, session, PDF, toxicity, and visual-asset regression tests: **passed**.

The latest validated application commit is [0c506a6](https://github.com/imy096/MoleculeTrace/commit/0c506a67079b8b4bf724a95ffbaab4a882ef84b2).

## 3. What these tests establish

The tests establish that the covered software paths execute, expected data structures are produced, source locations and quotations are retained in the tested fixtures, and report files can be generated from controlled inputs.

They do **not** establish that every real-world scientific document will be extracted correctly, that every generated candidate is scientifically relevant, or that a toxicity model has predictive validity for an arbitrary endpoint.

Document procedure extraction is deterministic and rule-based. It can miss relevant content or identify false candidates, especially in complex tables, figures, reaction schemes, scans, and unusual layouts. Candidate scores are ranking heuristics, not accuracy probabilities. Every candidate and extracted value requires comparison with the original source.

Toxicity modelling depends on the researcher's endpoint definition, assay consistency, labels, dataset size, chemical diversity, split design, and independent validation. The synthetic labels used in software tests are not toxicology evidence. No universal or pre-trained toxicity model is included.

## 4. Runtime, deployment, and privacy boundaries

- The user confirmed that the updated workspaces are visible in the live Streamlit application.
- AppTest exercises Streamlit page execution in-process. It is not a substitute for a complete browser acceptance test on the hosted service or target Windows installation.
- Actual hosted file uploads across all formats, OCR quality on diverse scans, two-session isolation, large-file memory use, and sustained concurrent use still require operational testing.
- The hosted application is anonymous and has no researcher login, persistent project database, per-user authorization, durable backups, or application-level rate limiting.
- Uploaded files are processed on the hosting server. Do not upload confidential, unpublished, personal, regulated, or access-restricted material to the public service.
- Use the local Windows installation for sensitive material, or an institutionally managed deployment with appropriate security and retention controls.

## 5. Release assessment

MoleculeTrace is suitable for **controlled, non-sensitive research demonstrations and supervised testing**.

It is not yet a validated regulatory QSAR system, a safety-assessment service, or a production-grade confidential research platform. Scientific outputs must remain labelled as candidate evidence or endpoint-specific model results and must be reviewed by qualified researchers before use in decisions or publications.
