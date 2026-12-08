"""MoleculeTrace session export helpers.

Session exports preserve source text segments, candidate procedures, and any
human review edits. They are portable JSON records, not a replacement for the
original publication when independently verifying source quotations.
"""
from __future__ import annotations

import json
from typing import Any

SESSION_SCHEMA_VERSION = "1.1"

MODEL_DEPENDENT_RESULT_KEYS = (
    "moleculetrace_toxicity_last_prediction_v090",
    "moleculetrace_toxicity_batch_results_v090",
    "moleculetrace_external_validation_result_v091",
    "moleculetrace_external_validation_digest_v091",
)


def clear_model_dependent_session_results(session_state: Any) -> None:
    """Remove predictions and external-validation outputs after a model is replaced.

    The fitted model and curated dataset are deliberately retained. Results from
    an older estimator must never be presented beside a newly trained estimator.
    """
    for key in MODEL_DEPENDENT_RESULT_KEYS:
        session_state.pop(key, None)



def restore_session_export(data: bytes) -> dict[str, Any] | None:
    """Return a valid MoleculeTrace session payload, otherwise ``None``."""
    try:
        payload = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return None

    if not isinstance(payload, dict):
        return None

    is_marked_export = payload.get("export_type") == "moleculetrace_session"
    is_legacy_export = (
        bool(payload.get("prototype_version"))
        and bool(payload.get("schema_version"))
        and isinstance(payload.get("segments"), list)
        and isinstance(payload.get("candidate_procedures"), list)
    )
    if not (is_marked_export or is_legacy_export):
        return None

    segments = payload.get("segments")
    procedures = payload.get("candidate_procedures")
    if not isinstance(segments, list) or not isinstance(procedures, list):
        return None
    if not segments:
        return None
    if any(not isinstance(item, dict) for item in segments):
        return None
    if any(not isinstance(item, dict) for item in procedures):
        return None

    return payload



def backfill_missing_structured_experiments(
    procedures: list[dict[str, Any]], segments: list[dict[str, Any]]
) -> int:
    """Backfill absent structured records from preserved source segments.

    Existing structured records and human review fields are never overwritten.
    Matching prefers the stable procedure ID and falls back to heading + source page
    for older exports whose IDs may differ after an extractor update.
    """
    if not procedures or not segments:
        return 0

    missing = [
        item for item in procedures
        if not isinstance(item.get("structured_experiment"), dict)
        or not item.get("structured_experiment")
    ]
    if not missing:
        return 0

    from .extraction.procedure_extractor import ENGINE_VERSION, extract_procedures

    fresh = extract_procedures(segments)
    by_id = {item.get("procedure_id"): item for item in fresh}
    by_heading_page = {
        (str(item.get("heading", "")).casefold(), item.get("source_page")): item
        for item in fresh
    }

    backfilled = 0
    for item in missing:
        match = by_id.get(item.get("procedure_id")) or by_heading_page.get(
            (str(item.get("heading", "")).casefold(), item.get("source_page"))
        )
        structured = match.get("structured_experiment") if match else None
        if isinstance(structured, dict) and structured:
            item["structured_experiment"] = structured
            item["structured_backfill_engine_version"] = ENGINE_VERSION
            backfilled += 1
    return backfilled



def _version_tuple(value: Any) -> tuple[int, ...] | None:
    """Parse a dotted numeric version without adding a packaging dependency."""
    import re

    parts = re.findall(r"\d+", str(value or ""))
    if not parts:
        return None
    return tuple(int(part) for part in parts[:4])


def refresh_structured_experiments_if_older(
    procedures: list[dict[str, Any]],
    segments: list[dict[str, Any]],
    stored_engine_version: str | None,
) -> int:
    """Refresh machine-generated structured records from an older engine.

    The prior structured record is retained in ``structured_experiment_previous``.
    Human review text, notes and review status are not touched. Newer or same-version
    sessions are never downgraded or reprocessed.
    """
    if not procedures or not segments:
        return 0

    from .extraction.procedure_extractor import ENGINE_VERSION, extract_procedures

    stored = _version_tuple(stored_engine_version)
    current = _version_tuple(ENGINE_VERSION)
    if stored is None or current is None or stored >= current:
        return 0

    fresh = extract_procedures(segments)
    by_id = {item.get("procedure_id"): item for item in fresh}
    by_heading_page = {
        (str(item.get("heading", "")).casefold(), item.get("source_page")): item
        for item in fresh
    }

    refreshed = 0
    for item in procedures:
        match = by_id.get(item.get("procedure_id")) or by_heading_page.get(
            (str(item.get("heading", "")).casefold(), item.get("source_page"))
        )
        new_structured = match.get("structured_experiment") if match else None
        if not isinstance(new_structured, dict) or not new_structured:
            continue
        previous = item.get("structured_experiment")
        if isinstance(previous, dict) and previous:
            item["structured_experiment_previous"] = previous
        item["structured_experiment"] = new_structured
        item["structured_reprocessed_from_engine_version"] = str(stored_engine_version)
        item["structured_reprocessed_engine_version"] = ENGINE_VERSION
        refreshed += 1
    return refreshed
