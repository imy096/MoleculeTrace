from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Any

from engine.chemistry.toxicity import parse_csv_bytes, prepare_binary_dataset, prepared_dataset_csv

PROJECT_FORMAT = "moleculetrace-research-model-project"
PROJECT_SCHEMA_VERSION = 1
MAX_PROJECT_BYTES = 100 * 1024 * 1024
MAX_DATASET_BYTES = 90 * 1024 * 1024
MAX_METADATA_BYTES = 1024 * 1024
_ALLOWED_MODELS = {
    "Auto (compare & tune all)",
    "Random Forest",
    "Extra Trees",
    "Logistic Regression",
    "Support Vector Machine",
    "HistGradientBoosting",
    "Gradient Boosting",
}


def _training_settings(model_bundle: dict[str, Any]) -> dict[str, Any]:
    """Return the minimal, JSON-safe settings required to reproduce a training run."""
    settings = {
        "endpoint_name": str(model_bundle.get("endpoint_name") or "Unspecified endpoint"),
        "endpoint_definition": str(model_bundle.get("endpoint_definition") or ""),
        "data_source": str(model_bundle.get("data_source") or ""),
        "split_strategy": str(model_bundle.get("split_strategy") or ""),
        "model_type": str(
            model_bundle.get("requested_model_type")
            or model_bundle.get("model_type")
            or "Random Forest"
        ),
        "test_size": float(model_bundle.get("test_size_requested", 0.25)),
        "calibration_size": float(model_bundle.get("calibration_size_requested", 0.15)),
        "conformal_alpha": float(model_bundle.get("conformal_alpha", 0.10)),
        "random_state": int(model_bundle.get("random_state", 42)),
        "positive_label": str(model_bundle.get("positive_label") or ""),
        "negative_label": str(model_bundle.get("negative_label") or ""),
        "source_smiles_column": str(model_bundle.get("smiles_column") or "smiles"),
        "source_label_column": str(model_bundle.get("label_column") or "label"),
        "study_column": str(model_bundle.get("study_column") or ""),
    }
    _validate_training_settings(settings)
    return settings


def _validate_training_settings(settings: dict[str, Any]) -> None:
    if settings["split_strategy"] not in {"scaffold", "similarity_cluster", "study", "random_stratified"}:
        raise ValueError("The saved project contains an unsupported evaluation split.")
    if settings["model_type"] not in _ALLOWED_MODELS:
        raise ValueError("The saved project contains an unsupported model selection setting.")
    if not 0.0 < settings["test_size"] < 0.5:
        raise ValueError("The saved project contains an invalid held-out test fraction.")
    if not 0.0 < settings["calibration_size"] < 0.5:
        raise ValueError("The saved project contains an invalid calibration fraction.")
    if not 0.01 <= settings["conformal_alpha"] <= 0.5:
        raise ValueError("The saved project contains an invalid conformal alpha.")
    if not 0 <= settings["random_state"] <= 2**32 - 1:
        raise ValueError("The saved project contains an invalid random seed.")
    if not settings["positive_label"] or not settings["negative_label"]:
        raise ValueError("The saved project is missing its positive or negative label.")
    if settings["positive_label"] == settings["negative_label"]:
        raise ValueError("The saved project uses identical positive and negative labels.")
    if not settings["source_smiles_column"] or not settings["source_label_column"]:
        raise ValueError("The saved project is missing its original dataset column names.")
    if settings["split_strategy"] == "study" and not settings.get("study_column"):
        raise ValueError("The saved study-level project is missing its study/publication column name.")
    for field in ("endpoint_name", "endpoint_definition", "data_source", "source_smiles_column", "source_label_column"):
        if len(settings[field]) > 10_000:
            raise ValueError(f"The saved project field {field} is too long.")


def create_model_project(
    prepared_dataset: dict[str, Any],
    model_bundle: dict[str, Any],
    *,
    app_version: str,
) -> bytes:
    """Create a portable, non-executable project archive that can reproduce training.

    The archive stores the curated canonical CSV and explicit training settings,
    not a Python pickle/joblib object. Restoring it re-runs training locally.
    """
    if not prepared_dataset.get("records"):
        raise ValueError("There is no curated dataset to save.")
    dataset_bytes = prepared_dataset_csv(prepared_dataset)
    if len(dataset_bytes) > MAX_DATASET_BYTES:
        raise ValueError("The curated dataset is too large for a model project archive.")
    settings = _training_settings(model_bundle)
    metadata = {
        "format": PROJECT_FORMAT,
        "schema_version": PROJECT_SCHEMA_VERSION,
        "application_version": str(app_version),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_file": "dataset.csv",
        "dataset_sha256": hashlib.sha256(dataset_bytes).hexdigest(),
        "curated_compounds": len(prepared_dataset["records"]),
        "dataset_counts": {
            str(key): int(value)
            for key, value in prepared_dataset.get("counts", {}).items()
        },
        "training": settings,
        "restore_mode": "retrain_from_curated_dataset",
        "security_note": (
            "This archive contains JSON and CSV only. It contains no executable Python "
            "pickle or joblib model. Restoring it validates the archive and retrains "
            "the model using the recorded settings."
        ),
    }
    metadata_bytes = json.dumps(
        metadata, ensure_ascii=False, sort_keys=True, indent=2
    ).encode("utf-8")
    if len(metadata_bytes) > MAX_METADATA_BYTES:
        raise ValueError("Model project metadata exceeds the allowed size.")

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr("project.json", metadata_bytes)
        archive.writestr("dataset.csv", dataset_bytes)
    result = output.getvalue()
    if len(result) > MAX_PROJECT_BYTES:
        raise ValueError("The model project archive exceeds the allowed size.")
    return result


