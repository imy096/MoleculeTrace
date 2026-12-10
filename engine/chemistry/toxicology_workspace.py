"""Streamlit UI for evidence-aware, endpoint-specific toxicology QSAR."""
from __future__ import annotations

import hashlib
from typing import Any

import streamlit as st

from engine.chemistry.model_selection import AUTO_MODEL, CLASSIFIER_NAMES
from engine.chemistry.toxicity import (
    alert_template_csv,
    dataset_template_csv,
    evaluate_external_dataset,
    evaluate_smarts_alerts,
    external_validation_csv,
    parse_alert_csv,
    parse_csv_bytes,
    predict_batch,
    predict_smiles,
    prediction_results_csv,
    prepare_binary_dataset,
    prepared_dataset_csv,
    toxicity_evidence_csv,
    toxicity_evidence_from_segments,
    train_toxicity_model,
)
from engine.chemistry.toxicity_regression import (
    REGRESSION_AUTO_MODEL,
    REGRESSION_MODEL_NAMES,
    evaluate_external_regression_dataset,
    predict_regression,
    prepare_regression_dataset,
    regression_dataset_csv,
    regression_prediction_csv,
    train_regression_model,
)
from engine.chemistry.research_validation import audit_research_dataset
from engine.chemistry.model_project import create_model_project, read_model_project
from engine.chemistry.regression_project import create_regression_project, read_regression_project
from engine.reports.toxicity_pdf_report import (
    build_external_validation_pdf_report,
    build_toxicity_pdf_report,
)


NONE = "— none —"


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def _metrics(metrics: dict[str, Any], fields: list[tuple[str, str]]) -> None:
    columns = st.columns(len(fields))
    for column, (label, key) in zip(columns, fields):
        column.metric(label, _fmt(metrics.get(key)))


def _read_csv(label: str, key: str):
    uploaded = st.file_uploader(label, type=["csv"], key=key)
    if uploaded is None:
        return None, None, None
    try:
        headers, rows = parse_csv_bytes(uploaded.getvalue())
        return uploaded, headers, rows
    except Exception as exc:
        st.error(f"CSV could not be read: {exc}")
        return uploaded, None, None


def _column(headers: list[str], label: str, key: str, preferred: str | None = None) -> str:
    index = headers.index(preferred) if preferred in headers else 0
    return st.selectbox(label, headers, index=index, key=key)


def _optional_column(headers: list[str], label: str, key: str) -> str | None:
    options = [NONE, *headers]
    selected = st.selectbox(label, options, key=key)
    return None if selected == NONE else selected


def _labels(rows: list[dict[str, str]], column: str) -> list[str]:
    return sorted({
        str(row.get(column) or "").strip()
        for row in rows
        if str(row.get(column) or "").strip()
    })


def _show_audit(
    rows: list[dict[str, str]],
    smiles_column: str,
    endpoint_column: str,
    endpoint_type: str,
    *,
    key_prefix: str,
) -> dict[str, Any]:
    st.markdown("#### Dataset provenance and quality audit")
    headers = list(rows[0].keys())
    a, b, c = st.columns(3)
    with a:
        study = _optional_column(headers, "Study / publication ID", f"{key_prefix}_study")
    with b:
        assay = _optional_column(headers, "Assay / protocol ID", f"{key_prefix}_assay")
    with c:
        unit = _optional_column(headers, "Measurement unit", f"{key_prefix}_unit") if endpoint_type == "continuous" else None
    source = _optional_column(headers, "Dataset / DOI source", f"{key_prefix}_source")
    audit = audit_research_dataset(
        rows,
        smiles_column,
        endpoint_column,
        endpoint_type=endpoint_type,
        study_column=study,
        assay_column=assay,
        unit_column=unit,
        source_column=source,
    )
    counts = audit.get("counts", {})
    st.caption(
        f"Audit status: {audit.get('status')} · "
        f"{counts.get('input_rows', 0)} rows · "
        f"{counts.get('unique_compounds', 0)} unique compounds · "
        f"{counts.get('unique_studies', 0)} studies"
    )
    if audit.get("warnings"):
        for warning in audit["warnings"]:
            st.warning(warning)
    else:
        st.success("No obvious metadata flags were detected. This is not scientific validation.")
    st.caption(audit.get("interpretation", ""))
    return {
        "result": audit,
        "study_column": study,
        "assay_column": assay,
        "unit_column": unit,
        "source_column": source,
    }


