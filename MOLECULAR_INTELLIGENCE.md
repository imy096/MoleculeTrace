# Molecular Intelligence — feature branch

This module adds molecule-first workflows while preserving the visual design and five existing workspaces of MoleculeTrace 0.9.12.

## Structure discovery
- Reads explicitly labelled SMILES and InChI identifiers from source segments.
- Validates each candidate with RDKit.
- Canonicalises valid structures and consolidates duplicates while retaining source locations and context.
- Invalid candidates remain visible for human review.
- It does not infer molecular structures from chemical names, diagrams, reaction schemes or unlabelled prose.

## Structure algorithms
- Morgan radius-2, 2048-bit fingerprints.
- Pairwise Tanimoto similarity (bounded to 250 structures per run).
- Butina clustering from fingerprint distances.
- Bemis–Murcko scaffold grouping.
- RDKit descriptor profile and SMARTS-based functional-group screens.
- CSV export with canonical structures and source provenance.

These methods support structure organisation and similarity search. Similarity is not a prediction of biological activity or safety; SMARTS screens are not a complete chemical interpretation.

## Research physical-property models
Researchers may upload a curated CSV with molecular SMILES and one measured physical-property column. Supported endpoint labels are limited in the interface to water solubility (logS), melting point, boiling point, density, refractive index and experimental logP.

The model builder:
1. validates structures and finite numeric values;
2. removes duplicate canonical structures rather than silently aggregating replicates;
3. requires at least 40 unique structures and 8 scaffold/acyclic groups;
4. builds Morgan fingerprints plus selected RDKit descriptors;
5. compares Random Forest and Extra Trees using GroupKFold on the training partition;
6. reserves a scaffold-disjoint holdout and reports MAE, RMSE, R² and a median baseline;
7. displays nearest-training Tanimoto similarity and tree prediction spread for a query.

The selected model is fitted only on the training partition. The held-out test is not used for model selection. Tree spread is a model-dispersion indicator, not a calibrated prediction interval. A model that does not beat the median baseline is explicitly flagged and should not be used for prospective estimates. External validation and endpoint/units harmonisation remain necessary.

## Resource limits
- Up to 500 unique molecules for descriptor profiling.
- Up to 250 molecules for pairwise similarity and Butina clustering.
- Physical-property model training requires at least 40 unique valid structures and 8 distinct scaffold/acyclic groups.

## Current limitations
- Chemical names, images, spectra and reaction drawings are not resolved into molecular structures.
- The extraction regex focuses on explicitly labelled SMILES/InChI and can miss line-wrapped or malformed identifiers.
- No model weights or benchmark claims are bundled. Predictions require a researcher's own curated measurements.
- No toxicity, hazard, biological activity or safety prediction is offered by this feature.
