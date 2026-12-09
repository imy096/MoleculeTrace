"""PDF evaluation report for endpoint-specific MoleculeTrace toxicity models."""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#17324D")
TEAL = colors.HexColor("#087E83")
LIGHT = colors.HexColor("#EEF4F7")
BORDER = colors.HexColor("#D8E1E8")
MID = colors.HexColor("#526273")


def _fonts():
    normal, bold = "MoleculeTrace-Tox-DejaVu", "MoleculeTrace-Tox-DejaVu-Bold"
    font_dir = Path(__file__).resolve().parents[2] / "assets" / "fonts"
    normal_path, bold_path = font_dir / "DejaVuSans.ttf", font_dir / "DejaVuSans-Bold.ttf"
    try:
        if normal_path.is_file() and bold_path.is_file():
            if normal not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(normal, str(normal_path)))
                pdfmetrics.registerFont(TTFont(bold, str(bold_path)))
                pdfmetrics.registerFontFamily(normal, normal=normal, bold=bold, italic=normal, boldItalic=bold)
            return normal, bold
    except Exception:
        pass
    return "Helvetica", "Helvetica-Bold"


def _p(value: Any, style: ParagraphStyle) -> Paragraph:
    text = "—" if value is None or str(value).strip() == "" else str(value)
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _fmt(value: Any) -> str:
    return "N/A" if value is None else f"{float(value):.4f}"