def _render_binary(app_version: str) -> None:
    st.markdown("### Binary endpoint QSAR")
    st.write(
        "Train a classifier for one clearly defined, experimentally labelled toxicology endpoint. "
        "The model learns from the dataset you provide. MoleculeTrace does not invent labels or bundle a universal toxicity model."
    )
    st.info(
        "Use one endpoint and one assay definition per model. A model score is an endpoint-specific research estimate, "
        "not a probability of real-world harm, a safety decision, or a regulatory classification."
    )
    st.markdown("Reference benchmark: [curated Ames mutagenicity dataset on Zenodo](https://zenodo.org/records/18937797). It is one bacterial mutagenicity endpoint, not a universal toxicity dataset. Check its licence, metadata, and assay definition before use.")
    st.download_button(
        "Download binary endpoint CSV template",
        dataset_template_csv(),
        "moleculetrace_binary_endpoint_template.csv",
        "text/csv",
        key="mt_tox_binary_template",
    )

    with st.expander("Restore a saved binary QSAR project", expanded=False):
        project_file = st.file_uploader("MoleculeTrace model project (.mtproject)", type=["mtproject"], key="mt_tox_binary_restore")
        if project_file is not None and st.button("Validate and retrain saved project", key="mt_tox_binary_restore_run"):
            for key in ("mt_tox_binary_bundle", "mt_tox_binary_prepared", "mt_tox_binary_prediction", "mt_tox_binary_batch_results"):
                st.session_state.pop(key, None)
            try:
                restored = read_model_project(project_file.getvalue())
                prepared = restored["prepared_dataset"]
                config = restored["training_config"]
                with st.spinner("Retraining from the validated curated dataset..."):
                    bundle = train_toxicity_model(prepared, **config)
                st.session_state["mt_tox_binary_prepared"] = prepared
                st.session_state["mt_tox_binary_bundle"] = bundle
                st.success("Project validated and model retrained. No executable model file was loaded.")
            except Exception as exc:
                st.error(f"Project restore failed: {exc}")

    uploaded, headers, rows = _read_csv("Upload an experimental binary endpoint CSV", "mt_tox_binary_dataset")
    if uploaded is not None and headers and rows:
        dataset_digest = hashlib.sha256(uploaded.getvalue()).hexdigest()
        if st.session_state.get("mt_tox_binary_dataset_digest") != dataset_digest:
            for key in ("mt_tox_binary_bundle", "mt_tox_binary_prepared", "mt_tox_binary_prediction", "mt_tox_binary_batch_results", "mt_tox_external_validation"):
                st.session_state.pop(key, None)
            st.session_state["mt_tox_binary_dataset_digest"] = dataset_digest
        left, right = st.columns(2)
        with left:
            smiles_column = _column(headers, "Molecular structure (SMILES)", "mt_tox_binary_smiles_col", "smiles")
        with right:
            label_column = _column(headers, "Experimental endpoint label", "mt_tox_binary_label_col", "endpoint_label")
        values = _labels(rows, label_column)
        if len(values) < 2:
            st.warning("The selected endpoint column must contain at least two distinct experimental labels.")
        else:
            default_positive = values.index("1") if "1" in values else len(values) - 1
            default_negative = values.index("0") if "0" in values else 0
            c1, c2 = st.columns(2)
            positive = c1.selectbox("Positive endpoint label", values, index=default_positive, key="mt_tox_binary_positive")
            negative = c2.selectbox("Negative endpoint label", values, index=default_negative, key="mt_tox_binary_negative")
            audit_meta = _show_audit(rows, smiles_column, label_column, "binary", key_prefix="mt_tox_binary_audit")
            st.markdown("#### Endpoint definition")
            endpoint_name = st.text_input("Endpoint name", placeholder="e.g. Ames mutagenicity", key="mt_tox_binary_endpoint")
            endpoint_definition = st.text_area(
                "Assay and endpoint definition",
                placeholder="Describe the assay, organism or cell system, exposure conditions, and experimental label rule.",
                key="mt_tox_binary_definition",
                height=90,
            )
            data_source = st.text_input("Primary dataset DOI / publication / URL", key="mt_tox_binary_source")
            c1, c2, c3 = st.columns(3)
            split_strategy = c1.selectbox(
                "Validation split",
                ["scaffold", "similarity_cluster", "study", "random_stratified"],
                format_func=lambda value: {
                    "scaffold": "Bemis–Murcko scaffold",
                    "similarity_cluster": "Morgan similarity clusters",
                    "study": "Study / publication groups",
                    "random_stratified": "Random stratified (less stringent)",
                }[value],
                key="mt_tox_binary_split",
            )
            model_type = c2.selectbox("Classifier", [AUTO_MODEL, *CLASSIFIER_NAMES], key="mt_tox_binary_model")
            seed = c3.number_input("Random seed", min_value=0, max_value=2**31 - 1, value=42, key="mt_tox_binary_seed")
            c1, c2, c3 = st.columns(3)
            test_size = c1.slider("Held-out test fraction", 0.10, 0.40, 0.25, 0.05, key="mt_tox_binary_test")
            calibration_size = c2.slider("Calibration fraction", 0.05, 0.30, 0.15, 0.05, key="mt_tox_binary_calibration")
            alpha = c3.select_slider("Conformal alpha", options=[0.05, 0.10, 0.15, 0.20, 0.25], value=0.10, key="mt_tox_binary_alpha")
            if positive == negative:
                st.error("Positive and negative endpoint labels must differ.")
            elif not endpoint_name.strip() or not endpoint_definition.strip() or not data_source.strip():
                st.warning("Enter the endpoint name, assay definition, and primary dataset source before training.")
            elif split_strategy == "study" and not audit_meta["study_column"]:
                st.warning("Choose a study/publication ID column in the audit section before using a study-level split.")
            elif st.button("Train and evaluate binary QSAR", type="primary", use_container_width=True, key="mt_tox_binary_train"):
                for key in ("mt_tox_binary_bundle", "mt_tox_binary_prepared", "mt_tox_binary_prediction", "mt_tox_binary_batch_results", "mt_tox_external_validation"):
                    st.session_state.pop(key, None)
                try:
                    prepared = prepare_binary_dataset(
                        rows, smiles_column, label_column, positive, negative,
                        study_column=audit_meta["study_column"],
                    )
                    with st.spinner("Comparing molecular classifiers and evaluating held-out compounds..."):
                        bundle = train_toxicity_model(
                            prepared,
                            endpoint_name=endpoint_name,
                            endpoint_definition=endpoint_definition,
                            data_source=data_source,
                            split_strategy=split_strategy,
                            model_type=model_type,
                            test_size=float(test_size),
                            calibration_size=float(calibration_size),
                            conformal_alpha=float(alpha),
                            random_state=int(seed),
                        )
                    st.session_state["mt_tox_binary_prepared"] = prepared
                    st.session_state["mt_tox_binary_bundle"] = bundle
                    st.session_state["mt_tox_binary_audit_result"] = audit_meta["result"]
                    st.session_state.pop("mt_tox_binary_prediction", None)
                    st.session_state.pop("mt_tox_binary_batch_results", None)
                    st.session_state.pop("mt_tox_external_validation", None)
                    st.success("Model training and held-out evaluation completed.")
                except Exception as exc:
                    st.error(f"Binary QSAR training could not be completed: {exc}")

    bundle = st.session_state.get("mt_tox_binary_bundle")
    prepared = st.session_state.get("mt_tox_binary_prepared")
    if not bundle:
        st.info("Upload an endpoint-labelled CSV and train a model to enable prediction.")
        return

    st.divider()
    st.markdown(f"### Current model · {bundle['endpoint_name']}")
    st.caption(
        f"{bundle['model_type']} · {bundle['split_grouping_method']} · "
        f"{bundle['train_size']} training / {bundle['calibration_size']} calibration / "
        f"{bundle['test_size']} untouched test compounds"
    )
    counts = bundle.get("dataset_counts", {})
    _metrics(
        {
            "unique": counts.get("valid_unique_compounds"),
            "positive": counts.get("positive_compounds"),
            "negative": counts.get("negative_compounds"),
            "scaffolds": counts.get("unique_scaffolds"),
        },
        [("Unique compounds", "unique"), ("Positive", "positive"), ("Negative", "negative"), ("Scaffolds", "scaffolds")],
    )
    st.markdown("#### Model comparison (development-training cross-validation)")
    st.dataframe(bundle["model_selection"].get("candidate_results", []), hide_index=True, use_container_width=True)
    if bundle["model_selection"].get("failures"):
        st.caption(f"Models skipped after fit errors: {bundle['model_selection']['failures']}")
    st.markdown("#### Untouched held-out test metrics")
    _metrics(
        bundle.get("metrics", {}),
        [("ROC-AUC", "roc_auc"), ("Balanced accuracy", "balanced_accuracy"), ("Average precision", "average_precision"), ("F1", "f1"), ("MCC", "mcc")],
    )
    with st.expander("Baseline, calibration and conformal diagnostics"):
        st.write("Prior baseline")
        st.json(bundle.get("baseline_metrics", {}))
        st.write("Conformal test coverage")
        st.json(bundle.get("conformal_metrics", {}))
        st.write("Permutation feature behaviour (not causal attribution)")
        st.dataframe(bundle.get("feature_importance", []), hide_index=True, use_container_width=True)

    if prepared:
        st.download_button(
            "Download curated binary dataset",
            prepared_dataset_csv(prepared),
            "moleculetrace_curated_binary_dataset.csv",
            "text/csv",
            key="mt_tox_binary_curated_export",
        )
        try:
            project_bytes = create_model_project(prepared, bundle, app_version=app_version)
            st.download_button(
                "Save reproducible QSAR project",
                project_bytes,
                "moleculetrace_binary_qsar.mtproject",
                "application/zip",
                key="mt_tox_binary_project_export",
            )
        except Exception as exc:
            st.warning(f"Project archive could not be created: {exc}")
    st.download_button(
        "Download model evaluation PDF",
        build_toxicity_pdf_report(bundle, application_version=app_version),
        "moleculetrace_binary_qsar_evaluation.pdf",
        "application/pdf",
        key="mt_tox_binary_pdf",
    )

    st.markdown("#### Single-molecule endpoint prediction")
    query = st.text_input("Query SMILES", key="mt_tox_binary_query", placeholder="Enter a valid SMILES")
    threshold_col, similarity_col = st.columns(2)
    threshold = threshold_col.slider("Positive-class decision threshold", 0.05, 0.95, 0.50, 0.05, key="mt_tox_binary_threshold")
    similarity = similarity_col.slider("Similarity screening reference", 0.0, 1.0, 0.50, 0.05, key="mt_tox_binary_similarity")
    if st.button("Predict selected endpoint", key="mt_tox_binary_predict_one"):
        st.session_state["mt_tox_binary_prediction"] = predict_smiles(
            bundle, query, similarity_threshold=float(similarity), classification_threshold=float(threshold)
        )
    prediction = st.session_state.get("mt_tox_binary_prediction")
    if prediction:
        if not prediction.get("valid"):
            st.error(prediction.get("error", "Invalid SMILES."))
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Positive-class model score", _fmt(prediction.get("model_score_positive_class"), 4))
            c2.metric("Predicted endpoint class", prediction.get("predicted_class", "—"))
            c3.metric("Nearest-training similarity", _fmt(prediction.get("nearest_training_similarity"), 3))
            st.write("Conformal prediction set:", prediction.get("conformal_prediction_set_labels", []))
            st.caption(prediction.get("similarity_screen", ""))
            st.caption(prediction.get("warning", ""))

    st.markdown("#### Batch prediction")
    batch_text = st.text_area("One SMILES per line", key="mt_tox_binary_batch_text", height=90)
    if st.button("Run binary batch prediction", key="mt_tox_binary_batch_run"):
        values = [line.strip() for line in batch_text.splitlines() if line.strip()]
        if values:
            st.session_state["mt_tox_binary_batch_results"] = predict_batch(
                bundle, values, similarity_threshold=float(similarity), classification_threshold=float(threshold)
            )
        else:
            st.warning("Enter at least one SMILES string.")
    batch = st.session_state.get("mt_tox_binary_batch_results")
    if batch:
        st.dataframe(batch, hide_index=True, use_container_width=True)
        st.download_button(
            "Download batch prediction CSV",
            prediction_results_csv(batch),
            "moleculetrace_binary_qsar_predictions.csv",
            "text/csv",
            key="mt_tox_binary_batch_export",
        )

    with st.expander("Independent external validation", expanded=False):
        external_file = st.file_uploader("Independent labelled external CSV", type=["csv"], key="mt_tox_external_csv")
        if external_file is not None:
            external_digest = hashlib.sha256(external_file.getvalue()).hexdigest()
            if st.session_state.get("mt_tox_external_dataset_digest") != external_digest:
                st.session_state.pop("mt_tox_external_validation", None)
                st.session_state["mt_tox_external_dataset_digest"] = external_digest
            try:
                ext_headers, ext_rows = parse_csv_bytes(external_file.getvalue())
                c1, c2 = st.columns(2)
                ext_smiles = _column(ext_headers, "External SMILES column", "mt_tox_ext_smiles", bundle.get("smiles_column"))
                ext_label = _column(ext_headers, "External endpoint label column", "mt_tox_ext_label", bundle.get("label_column"))
                ext_labels = _labels(ext_rows, ext_label)
                if len(ext_labels) >= 2:
                    pos_default = ext_labels.index(bundle["positive_label"]) if bundle["positive_label"] in ext_labels else len(ext_labels) - 1
                    neg_default = ext_labels.index(bundle["negative_label"]) if bundle["negative_label"] in ext_labels else 0
                    ext_positive = c1.selectbox("External positive label", ext_labels, index=pos_default, key="mt_tox_ext_positive")
                    ext_negative = c2.selectbox("External negative label", ext_labels, index=neg_default, key="mt_tox_ext_negative")
                    ext_source = st.text_input("External source / DOI", key="mt_tox_ext_source")
                    if st.button("Evaluate independent external dataset", key="mt_tox_ext_run"):
                        result = evaluate_external_dataset(
                            bundle, ext_rows, ext_smiles, ext_label, ext_positive, ext_negative, data_source=ext_source
                        )
                        st.session_state["mt_tox_external_validation"] = result
                else:
                    st.warning("The external dataset must contain both endpoint classes.")
            except Exception as exc:
                st.error(f"External validation failed: {exc}")
        external = st.session_state.get("mt_tox_external_validation")
        if external:
            _metrics(external.get("metrics", {}), [("ROC-AUC", "roc_auc"), ("Balanced accuracy", "balanced_accuracy"), ("Average precision", "average_precision"), ("F1", "f1")])
            st.dataframe(external.get("results", []), hide_index=True, use_container_width=True)
            st.download_button("Download external validation CSV", external_validation_csv(external), "moleculetrace_external_validation.csv", "text/csv", key="mt_tox_external_export")
            st.download_button("Download external validation PDF", build_external_validation_pdf_report(external, application_version=app_version), "moleculetrace_external_validation.pdf", "application/pdf", key="mt_tox_external_pdf")