def read_model_project(data: bytes) -> dict[str, Any]:
    """Validate a model project and rebuild its curated dataset without deserialization."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise ValueError("The selected model project is empty.")
    if len(data) > MAX_PROJECT_BYTES:
        raise ValueError("The selected model project exceeds the 100 MB size limit.")

    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            if len(infos) != 2 or sorted(names) != ["dataset.csv", "project.json"]:
                raise ValueError(
                    "Invalid model project: the archive must contain only project.json and dataset.csv."
                )
            if any(item.is_dir() for item in infos):
                raise ValueError("Invalid model project: directories are not permitted.")
            info_by_name = {item.filename: item for item in infos}
            if info_by_name["project.json"].file_size > MAX_METADATA_BYTES:
                raise ValueError("Model project metadata exceeds the allowed size.")
            if info_by_name["dataset.csv"].file_size > MAX_DATASET_BYTES:
                raise ValueError("The model project dataset exceeds the allowed size.")
            for item in infos:
                if item.compress_size == 0 and item.file_size > 0:
                    raise ValueError("Invalid model project compression metadata.")
                if item.compress_size and item.file_size / item.compress_size > 200:
                    raise ValueError("The model project contains an excessive compression ratio.")
            corrupt_member = archive.testzip()
            if corrupt_member is not None:
                raise ValueError(f"Model project integrity check failed for {corrupt_member}.")
            metadata_bytes = archive.read("project.json")
            dataset_bytes = archive.read("dataset.csv")
    except zipfile.BadZipFile as exc:
        raise ValueError("The selected file is not a valid MoleculeTrace model project.") from exc

    try:
        metadata = json.loads(metadata_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("The model project metadata is not valid UTF-8 JSON.") from exc
    if not isinstance(metadata, dict):
        raise ValueError("The model project metadata must be a JSON object.")
    if metadata.get("format") != PROJECT_FORMAT:
        raise ValueError("This file is not a supported MoleculeTrace model project.")
    if metadata.get("schema_version") != PROJECT_SCHEMA_VERSION:
        raise ValueError("This model project uses an unsupported schema version.")
    if metadata.get("dataset_file") != "dataset.csv":
        raise ValueError("The model project references an unsupported dataset file.")
    expected_digest = str(metadata.get("dataset_sha256") or "")
    actual_digest = hashlib.sha256(dataset_bytes).hexdigest()
    if not expected_digest or expected_digest != actual_digest:
        raise ValueError("The model project dataset checksum does not match its manifest.")

    settings = metadata.get("training")
    if not isinstance(settings, dict):
        raise ValueError("The model project is missing its training settings.")
    settings = dict(settings)
    settings.setdefault("study_column", "")
    _validate_training_settings(settings)

    headers, rows = parse_csv_bytes(dataset_bytes)
    required_columns = {"canonical_smiles", "raw_label"}
    if not required_columns.issubset(set(headers)):
        raise ValueError("The model project dataset is missing canonical_smiles or raw_label.")
    prepared = prepare_binary_dataset(
        rows,
        "canonical_smiles",
        "raw_label",
        settings["positive_label"],
        settings["negative_label"],
    )
    original_by_canonical = {
        str(row.get("canonical_smiles") or "").strip(): row
        for row in rows
    }
    for record in prepared["records"]:
        source_row = original_by_canonical.get(record["canonical_smiles"])
        if source_row is None:
            raise ValueError("The saved project is missing a curated source row.")
        record["original_smiles"] = str(
            source_row.get("original_smiles") or record["canonical_smiles"]
        )
        if "study_ids" in source_row:
            try:
                study_ids = json.loads(str(source_row.get("study_ids") or "[]"))
            except json.JSONDecodeError as exc:
                raise ValueError("The saved project contains invalid study-ID metadata.") from exc
            if not isinstance(study_ids, list) or any(not isinstance(value, str) for value in study_ids):
                raise ValueError("The saved project contains invalid study-ID metadata.")
            record["study_ids"] = sorted({value.strip() for value in study_ids if value.strip()})
        try:
            record["row_number"] = int(source_row.get("source_row") or record["row_number"])
        except (TypeError, ValueError):
            pass
    prepared["records"].sort(key=lambda record: record["row_number"])
    expected_compounds = metadata.get("curated_compounds")
    if not isinstance(expected_compounds, int) or expected_compounds != len(prepared["records"]):
        raise ValueError("The model project compound count does not match the curated dataset.")
    if prepared["counts"].get("invalid_smiles", 0):
        raise ValueError("The saved curated dataset contains invalid molecular structures.")
    original_counts = metadata.get("dataset_counts")
    if not isinstance(original_counts, dict) or any(
        not isinstance(value, int) or value < 0 for value in original_counts.values()
    ):
        raise ValueError("The model project contains invalid dataset quality-control counts.")
    if original_counts.get("valid_unique_compounds") != expected_compounds:
        raise ValueError("The saved quality-control counts do not match the curated dataset.")
    prepared["counts"] = dict(original_counts)
    prepared["smiles_column"] = settings["source_smiles_column"]
    prepared["label_column"] = settings["source_label_column"]
    prepared["study_column"] = settings.get("study_column") or None

    training_config = {
        "endpoint_name": settings["endpoint_name"],
        "endpoint_definition": settings["endpoint_definition"],
        "data_source": settings["data_source"],
        "split_strategy": settings["split_strategy"],
        "model_type": settings["model_type"],
        "test_size": settings["test_size"],
        "calibration_size": settings["calibration_size"],
        "conformal_alpha": settings["conformal_alpha"],
        "random_state": settings["random_state"],
    }
    return {
        "metadata": metadata,
        "prepared_dataset": prepared,
        "training_config": training_config,
    }
