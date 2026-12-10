"""Provenance and consistency audit for researcher-supplied endpoint datasets.

This module performs data-quality checks only. It does not train a model,
infer hazard, or certify scientific validity.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from rdkit import Chem


def _text(value: Any) -> str:
    return str(value if value is not None else "").strip()


def _number(value: Any) -> float | None:
    raw = _text(value).replace(",", ".")
    if not raw:
        return None
    try:
        result = float(raw)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def audit_research_dataset(
    rows: list[dict[str, Any]],
    smiles_column: str,
    endpoint_column: str,
    *,
    endpoint_type: str = "binary",
    study_column: str | None = None,
    assay_column: str | None = None,
    unit_column: str | None = None,
    source_column: str | None = None,
) -> dict[str, Any]:
    """Audit structure validity, endpoint consistency and provenance completeness.

    The audit deliberately reports warnings rather than declaring a dataset
    scientifically valid. Repeated compounds across studies are flagged because
    random compound-level splitting can otherwise leak study-specific information.
    """
    if endpoint_type not in {"binary", "continuous"}:
        raise ValueError("Endpoint type must be 'binary' or 'continuous'.")
    if not rows:
        raise ValueError("The selected dataset contains no data rows.")
    if not smiles_column or not endpoint_column or smiles_column == endpoint_column:
        raise ValueError("Choose distinct, non-empty structure and endpoint columns.")

    selected = {
        name for name in (
            smiles_column, endpoint_column, study_column,
            assay_column, unit_column, source_column,
        ) if name
    }
    missing = selected - set(rows[0])
    if missing:
        raise ValueError(
            "Selected audit column(s) are missing: " + ", ".join(sorted(missing))
        )

    counts: dict[str, int] = defaultdict(int)
    by_compound: dict[str, list[dict[str, Any]]] = defaultdict(list)
    valid_rows: list[dict[str, Any]] = []

    for row_number, row in enumerate(rows, start=2):
        counts["input_rows"] += 1
        raw_smiles = _text(row.get(smiles_column))
        raw_endpoint = _text(row.get(endpoint_column))
        if not raw_smiles:
            counts["missing_smiles"] += 1
            continue
        molecule = Chem.MolFromSmiles(raw_smiles)
        if molecule is None:
            counts["invalid_smiles"] += 1
            continue
        if not raw_endpoint:
            counts["missing_endpoint"] += 1
            continue

        if endpoint_type == "continuous":
            endpoint_value = _number(raw_endpoint)
            if endpoint_value is None:
                counts["invalid_numeric_endpoint"] += 1
                continue
        else:
            endpoint_value = raw_endpoint.casefold()

        canonical = Chem.MolToSmiles(
            molecule, canonical=True, isomericSmiles=True
        )
        item = {
            "row_number": row_number,
            "canonical_smiles": canonical,
            "endpoint_value": endpoint_value,
            "study_id": _text(row.get(study_column)) if study_column else "",
            "assay": _text(row.get(assay_column)) if assay_column else "",
            "unit": _text(row.get(unit_column)) if unit_column else "",
            "source": _text(row.get(source_column)) if source_column else "",
        }
        valid_rows.append(item)
        by_compound[canonical].append(item)

        if study_column and not item["study_id"]:
            counts["rows_missing_study_id"] += 1
        if assay_column and not item["assay"]:
            counts["rows_missing_assay"] += 1
        if unit_column and not item["unit"]:
            counts["rows_missing_unit"] += 1
        if source_column and not item["source"]:
            counts["rows_missing_source"] += 1

    counts["valid_rows"] = len(valid_rows)
    counts["unique_compounds"] = len(by_compound)
    counts["duplicate_structure_rows"] = len(valid_rows) - len(by_compound)

    studies = {item["study_id"] for item in valid_rows if item["study_id"]}
    assays = {item["assay"] for item in valid_rows if item["assay"]}
    units = {item["unit"] for item in valid_rows if item["unit"]}
    sources = {item["source"] for item in valid_rows if item["source"]}
    counts["unique_studies"] = len(studies)
    counts["unique_assays"] = len(assays)
    counts["unique_units"] = len(units)
    counts["unique_sources"] = len(sources)

    compounds_multiple_studies = 0
    compounds_conflicting_labels = 0
    compounds_multiple_measurements = 0
    for compound_rows in by_compound.values():
        compound_studies = {
            item["study_id"] for item in compound_rows if item["study_id"]
        }
        endpoint_values = {item["endpoint_value"] for item in compound_rows}
        if len(compound_studies) > 1:
            compounds_multiple_studies += 1
        if endpoint_type == "binary" and len(endpoint_values) > 1:
            compounds_conflicting_labels += 1
        if endpoint_type == "continuous" and len(endpoint_values) > 1:
            compounds_multiple_measurements += 1

    counts["compounds_in_multiple_studies"] = compounds_multiple_studies
    counts["compounds_with_conflicting_binary_labels"] = compounds_conflicting_labels
    counts["compounds_with_multiple_measurements"] = compounds_multiple_measurements

    warnings: list[str] = []
    if counts["valid_rows"] == 0:
        warnings.append("No rows passed the basic structure and endpoint checks.")
    if not study_column:
        warnings.append(
            "No study/source grouping column was selected. Study-level overlap cannot be assessed."
        )
    elif counts["rows_missing_study_id"]:
        warnings.append(
            f"{counts['rows_missing_study_id']} valid row(s) have no study/source identifier."
        )
    if compounds_multiple_studies:
        warnings.append(
            f"{compounds_multiple_studies} compound(s) occur in more than one study. "
            "compound-level random splitting may leak study or compound information."
        )
    if endpoint_type == "binary" and compounds_conflicting_labels:
        warnings.append(
            f"{compounds_conflicting_labels} compound(s) have conflicting binary labels. "
            "review endpoint definitions, assay context and duplicate records."
        )
    if endpoint_type == "continuous" and compounds_multiple_measurements:
        warnings.append(
            f"{compounds_multiple_measurements} compound(s) have multiple numeric measurements. "
            "confirm whether they are valid replicates or distinct assay contexts before aggregation."
        )
    if assay_column and counts["rows_missing_assay"]:
        warnings.append(
            f"{counts['rows_missing_assay']} valid row(s) have no assay identifier."
        )
    if len(assays) > 1:
        warnings.append(
            f"The dataset contains {len(assays)} assay identifiers. Verify that they are harmonized."
        )
    if unit_column and counts["rows_missing_unit"]:
        warnings.append(
            f"{counts['rows_missing_unit']} valid row(s) have no measurement unit."
        )
    if len(units) > 1:
        warnings.append(
            f"The dataset contains {len(units)} units. The warning indicates the need to convert and document units before combining measurements."
        )
    if not source_column:
        warnings.append(
            "No publication/dataset source column was selected. Row-level source traceability is limited."
        )
    elif counts["rows_missing_source"]:
        warnings.append(
            f"{counts['rows_missing_source']} valid row(s) have no source reference."
        )
    if counts["invalid_smiles"]:
        warnings.append(f"{counts['invalid_smiles']} row(s) contain invalid molecular structures.")
    if counts["missing_smiles"]:
        warnings.append(f"{counts['missing_smiles']} row(s) have missing molecular structures.")
    if counts["missing_endpoint"]:
        warnings.append(f"{counts['missing_endpoint']} row(s) have missing endpoint values.")
    if counts["invalid_numeric_endpoint"]:
        warnings.append(
            f"{counts['invalid_numeric_endpoint']} row(s) have non-numeric or non-finite endpoint values."
        )

    return {
        "audit_version": "1.0",
        "endpoint_type": endpoint_type,
        "counts": dict(counts),
        "warnings": warnings,
        "status": "review_required" if warnings else "no_obvious_metadata_flags",
        "interpretation": (
            "This is an automated data-quality and provenance screen only. "
            "It does not establish endpoint harmonization, experimental validity, "
            "predictive performance, safety, or regulatory suitability."
        ),
    }