def _render_regression(app_version: str) -> None:
    st.markdown("### Quantitative endpoint QSAR")
    st.write(
        "Train a separate regression model for one harmonized numeric endpoint and assay. "
        "Measurements are never unit-converted automatically."
    )
    st.download_button(
        "Download quantitative endpoint CSV template",
        b"compound_id,smiles,measurement,units,assay,study_id,source,doi\n,,,,,,,\n",
        "moleculetrace_quantitative_endpoint_template.csv",
        "text/csv",
        key="mt_tox_reg_template",
    )
    with st.expander("Restore a saved quantitative QSAR project", expanded=False):
        project_file = st.file_uploader("MoleculeTrace regression project (.mtregproject)", type=["mtregproject"], key="mt_tox_reg_restore")
        if project_file is not None and st.button("Validate and retrain saved regression project", key="mt_tox_reg_restore_run"):
            for key in ("mt_tox_reg_bundle", "mt_tox_reg_prepared", "mt_tox_reg_prediction", "mt_tox_reg_batch"):
                st.session_state.pop(key, None)
            try:
                restored = read_regression_project(project_file.getvalue())
                prepared = restored["prepared_dataset"]
                config = restored["training_config"]
                with st.spinner("Retraining from validated curated measurements..."):
                    bundle = train_regression_model(prepared, **config)
                st.session_state["mt_tox_reg_prepared"] = prepared
                st.session_state["mt_tox_reg_bundle"] = bundle
                st.success("Regression project validated and model retrained.")
            except Exception as exc:
                st.error(f"Regression project restore failed: {exc}")

    uploaded, headers, rows = _read_csv("Upload a numeric endpoint CSV", "mt_tox_reg_dataset")
    if uploaded is not None and headers and rows:
        dataset_digest = hashlib.sha256(uploaded.getvalue()).hexdigest()
        if st.session_state.get("mt_tox_reg_dataset_digest") != dataset_digest:
            for key in ("mt_tox_reg_bundle", "mt_tox_reg_prepared", "mt_tox_reg_prediction", "mt_tox_reg_batch", "mt_tox_reg_external_result"):
                st.session_state.pop(key, None)
            st.session_state["mt_tox_reg_dataset_digest"] = dataset_digest
        c1, c2 = st.columns(2)
        smiles_column = _column(headers, "Molecular structure (SMILES)", "mt_tox_reg_smiles", "smiles")
        value_column = _column(headers, "Numeric endpoint measurement", "mt_tox_reg_value")
        audit_meta = _show_audit(rows, smiles_column, value_column, "continuous", key_prefix="mt_tox_reg_audit")
        endpoint_name = st.text_input("Numeric endpoint name", placeholder="Enter one measured endpoint", key="mt_tox_reg_endpoint")
        endpoint_definition = st.text_area("Assay and endpoint definition", key="mt_tox_reg_definition", height=80)
        units = st.text_input("Measurement units (required)", key="mt_tox_reg_units")
        data_source = st.text_input("Primary dataset DOI / publication / URL", key="mt_tox_reg_source")
        c1, c2, c3 = st.columns(3)
        split_strategy = c1.selectbox(
            "Validation split", ["scaffold", "similarity_cluster", "random"],
            format_func=lambda value: {"scaffold": "Bemis–Murcko scaffold", "similarity_cluster": "Morgan similarity clusters", "random": "Random (less stringent)"}[value],
            key="mt_tox_reg_split",
        )
        model_type = c2.selectbox("Regressor", [REGRESSION_AUTO_MODEL, *REGRESSION_MODEL_NAMES], key="mt_tox_reg_model")
        transform = c3.selectbox("Target transform", ["none", "log10"], format_func=lambda value: "Original units" if value == "none" else "log10 (positive values only)", key="mt_tox_reg_transform")
        c1, c2, c3 = st.columns(3)
        test_size = c1.slider("Held-out test fraction", 0.10, 0.35, 0.20, 0.05, key="mt_tox_reg_test")
        calibration_size = c2.slider("Calibration fraction", 0.05, 0.25, 0.15, 0.05, key="mt_tox_reg_calibration")
        alpha = c3.select_slider("Conformal alpha", options=[0.05, 0.10, 0.15, 0.20, 0.25], value=0.10, key="mt_tox_reg_alpha")
        if not endpoint_name.strip() or not endpoint_definition.strip() or not units.strip() or not data_source.strip():
            st.warning("Enter the endpoint name, assay definition, measurement units, and primary dataset source before training.")
        elif st.button("Train and evaluate quantitative QSAR", type="primary", use_container_width=True, key="mt_tox_reg_train"):
            for key in ("mt_tox_reg_bundle", "mt_tox_reg_prepared", "mt_tox_reg_prediction", "mt_tox_reg_batch", "mt_tox_reg_external_result"):
                st.session_state.pop(key, None)
            try:
                prepared = prepare_regression_dataset(
                    rows, smiles_column, value_column, target_transform=transform,
                    minimum_compounds=24, minimum_scaffolds=4,
                )
                with st.spinner("Comparing quantitative molecular regressors..."):
                    bundle = train_regression_model(
                        prepared, endpoint_name=endpoint_name, units=units,
                        endpoint_definition=endpoint_definition, data_source=data_source,
                        split_strategy=split_strategy, model_type=model_type,
                        test_size=float(test_size), calibration_size=float(calibration_size),
                        conformal_alpha=float(alpha),
                    )
                st.session_state["mt_tox_reg_prepared"] = prepared
                st.session_state["mt_tox_reg_bundle"] = bundle
                st.session_state.pop("mt_tox_reg_prediction", None)
                st.session_state.pop("mt_tox_reg_batch", None)
                st.success("Quantitative model training and held-out evaluation completed.")
            except Exception as exc:
                st.error(f"Quantitative QSAR training could not be completed: {exc}")

    bundle = st.session_state.get("mt_tox_reg_bundle")
    prepared = st.session_state.get("mt_tox_reg_prepared")
    if not bundle:
        st.info("Upload at least 24 unique compounds across at least four scaffolds with one harmonized numeric endpoint.")
        return
    st.divider()
    st.markdown(f"### Current regression model · {bundle['endpoint_name']}")
    st.caption(
        f"{bundle['model_type']} · {bundle['split_grouping_method']} · "
        f"{bundle['train_size']} training / {bundle['calibration_size']} calibration / "
        f"{bundle['test_size']} untouched test compounds · Units: {bundle['units']}"
    )
    st.markdown("#### Model comparison (development-training cross-validation)")
    st.dataframe(bundle["model_selection"].get("candidate_results", []), hide_index=True, use_container_width=True)
    st.markdown("#### Untouched held-out test metrics")
    metrics = bundle.get("metrics_original_scale", bundle.get("metrics", {}))
    _metrics(metrics, [("MAE", "mae"), ("RMSE", "rmse"), ("R²", "r2"), ("Spearman r", "spearman_r")])
    with st.expander("Baseline and conformal interval diagnostics"):
        st.json(bundle.get("baseline_metrics_original_scale", bundle.get("baseline_metrics", {})))
        st.json(bundle.get("conformal_interval", {}))
    if prepared:
        st.download_button("Download curated numeric dataset", regression_dataset_csv(prepared), "moleculetrace_curated_numeric_endpoint.csv", "text/csv", key="mt_tox_reg_curated_export")
        try:
            project_bytes = create_regression_project(prepared, bundle, app_version=app_version)
            st.download_button("Save reproducible regression project", project_bytes, "moleculetrace_quantitative_qsar.mtregproject", "application/zip", key="mt_tox_reg_project_export")
        except Exception as exc:
            st.warning(f"Regression project archive could not be created: {exc}")

    st.markdown("#### Single-molecule quantitative prediction")
    query = st.text_input("Query SMILES", key="mt_tox_reg_query")
    similarity = st.slider("Similarity screening reference", 0.0, 1.0, 0.50, 0.05, key="mt_tox_reg_similarity")
    if st.button("Predict numeric endpoint", key="mt_tox_reg_predict"):
        st.session_state["mt_tox_reg_prediction"] = predict_regression(bundle, query, similarity_threshold=float(similarity))
    prediction = st.session_state.get("mt_tox_reg_prediction")
    if prediction:
        if not prediction.get("valid"):
            st.error(prediction.get("error", "Invalid SMILES."))
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Predicted endpoint", f"{_fmt(prediction.get('predicted_value'), 4)} {prediction.get('units', '')}")
            c2.metric("Nearest-training similarity", _fmt(prediction.get("nearest_training_similarity")))
            interval = prediction.get("interval")
            c3.metric("Conformal interval", f"{_fmt(interval.get('lower'), 3)} – {_fmt(interval.get('upper'), 3)}" if interval else "Unavailable")
            st.caption(prediction.get("applicability_domain_screen", ""))
            st.caption(prediction.get("warning", ""))

    st.markdown("#### Batch quantitative prediction")
    batch_text = st.text_area("One SMILES per line", key="mt_tox_reg_batch_text", height=90)
    if st.button("Run quantitative batch prediction", key="mt_tox_reg_batch_run"):
        values = [line.strip() for line in batch_text.splitlines() if line.strip()]
        st.session_state["mt_tox_reg_batch"] = [predict_regression(bundle, value, similarity_threshold=float(similarity)) for value in values]
    batch = st.session_state.get("mt_tox_reg_batch")
    if batch:
        st.dataframe(batch, hide_index=True, use_container_width=True)
        st.download_button("Download quantitative predictions CSV", regression_prediction_csv(batch), "moleculetrace_quantitative_predictions.csv", "text/csv", key="mt_tox_reg_batch_export")

    with st.expander("Independent external regression validation", expanded=False):
        external_file = st.file_uploader("Independent numeric endpoint CSV", type=["csv"], key="mt_tox_reg_external")
        if external_file is not None:
            external_digest = hashlib.sha256(external_file.getvalue()).hexdigest()
            if st.session_state.get("mt_tox_reg_external_dataset_digest") != external_digest:
                st.session_state.pop("mt_tox_reg_external_result", None)
                st.session_state["mt_tox_reg_external_dataset_digest"] = external_digest
            try:
                ext_headers, ext_rows = parse_csv_bytes(external_file.getvalue())
                ext_smiles = _column(ext_headers, "External SMILES", "mt_tox_reg_ext_smiles", bundle.get("smiles_column"))
                ext_value = _column(ext_headers, "External numeric endpoint", "mt_tox_reg_ext_value", bundle.get("value_column"))
                ext_source = st.text_input("External dataset source / DOI", key="mt_tox_reg_ext_source")
                if st.button("Evaluate external numeric dataset", key="mt_tox_reg_ext_run"):
                    external = evaluate_external_regression_dataset(
                        bundle, ext_rows, ext_smiles, ext_value, data_source=ext_source
                    )
                    st.session_state["mt_tox_reg_external_result"] = external
            except Exception as exc:
                st.error(f"External regression validation failed: {exc}")
        external = st.session_state.get("mt_tox_reg_external_result")
        if external:
            _metrics(external.get("metrics_original_scale", external.get("metrics", {})), [("MAE", "mae"), ("RMSE", "rmse"), ("R²", "r2"), ("Spearman r", "spearman_r")])
            st.dataframe(external.get("results", []), hide_index=True, use_container_width=True)


