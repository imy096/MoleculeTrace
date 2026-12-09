"""Safe, versioned, reproducible regression project archives (CSV + JSON only)."""
from __future__ import annotations

import hashlib
import io
import json
import math
import zipfile
from datetime import datetime, timezone
from typing import Any

from engine.chemistry.toxicity import parse_csv_bytes
from engine.chemistry.toxicity_regression import (
    REGRESSION_AUTO_MODEL,
    REGRESSION_MODEL_NAMES,
    prepare_regression_dataset,
    regression_dataset_csv,
)

PROJECT_FORMAT = "moleculetrace-quantitative-regression-project"
PROJECT_SCHEMA_VERSION = 1
MAX_PROJECT_BYTES = 100 * 1024 * 1024
MAX_DATASET_BYTES = 90 * 1024 * 1024
MAX_METADATA_BYTES = 1024 * 1024
_ALLOWED_MODELS = {REGRESSION_AUTO_MODEL, *REGRESSION_MODEL_NAMES}


def _training_settings(bundle: dict[str, Any]) -> dict[str, Any]:
    settings = {
        "endpoint_name": str(bundle.get("endpoint_name") or "Unspecified endpoint"),
        "endpoint_definition": str(bundle.get("endpoint_definition") or ""),
        "units": str(bundle.get("units") or ""),
        "data_source": str(bundle.get("data_source") or ""),
        "split_strategy": str(bundle.get("split_strategy") or ""),
        "model_type": str(bundle.get("requested_model_type") or bundle.get("model_type") or REGRESSION_AUTO_MODEL),
        "target_transform": str(bundle.get("target_transform") or "none"),
        "test_size": float(bundle.get("test_size_requested", 0.20)),
        "calibration_size": float(bundle.get("calibration_size_requested", 0.15)),
        "conformal_alpha": float(bundle.get("conformal_alpha", 0.10)),
        "random_state": int(bundle.get("random_state", 42)),
        "source_smiles_column": str(bundle.get("smiles_column") or "smiles"),
        "source_value_column": str(bundle.get("value_column") or "measurement"),
    }
    _validate_settings(settings)
    return settings


def _validate_settings(settings: dict[str, Any]) -> None:
    if settings["split_strategy"] not in {"scaffold", "similarity_cluster", "random"}:
        raise ValueError("The regression project contains an unsupported evaluation split.")
    if settings["model_type"] not in _ALLOWED_MODELS:
        raise ValueError("The regression project contains an unsupported model selection setting.")
    if settings["target_transform"] not in {"none", "log10"}:
        raise ValueError("The regression project contains an unsupported target transform.")
    if not settings["units"].strip():
        raise ValueError("The regression project is missing measurement units.")
    if not 0.05 <= settings["test_size"] <= 0.4:
        raise ValueError("The regression project contains an invalid test fraction.")
    if not 0.05 <= settings["calibration_size"] <= 0.3:
        raise ValueError("The regression project contains an invalid calibration fraction.")
    if settings["test_size"] + settings["calibration_size"] >= 0.6:
        raise ValueError("The regression project test and calibration fractions are too large.")
    if not 0.01 <= settings["conformal_alpha"] <= 0.5:
        raise ValueError("The regression project contains an invalid conformal alpha.")
    if not 0 <= settings["random_state"] <= 2**32 - 1:
        raise ValueError("The regression project contains an invalid random seed.")
    for field in ("endpoint_name", "endpoint_definition", "units", "data_source", "source_smiles_column", "source_value_column"):
        if not settings[field] or len(settings[field]) > 10_000:
            raise ValueError(f"The regression project field {field} is empty or too long.")