def build_toxicity_pdf_report(
    model_bundle: dict[str, Any], *, application_version: str = "0.9.7"
) -> bytes:
    """Build a review-oriented PDF for a trained model bundle."""
    normal, bold = _fonts()
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle("ToxTitle", parent=base["Title"], fontName=bold, fontSize=20, leading=25, textColor=NAVY, alignment=TA_LEFT, spaceAfter=3 * mm),
        "subtitle": ParagraphStyle("ToxSubtitle", parent=base["Normal"], fontName=normal, fontSize=8, leading=11, textColor=MID, spaceAfter=2 * mm),
        "h1": ParagraphStyle("ToxH1", parent=base["Heading1"], fontName=bold, fontSize=13, leading=16, textColor=NAVY, spaceBefore=4 * mm, spaceAfter=2 * mm),
        "body": ParagraphStyle("ToxBody", parent=base["BodyText"], fontName=normal, fontSize=8, leading=11, textColor=colors.HexColor("#243342"), spaceAfter=1.5 * mm),
        "small": ParagraphStyle("ToxSmall", parent=base["BodyText"], fontName=normal, fontSize=6.5, leading=8.5, textColor=MID),
        "cell": ParagraphStyle("ToxCell", parent=base["BodyText"], fontName=normal, fontSize=7, leading=9, textColor=colors.HexColor("#243342")),
        "cell_bold": ParagraphStyle("ToxCellBold", parent=base["BodyText"], fontName=bold, fontSize=7, leading=9, textColor=colors.white),
    }
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=15 * mm, leftMargin=15 * mm,
        topMargin=14 * mm, bottomMargin=15 * mm,
        title="MoleculeTrace Toxicity Model Evaluation",
        author="MoleculeTrace",
    )
    story = [
        _p("MoleculeTrace — Toxicity Model Evaluation", styles["title"]),
        _p(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Application version: {application_version}", styles["subtitle"]),
        HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=3 * mm),
    ]

    story.append(_p("Endpoint and dataset", styles["h1"]))
    metadata = [
        ["Endpoint", model_bundle.get("endpoint_name", "Unspecified endpoint")],
        ["Endpoint definition", model_bundle.get("endpoint_definition") or "Not supplied"],
        ["Dataset source", model_bundle.get("data_source") or "Not supplied"],
        ["Positive label", model_bundle.get("positive_label")],
        ["Negative label", model_bundle.get("negative_label")],
        ["CSV columns", f"SMILES: {model_bundle.get('smiles_column')}; label: {model_bundle.get('label_column')}"],
    ]
    meta_table = Table(
        [[_p(k, styles["cell"]), _p(v, styles["cell"])] for k, v in metadata],
        colWidths=[42 * mm, 138 * mm], hAlign="LEFT",
    )
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [meta_table, Spacer(1, 2 * mm)]

    counts = model_bundle.get("dataset_counts", {})
    story.append(_p("Curation summary", styles["h1"]))
    count_rows = [[_p("Quality-control item", styles["cell_bold"]), _p("Count", styles["cell_bold"])]]
    for key, value in counts.items():
        count_rows.append([_p(key.replace("_", " "), styles["cell"]), _p(value, styles["cell"])])
    count_table = LongTable(count_rows, colWidths=[145 * mm, 35 * mm], repeatRows=1)
    count_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [count_table, Spacer(1, 2 * mm)]

    story.append(_p("Model and evaluation design", styles["h1"]))
    parameters = model_bundle.get("model_parameters", {})
    design = [
        ["Model", model_bundle.get("model_type")],
        ["Parameters", ", ".join(f"{k}={v}" for k, v in parameters.items())],
        ["Feature representation", "Morgan radius-2 fingerprint (2048 bits) + selected RDKit descriptors"],
        ["Split", model_bundle.get("split_grouping_method") or model_bundle.get("split_strategy")],
        ["Train / calibration / test compounds", f"{model_bundle.get('train_size')} / {model_bundle.get('calibration_size')} / {model_bundle.get('test_size')}"],
        ["Random state", model_bundle.get("random_state")],
        ["Probability calibration", model_bundle.get("probability_calibration") or "Not recorded"],
    ]
    design_table = Table([[ _p(k, styles["cell"]), _p(v, styles["cell"]) ] for k, v in design], colWidths=[42 * mm, 138 * mm])
    design_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [design_table, Spacer(1, 2 * mm)]

    selection = model_bundle.get("model_selection") or {}
    candidate_results = selection.get("candidate_results") or []
    if candidate_results:
        story.append(_p("Cross-validated algorithm comparison and hyperparameter search", styles["h1"]))
        story.append(_p(
            f"Selection metric: {selection.get('selection_metric', 'cross-validated ROC-AUC')}  |  "
            f"Validation: {selection.get('cv_strategy', 'not recorded')}  |  "
            f"Folds: {selection.get('cv_folds', 'not recorded')}  |  "
            f"Rows in training partition: {selection.get('cv_training_rows', 'not recorded')}",
            styles["small"],
        ))
        comparison_rows = [[
            _p("Algorithm", styles["cell_bold"]),
            _p("CV ROC-AUC mean ± SD", styles["cell_bold"]),
            _p("Balanced accuracy", styles["cell_bold"]),
            _p("Average precision", styles["cell_bold"]),
            _p("Tuned parameters", styles["cell_bold"]),
        ]]
        for item in candidate_results:
            comparison_rows.append([
                _p(item.get("model"), styles["cell"]),
                _p(f"{item.get('cv_roc_auc_mean', 0):.3f} ± {item.get('cv_roc_auc_std', 0):.3f}", styles["cell"]),
                _p(_fmt(item.get("cv_balanced_accuracy_mean")), styles["cell"]),
                _p(_fmt(item.get("cv_average_precision_mean")), styles["cell"]),
                _p(", ".join(f"{key}={value}" for key, value in item.get("best_params", {}).items()), styles["small"]),
            ])
        comparison_table = LongTable(
            comparison_rows,
            colWidths=[31 * mm, 35 * mm, 29 * mm, 28 * mm, 57 * mm],
            repeatRows=1,
        )
        comparison_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [comparison_table, Spacer(1, 1.5 * mm)]
        story.append(_p(
            selection.get("interpretation_note") or
            "Cross-validation scores select algorithms and parameters; held-out and external data are needed for performance assessment.",
            styles["small"],
        ))

    story.append(_p("Held-out test metrics", styles["h1"]))
    metrics = model_bundle.get("metrics", {})
    baseline = model_bundle.get("baseline_metrics", {})
    metric_keys = [
        ("ROC-AUC", "roc_auc"), ("Average precision", "average_precision"),
        ("Balanced accuracy", "balanced_accuracy"), ("Accuracy", "accuracy"),
        ("Precision", "precision"), ("Sensitivity / recall", "recall_sensitivity"),
        ("Specificity", "specificity"), ("F1", "f1"),
        ("Matthews correlation coefficient", "mcc"), ("Brier score", "brier_score"),
    ]
    metric_rows = [[_p("Metric", styles["cell_bold"]), _p("Model", styles["cell_bold"]), _p("Dummy baseline", styles["cell_bold"])]]
    for label, key in metric_keys:
        metric_rows.append([_p(label, styles["cell"]), _p(_fmt(metrics.get(key)), styles["cell"]), _p(_fmt(baseline.get(key)), styles["cell"])])
    metric_table = LongTable(metric_rows, colWidths=[85 * mm, 47.5 * mm, 47.5 * mm], repeatRows=1)
    metric_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [metric_table, Spacer(1, 2 * mm)]

    conformal = model_bundle.get("conformal_metrics", {})
    if conformal:
        story.append(_p("Split-conformal prediction diagnostics", styles["h1"]))
        conformal_rows = [
            ["Target alpha", model_bundle.get("conformal_alpha")],
            ["Held-out empirical coverage", conformal.get("empirical_coverage")],
            ["Mean prediction-set size", conformal.get("mean_prediction_set_size")],
            ["Singleton prediction-set fraction", conformal.get("singleton_fraction")],
            ["Two-class (ambiguous) set fraction", conformal.get("two_class_set_fraction")],
            ["Empty-set fraction", conformal.get("empty_set_fraction")],
            ["Calibration class counts", model_bundle.get("calibration_class_counts")],
            ["Class-conditional thresholds", model_bundle.get("conformal_thresholds")],
        ]
        conformal_table = Table(
            [[_p(k, styles["cell"]), _p(v, styles["cell"])] for k, v in conformal_rows],
            colWidths=[65 * mm, 115 * mm], hAlign="LEFT",
        )
        conformal_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), LIGHT),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [conformal_table, Spacer(1, 1.5 * mm)]
        story.append(_p(
            "Coverage is measured on the held-out test partition. It is empirical evidence for this split, "
            "not a guarantee under chemical distribution shift; scaffold splits can violate exchangeability.",
            styles["small"],
        ))

    cm = metrics.get("confusion_matrix", {})
    story.append(_p("Confusion matrix (held-out test set)", styles["h1"]))
    cm_rows = [
        ["Actual / predicted", "Predicted negative", "Predicted positive"],
        ["Actual negative", cm.get("tn", 0), cm.get("fp", 0)],
        ["Actual positive", cm.get("fn", 0), cm.get("tp", 0)],
    ]
    cm_table = Table([[ _p(cell, styles["cell_bold"] if r == 0 else styles["cell"]) for cell in row ] for r, row in enumerate(cm_rows)], colWidths=[60 * mm, 60 * mm, 60 * mm])
    cm_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, 1), (0, -1), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [cm_table, Spacer(1, 2 * mm)]

    feature_rows = model_bundle.get("feature_importance", [])
    if feature_rows:
        story.append(_p("Global feature analysis", styles["h1"]))
        feature_table_rows = [[_p("Feature", styles["cell_bold"]), _p("Permutation balanced-accuracy drop", styles["cell_bold"]), _p("Training impurity importance", styles["cell_bold"])]]
        for row in feature_rows[:15]:
            feature_table_rows.append([
                _p(row.get("feature"), styles["cell"]),
                _p(_fmt(row.get("mean_balanced_accuracy_drop")), styles["cell"]),
                _p(_fmt(row.get("training_impurity_importance")), styles["cell"]),
            ])
        feature_table = LongTable(feature_table_rows, colWidths=[60 * mm, 60 * mm, 60 * mm], repeatRows=1)
        feature_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [feature_table, Spacer(1, 1.5 * mm), _p(model_bundle.get("feature_method_note"), styles["small"])]

    predictions = model_bundle.get("test_predictions", [])
    if predictions:
        story.append(_p("Held-out compound predictions", styles["h1"]))
        story.append(_p("The table is capped at the first 50 test records; the complete evaluation JSON contains all held-out predictions.", styles["small"]))
        pred_rows = [[_p("Canonical SMILES", styles["cell_bold"]), _p("True label", styles["cell_bold"]), _p("Positive-class score", styles["cell_bold"]), _p("Conformal set", styles["cell_bold"])]]
        for row in predictions[:50]:
            pred_rows.append([
                _p(row.get("smiles"), styles["small"]),
                _p(row.get("true_label"), styles["cell"]),
                _p(_fmt(row.get("model_score")), styles["cell"]),
                _p(row.get("conformal_prediction_set"), styles["cell"]),
            ])
        pred_table = LongTable(pred_rows, colWidths=[100 * mm, 22 * mm, 32 * mm, 26 * mm], repeatRows=1)
        pred_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story += [pred_table, Spacer(1, 2 * mm)]

    story.append(_p("Interpretation and limitations", styles["h1"]))
    limitations = (
        "This report documents an endpoint-specific model trained on researcher-supplied labels. "
        "The positive-class score is not a calibrated probability of harm. Ensemble-tree disagreement "
        "is not a calibrated uncertainty interval. The split-conformal prediction set is calibrated "
        "on a separate subset; its held-out coverage can deteriorate under chemical distribution shift. "
        "Nearest-neighbour similarity is a screening aid, "
        "not a validated applicability-domain boundary. Permutation feature analysis is a global "
        "model-behaviour summary, not causal attribution. A held-out scaffold split is internal "
        "validation and does not replace independent external validation. This report is not a "
        "regulatory QSAR assessment, safety determination or risk assessment. Expert review is required."
    )
    story.append(_p(limitations, styles["body"]))
    story.append(_p("Research context: Volkamer Lab work includes machine-learning toxic-endpoint prediction, reliability/applicability and interpretability (KnowTox). MoleculeTrace is an independent research-support application and is not affiliated with or endorsed by the Volkamer Lab.", styles["small"]))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.4)
        canvas.line(15 * mm, 11 * mm, A4[0] - 15 * mm, 11 * mm)
        canvas.setFont(normal, 7)
        canvas.setFillColor(MID)
        canvas.drawString(15 * mm, 7 * mm, "MoleculeTrace 0.9.7 | Research-support report — verify all results")
        canvas.drawRightString(A4[0] - 15 * mm, 7 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def build_external_validation_pdf_report(
    result: dict[str, Any], *, application_version: str = "0.9.7"
) -> bytes:
    """Build a review-oriented PDF for an independent external-validation run."""
    normal, bold = _fonts()
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle("ExternalTitle", parent=base["Title"], fontName=bold, fontSize=19, leading=24, textColor=NAVY, alignment=TA_LEFT, spaceAfter=3 * mm),
        "subtitle": ParagraphStyle("ExternalSubtitle", parent=base["Normal"], fontName=normal, fontSize=8, leading=11, textColor=MID, spaceAfter=2 * mm),
        "h1": ParagraphStyle("ExternalH1", parent=base["Heading1"], fontName=bold, fontSize=12.5, leading=15, textColor=NAVY, spaceBefore=4 * mm, spaceAfter=2 * mm),
        "body": ParagraphStyle("ExternalBody", parent=base["BodyText"], fontName=normal, fontSize=8, leading=10.5, textColor=colors.HexColor("#243342"), spaceAfter=1.5 * mm),
        "small": ParagraphStyle("ExternalSmall", parent=base["BodyText"], fontName=normal, fontSize=6.5, leading=8.5, textColor=MID),
        "cell": ParagraphStyle("ExternalCell", parent=base["BodyText"], fontName=normal, fontSize=6.5, leading=8, textColor=colors.HexColor("#243342")),
        "cell_bold": ParagraphStyle("ExternalCellBold", parent=base["BodyText"], fontName=bold, fontSize=6.5, leading=8, textColor=colors.white),
    }
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=13 * mm, leftMargin=13 * mm,
        topMargin=13 * mm, bottomMargin=15 * mm,
        title="MoleculeTrace Independent External Validation",
        author="MoleculeTrace",
    )
    story = [
        _p("MoleculeTrace — Independent External Validation", styles["title"]),
        _p(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Application version: {application_version}", styles["subtitle"]),
        HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=3 * mm),
        _p("Endpoint and provenance", styles["h1"]),
    ]
    metadata = [
        ["Endpoint", result.get("endpoint_name")],
        ["Endpoint definition", result.get("endpoint_definition") or "Not supplied"],
        ["External dataset source", result.get("data_source") or "Not supplied"],
        ["External positive / negative labels", f"{result.get('positive_label')} / {result.get('negative_label')}"],
        ["Model split used during development", result.get("split_grouping_method") or result.get("split_strategy")],
        ["Positive-class decision threshold", result.get("classification_threshold")],
    ]
    meta_table = Table(
        [[_p(k, styles["cell"]), _p(v, styles["cell"])] for k, v in metadata],
        colWidths=[53 * mm, 127 * mm], hAlign="LEFT",
    )
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [meta_table, Spacer(1, 2 * mm)]

    story.append(_p("External dataset curation", styles["h1"]))
    counts = result.get("counts", {})
    count_rows = [[_p("Curation item", styles["cell_bold"]), _p("Count", styles["cell_bold"])]]
    for key, value in counts.items():
        count_rows.append([_p(key.replace("_", " "), styles["cell"]), _p(value, styles["cell"])])
    count_table = LongTable(count_rows, colWidths=[145 * mm, 35 * mm], repeatRows=1)
    count_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [count_table, Spacer(1, 2 * mm)]

    story.append(_p("External held-out metrics", styles["h1"]))
    metrics = result.get("metrics", {})
    metric_names = [
        ("ROC-AUC", "roc_auc"), ("Average precision", "average_precision"),
        ("Balanced accuracy", "balanced_accuracy"), ("Accuracy", "accuracy"),
        ("Precision", "precision"), ("Sensitivity / recall", "recall_sensitivity"),
        ("Specificity", "specificity"), ("F1", "f1"),
        ("Matthews correlation coefficient", "mcc"), ("Brier score", "brier_score"),
    ]
    metric_rows = [[_p("Metric", styles["cell_bold"]), _p("External result", styles["cell_bold"])]]
    for label, key in metric_names:
        metric_rows.append([_p(label, styles["cell"]), _p(_fmt(metrics.get(key)), styles["cell"])])
    metric_table = LongTable(metric_rows, colWidths=[120 * mm, 60 * mm], repeatRows=1)
    metric_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [metric_table, Spacer(1, 2 * mm)]

    conformal = result.get("conformal_metrics") or {}
    if conformal:
        story.append(_p("Conformal prediction diagnostics", styles["h1"]))
        conformal_rows = [
            ["Target alpha", conformal.get("target_alpha")],
            ["Empirical external coverage", conformal.get("empirical_coverage")],
            ["Mean prediction-set size", conformal.get("mean_prediction_set_size")],
            ["Class-conditional coverage", conformal.get("class_conditional_coverage")],
        ]
        conf_table = Table(
            [[_p(k, styles["cell"]), _p(v, styles["cell"])] for k, v in conformal_rows],
            colWidths=[65 * mm, 115 * mm], hAlign="LEFT",
        )
        conf_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), LIGHT),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [conf_table, Spacer(1, 2 * mm)]

    similarity = result.get("similarity_summary") or {}
    story.append(_p("Nearest-training similarity summary", styles["h1"]))
    similarity_rows = [
        ["Compounds", similarity.get("n")],
        ["Mean / median", f"{similarity.get('mean')} / {similarity.get('median')}"],
        ["Minimum / maximum", f"{similarity.get('minimum')} / {similarity.get('maximum')}"],
        ["Fraction below selected threshold", similarity.get("fraction_below_threshold")],
        ["Selected threshold", similarity.get("threshold")],
    ]
    sim_table = Table(
        [[_p(k, styles["cell"]), _p(v, styles["cell"])] for k, v in similarity_rows],
        colWidths=[65 * mm, 115 * mm], hAlign="LEFT",
    )
    sim_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [sim_table, Spacer(1, 2 * mm)]

    predictions = result.get("results", [])
    if predictions:
        story.append(_p("Per-compound external predictions", styles["h1"]))
        story.append(_p(
            f"The PDF lists at most the first 50 of {len(predictions)} compounds. "
            "The CSV export contains all evaluated rows.",
            styles["small"],
        ))
        pred_rows = [[
            _p("Canonical SMILES", styles["cell_bold"]),
            _p("Observed", styles["cell_bold"]),
            _p("Predicted", styles["cell_bold"]),
            _p("Positive score", styles["cell_bold"]),
            _p("Nearest similarity", styles["cell_bold"]),
        ]]
        for item in predictions[:50]:
            pred_rows.append([
                _p(item.get("canonical_smiles"), styles["small"]),
                _p(item.get("observed_label"), styles["cell"]),
                _p(item.get("predicted_class"), styles["cell"]),
                _p(_fmt(item.get("positive_class_model_score")), styles["cell"]),
                _p(_fmt(item.get("nearest_training_similarity")), styles["cell"]),
            ])
        pred_table = LongTable(pred_rows, colWidths=[79 * mm, 25 * mm, 28 * mm, 24 * mm, 24 * mm], repeatRows=1)
        pred_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story += [pred_table, Spacer(1, 2 * mm)]

    story.append(_p("Interpretation and limitations", styles["h1"]))
    story.append(_p(result.get("interpretation_note") or "External evaluation depends on endpoint harmonization, assay comparability and dataset provenance.", styles["body"]))
    story.append(_p(
        "Exact canonical structures present in the model-development dataset were excluded. "
        "This does not guarantee study-level, assay-level, publication-level or scaffold-level independence. "
        "External metrics are estimates for this dataset, not proof of generalization or regulatory validity. "
        "The model score is not a calibrated probability of harm. Expert toxicology and cheminformatics review is required.",
        styles["body"],
    ))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.4)
        canvas.line(13 * mm, 11 * mm, A4[0] - 13 * mm, 11 * mm)
        canvas.setFont(normal, 7)
        canvas.setFillColor(MID)
        canvas.drawString(13 * mm, 7 * mm, "MoleculeTrace 0.9.7 | External validation — verify provenance and endpoint")
        canvas.drawRightString(A4[0] - 13 * mm, 7 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