def _render_literature() -> None:
    st.markdown("### Toxicity evidence extracted from research literature")
    report = st.session_state.get("moleculetrace_document_report_v096") or {}
    evidence = report.get("toxicity_evidence") or []
    if not evidence:
        export_result = report.get("export_result") or {}
        segments = export_result.get("segments") or report.get("segments") or []
        if segments:
            evidence = toxicity_evidence_from_segments(
                segments,
                input_artifact_name=report.get("file_name") or export_result.get("file_name"),
                input_artifact_sha256=(
                    report.get("input_artifact_sha256")
                    or export_result.get("input_artifact_sha256")
                ),
            )
    if not report:
        st.info("Upload a paper in Document Intelligence first. Candidate evidence will appear here with page or source locations.")
        return
    st.caption(f"Source document: {report.get('file_name', 'Current research document')}")
    artifact_sha256 = report.get("input_artifact_sha256") or (report.get("export_result") or {}).get("input_artifact_sha256")
    if artifact_sha256:
        st.caption(f"Input artifact SHA-256: {artifact_sha256}")
    if not evidence:
        st.warning("No supported endpoint terms or toxicity-keyword mentions were detected by the current transparent rule-based extractor.")
        return
    st.metric("Candidate evidence records", len(evidence))
    compound_only = st.checkbox(
        "Show only records with a recognized chemical-name mention",
        value=True,
        key="mt_tox_literature_compound_only",
        help="The current chemical-name dictionary is curated and incomplete. This filter does not identify every molecule in a paper.",
    )
    visible_evidence = [item for item in evidence if item.get("candidate_compounds")] if compound_only else evidence
    if visible_evidence:
        st.dataframe(visible_evidence, hide_index=True, use_container_width=True)
    else:
        st.warning("No recognized chemical names were linked to the toxicity-related sentences. Turn off the filter to review endpoint-only evidence.")
    for index, item in enumerate(visible_evidence[:30]):
        label = f"{item.get('endpoint')} · {item.get('source_location')}"
        with st.expander(label):
            st.write(item.get("quote", ""))
            st.caption(f"{item.get('evidence_type')} · value association: {item.get('value_association')}")
    st.download_button(
        "Download source-linked toxicity evidence CSV",
        toxicity_evidence_csv(evidence),
        "moleculetrace_literature_toxicity_evidence.csv",
        "text/csv",
        key="mt_tox_literature_export",
    )
    st.warning(
        "These are candidate endpoint and keyword mentions, not verified compound-to-endpoint records. "
        "The extractor does not resolve which named molecule a reported value belongs to or decide whether the result indicates toxicity."
    )