def create_regression_project(
    prepared: dict[str, Any],
    bundle: dict[str, Any],
    *,
    app_version: str,
) -> bytes:
    """Store curated measurements and training settings, never executable model objects."""
    if not prepared.get("records"):
        raise ValueError("There is no curated regression dataset to save.")
    dataset_bytes = regression_dataset_csv(prepared)
    if len(dataset_bytes) > MAX_DATASET_BYTES:
        raise ValueError("The curated regression dataset exceeds the archive size limit.")
    settings = _training_settings(bundle)
    metadata = {
        "format": PROJECT_FORMAT,
        "schema_version": PROJECT_SCHEMA_VERSION,
        "application_version": str(app_version),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_file": "dataset.csv",
        "dataset_sha256": hashlib.sha256(dataset_bytes).hexdigest(),
        "curated_compounds": len(prepared["records"]),
        "dataset_counts": {
            str(key): int(value) for key, value in prepared.get("counts", {}).items()
        },
        "training": settings,
        "restore_mode": "retrain_from_curated_measurements",
        "security_note": (
            "This archive contains JSON and CSV only. It contains no executable Python "
            "pickle or joblib object. Restoring validates the archive and repeats training."
        ),
    }
    metadata_bytes = json.dumps(metadata, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    if len(metadata_bytes) > MAX_METADATA_BYTES:
        raise ValueError("Regression project metadata exceeds the size limit.")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr("project.json", metadata_bytes)
        archive.writestr("dataset.csv", dataset_bytes)
    result = output.getvalue()
    if len(result) > MAX_PROJECT_BYTES:
        raise ValueError("The regression project archive exceeds 100 MB.")
    return result


def read_regression_project(data: bytes) -> dict[str, Any]:
    """Validate a regression project and reconstruct its curated dataset without deserialization."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise ValueError("The selected regression project is empty.")
    if len(data) > MAX_PROJECT_BYTES:
        raise ValueError("The selected regression project exceeds 100 MB.")
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
            infos = archive.infolist()
            if len(infos) != 2 or sorted(item.filename for item in infos) != ["dataset.csv", "project.json"]:
                raise ValueError("Invalid regression project: only project.json and dataset.csv are allowed.")
            if any(item.is_dir() for item in infos):
                raise ValueError("Directories are not permitted in a regression project.")
            info = {item.filename: item for item in infos}
            if info["project.json"].file_size > MAX_METADATA_BYTES or info["dataset.csv"].file_size > MAX_DATASET_BYTES:
                raise ValueError("A regression project member exceeds its size limit.")
            for item in infos:
                if item.compress_size == 0 and item.file_size > 0:
                    raise ValueError("Invalid regression project compression metadata.")
                if item.compress_size and item.file_size / item.compress_size > 200:
                    raise ValueError("The regression project compression ratio is excessive.")
            corrupt = archive.testzip()
            if corrupt is not None:
                raise ValueError(f"Regression project integrity check failed for {corrupt}.")
            metadata_bytes = archive.read("project.json")
            dataset_bytes = archive.read("dataset.csv")
    except zipfile.BadZipFile as exc:
        raise ValueError("The selected file is not a valid MoleculeTrace regression project.") from exc

    try:
        metadata = json.loads(metadata_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Regression project metadata is not valid UTF-8 JSON.") from exc
    if not isinstance(metadata, dict):
        raise ValueError("Regression project metadata must be a JSON object.")
    if metadata.get("format") != PROJECT_FORMAT or metadata.get("schema_version") != PROJECT_SCHEMA_VERSION:
        raise ValueError("Unsupported MoleculeTrace regression project format or schema.")
    if metadata.get("dataset_file") != "dataset.csv":
        raise ValueError("The regression project references an unsupported dataset member.")
    if hashlib.sha256(dataset_bytes).hexdigest() != metadata.get("dataset_sha256"):
        raise ValueError("The regression project dataset checksum does not match its manifest.")

    settings = metadata.get("training")
    if not isinstance(settings, dict):
        raise ValueError("The regression project is missing its training settings.")
    settings = dict(settings)
    _validate_settings(settings)

    headers, rows = parse_csv_bytes(dataset_bytes)
    required = {"canonical_smiles", "raw_target", "original_smiles"}
    if not required.issubset(set(headers)):
        raise ValueError("The regression project dataset is missing required structure or measurement columns.")
    prepared = prepare_regression_dataset(
        rows,
        "canonical_smiles",
        "raw_target",
        target_transform=settings["target_transform"],
        minimum_compounds=24,
        minimum_scaffolds=4,
    )
    source_by_canonical = {str(row.get("canonical_smiles") or "").strip(): row for row in rows}
    for record in prepared["records"]:
        source = source_by_canonical.get(record["canonical_smiles"])
        if source is None:
            raise ValueError("The regression project is missing a curated source record.")
        record["original_smiles"] = str(source.get("original_smiles") or record["canonical_smiles"])
        try:
            record["row_number"] = int(source.get("source_row") or record["row_number"])
        except (TypeError, ValueError):
            pass
        if source.get("model_scale_target") not in (None, ""):
            saved_model_target = source.get("model_scale_target")
            try:
                saved_model_target = float(saved_model_target)
            except (TypeError, ValueError) as exc:
                raise ValueError("The saved regression project has an invalid model-scale target.") from exc
            expected_model_target = (
                math.log10(record["raw_target"])
                if settings["target_transform"] == "log10"
                else float(record["raw_target"])
            )
            if not math.isfinite(saved_model_target) or not math.isclose(
                saved_model_target, expected_model_target, rel_tol=1e-10, abs_tol=1e-12
            ):
                raise ValueError("The saved model-scale target does not match its original-unit measurement and transform.")
            record["target"] = saved_model_target
        for field in ("replicate_count", "replicate_min", "replicate_max", "replicate_sd"):
            try:
                if source.get(field) not in (None, ""):
                    record[field] = int(source[field]) if field == "replicate_count" else float(source[field])
            except (TypeError, ValueError):
                raise ValueError(f"The saved regression project has an invalid {field} value.")
    prepared["records"].sort(key=lambda item: item["row_number"])

    expected_count = metadata.get("curated_compounds")
    if not isinstance(expected_count, int) or expected_count != len(prepared["records"]):
        raise ValueError("The regression project compound count does not match the curated dataset.")
    original_counts = metadata.get("dataset_counts")
    if not isinstance(original_counts, dict) or any(not isinstance(v, int) or v < 0 for v in original_counts.values()):
        raise ValueError("The regression project contains invalid curation counts.")
    if original_counts.get("valid_unique_compounds") != expected_count:
        raise ValueError("The regression project curation counts do not match its dataset.")
    prepared["counts"] = dict(original_counts)
    prepared["smiles_column"] = settings["source_smiles_column"]
    prepared["value_column"] = settings["source_value_column"]

    config = {
        "endpoint_name": settings["endpoint_name"],
        "endpoint_definition": settings["endpoint_definition"],
        "units": settings["units"],
        "data_source": settings["data_source"],
        "split_strategy": settings["split_strategy"],
        "model_type": settings["model_type"],
        "test_size": settings["test_size"],
        "calibration_size": settings["calibration_size"],
        "conformal_alpha": settings["conformal_alpha"],
        "random_state": settings["random_state"],
    }
    return {"metadata": metadata, "prepared_dataset": prepared, "training_config": config}