def _render_alerts() -> None:
    st.markdown("### Source-attributed structural alert review")
    st.write(
        "Upload a SMARTS alert table with checked definitions and references. MoleculeTrace does not ship an authoritative or unvalidated toxicophore list."
    )
    st.download_button(
        "Download blank SMARTS alert template",
        alert_template_csv(),
        "moleculetrace_smarts_alert_template.csv",
        "text/csv",
        key="mt_tox_alert_template",
    )
    alert_file = st.file_uploader("Upload source-attributed SMARTS CSV", type=["csv"], key="mt_tox_alert_csv")
    if alert_file is not None:
        alert_digest = hashlib.sha256(alert_file.getvalue()).hexdigest()
        if st.session_state.get("mt_tox_alert_dataset_digest") != alert_digest:
            st.session_state.pop("mt_tox_alert_results", None)
            st.session_state["mt_tox_alert_dataset_digest"] = alert_digest
    query = st.text_input("Molecule SMILES", key="mt_tox_alert_query")
    if alert_file is not None and st.button("Review structural alerts", key="mt_tox_alert_run"):
        try:
            st.session_state["mt_tox_alert_results"] = evaluate_smarts_alerts(query, parse_alert_csv(alert_file.getvalue()))
        except Exception as exc:
            st.error(f"Structural alert review failed: {exc}")
    results = st.session_state.get("mt_tox_alert_results")
    if results:
        st.dataframe(results, hide_index=True, use_container_width=True)
        st.caption("A SMARTS match is a structural flag for expert review, not proof of toxicity.")


def render_toxicology_workspace(app_version: str) -> None:
    st.markdown('<div class="mt-page-kicker">TOXICOLOGY / LITERATURE / QSAR</div>', unsafe_allow_html=True)
    st.subheader("Toxicology AI")
    st.write(
        "Extract source-linked toxicity evidence, audit experimental endpoint datasets, train binary and quantitative QSAR models, "
        "and evaluate structures against a trained, endpoint-specific model."
    )
    st.info(
        "No pre-trained universal model is bundled. Training requires researcher-supplied experimental labels or measurements. "
        "Model estimates are not experimental results, safety determinations, or regulatory classifications."
    )
    tabs = st.tabs(["Binary QSAR", "Quantitative QSAR", "Literature evidence", "Structural alerts"])
    with tabs[0]:
        _render_binary(app_version)
    with tabs[1]:
        _render_regression(app_version)
    with tabs[2]:
        _render_literature()
    with tabs[3]:
        _render_alerts()
