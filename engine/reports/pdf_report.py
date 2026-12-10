"""Create source-linked, review-oriented PDF and CSV exports for MoleculeTrace.

The report is a faithful presentation of the extractor's candidate records. It
never upgrades a rule-based match into a verified scientific fact.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


_NAVY = colors.HexColor("#17324D")
_TEAL = colors.HexColor("#087E83")
_LIGHT = colors.HexColor("#EEF4F7")
_PALE_TEAL = colors.HexColor("#E8F4F3")
_MID = colors.HexColor("#526273")
_BORDER = colors.HexColor("#D8E1E8")
_AMBER = colors.HexColor("#FFF5DE")
_RED = colors.HexColor("#FCEBE9")


def _register_fonts() -> tuple[str, str, str]:
    """Register bundled Unicode fonts for Greek letters and scientific symbols."""
    normal_name = "MoleculeTrace-DejaVu"
    bold_name = "MoleculeTrace-DejaVu-Bold"
    italic_name = "MoleculeTrace-DejaVu-Italic"
    try:
        font_dir = Path(__file__).resolve().parents[2] / "assets" / "fonts"
        normal_path = font_dir / "DejaVuSans.ttf"
        bold_path = font_dir / "DejaVuSans-Bold.ttf"
        italic_path = font_dir / "DejaVuSans-Oblique.ttf"
        if all(path.is_file() for path in (normal_path, bold_path, italic_path)):
            if normal_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(normal_name, str(normal_path)))
                pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
                pdfmetrics.registerFont(TTFont(italic_name, str(italic_path)))
                pdfmetrics.registerFontFamily(
                    normal_name, normal=normal_name, bold=bold_name,
                    italic=italic_name, boldItalic=bold_name,
                )
            return normal_name, bold_name, italic_name

        # Backward-compatible fallback for older installations without the
        # bundled font assets. Vera is portable but has limited Greek coverage.
        if normal_name not in pdfmetrics.getRegisteredFontNames():
            reportlab_font_dir = Path(__import__("reportlab").__file__).resolve().parent / "fonts"
            pdfmetrics.registerFont(TTFont(normal_name, str(reportlab_font_dir / "Vera.ttf")))
            pdfmetrics.registerFont(TTFont(bold_name, str(reportlab_font_dir / "VeraBd.ttf")))
            pdfmetrics.registerFont(TTFont(italic_name, str(reportlab_font_dir / "VeraIt.ttf")))
        return normal_name, bold_name, italic_name
    except Exception:
        return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


def _text(value: Any) -> str:
    if value is None:
        return "—"
    return str(value).strip() or "—"


def _paragraph(value: Any, style: ParagraphStyle) -> Paragraph:
    raw = _text(value)
    safe = escape(raw).replace("\r\n", "\n").replace("\r", "\n")
    safe = safe.replace("\n", "<br/>").replace("\t", "&nbsp;&nbsp;&nbsp;&nbsp;")
    return Paragraph(safe, style)


def _styles() -> dict[str, ParagraphStyle]:
    normal, bold, italic = _register_fonts()
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "MTTitle", parent=base["Title"], fontName=bold, fontSize=23,
            leading=28, textColor=_NAVY, alignment=TA_LEFT, spaceAfter=5 * mm,
        ),
        "subtitle": ParagraphStyle(
            "MTSubtitle", parent=base["Normal"], fontName=normal, fontSize=9,
            leading=13, textColor=_MID, spaceAfter=2 * mm,
        ),
        "h1": ParagraphStyle(
            "MTH1", parent=base["Heading1"], fontName=bold, fontSize=15,
            leading=19, textColor=_NAVY, spaceBefore=5 * mm, spaceAfter=2.5 * mm,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "MTH2", parent=base["Heading2"], fontName=bold, fontSize=10.5,
            leading=14, textColor=_TEAL, spaceBefore=3 * mm, spaceAfter=1.5 * mm,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "MTBody", parent=base["BodyText"], fontName=normal, fontSize=8.4,
            leading=12, textColor=colors.HexColor("#243342"), spaceAfter=2 * mm,
            splitLongWords=1,
        ),
        "small": ParagraphStyle(
            "MTSmall", parent=base["BodyText"], fontName=normal, fontSize=7.2,
            leading=9.5, textColor=_MID, splitLongWords=1,
        ),
        "table": ParagraphStyle(
            "MTTable", parent=base["BodyText"], fontName=normal, fontSize=6.8,
            leading=8.8, textColor=colors.HexColor("#243342"), splitLongWords=1,
        ),
        "table_bold": ParagraphStyle(
            "MTTableBold", parent=base["BodyText"], fontName=bold, fontSize=6.8,
            leading=8.8, textColor=_NAVY, splitLongWords=1,
        ),
        "table_header": ParagraphStyle(
            "MTTableHeader", parent=base["BodyText"], fontName=bold, fontSize=6.8,
            leading=8.8, textColor=colors.white, splitLongWords=1,
        ),
        "mono": ParagraphStyle(
            "MTMono", parent=base["Code"], fontName=normal, fontSize=7.7,
            leading=10.5, textColor=colors.HexColor("#243342"),
            backColor=colors.HexColor("#F6F8FA"), borderColor=_BORDER,
            borderWidth=0.5, borderPadding=7, spaceBefore=1 * mm,
            spaceAfter=2 * mm, splitLongWords=1,
        ),
        "notice": ParagraphStyle(
            "MTNotice", parent=base["BodyText"], fontName=italic, fontSize=7.6,
            leading=10.5, textColor=_MID, backColor=_AMBER,
            borderColor=colors.HexColor("#E9D7A7"), borderWidth=0.5,
            borderPadding=7, spaceBefore=1 * mm, spaceAfter=3 * mm,
        ),
        "center": ParagraphStyle(
            "MTCenter", parent=base["BodyText"], fontName=normal, fontSize=7.5,
            leading=10, alignment=TA_CENTER, textColor=_MID,
        ),
    }


def _table_style(header: bool = True) -> TableStyle:
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.35, _BORDER),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]
    if header:
        commands.extend([
            ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ])
    return TableStyle(commands)


def _make_table(rows: list[list[Any]], widths: list[float], *, long: bool = False, repeat_rows: int = 1) -> Table:
    cls = LongTable if long else Table
    table = cls(rows, colWidths=widths, repeatRows=repeat_rows if long else 0, hAlign="LEFT")
    table.setStyle(_table_style(header=True))
    return table


def _header_footer(canvas, document, source_name: str, version: str) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(_BORDER)
    canvas.setLineWidth(0.5)
    if document.page > 1:
        canvas.line(16 * mm, height - 12 * mm, width - 16 * mm, height - 12 * mm)
        canvas.setFont(_register_fonts()[0], 6.8)
        canvas.setFillColor(_MID)
        canvas.drawString(16 * mm, height - 9 * mm, "MOLECULETRACE  |  SCIENTIFIC DOCUMENT INTELLIGENCE")
        canvas.drawRightString(width - 16 * mm, height - 9 * mm, source_name[:65])
    canvas.line(16 * mm, 12 * mm, width - 16 * mm, 12 * mm)
    canvas.setFont(_register_fonts()[0], 6.8)
    canvas.setFillColor(_MID)
    canvas.drawString(16 * mm, 8 * mm, f"MoleculeTrace {version}  |  Candidate extraction. Human review required")
    canvas.drawRightString(width - 16 * mm, 8 * mm, f"Page {document.page}")
    canvas.restoreState()


def _metric_table(summary: dict, procedure_count: int, styles: dict) -> Table:
    metrics = [
        ("Candidate procedures", procedure_count),
        ("Characters extracted", summary.get("characters_extracted", "—")),
        ("Text segments", summary.get("segments", "—")),
        ("PDF pages", summary.get("pdf_pages", "—")),
        ("OCR segments", summary.get("ocr_segments", "—")),
        ("Ingestion warnings", len(summary.get("ingestion_warnings") or [])),
    ]
    cells = []
    for label, value in metrics:
        cells.append(Paragraph(f"<b>{escape(str(value))}</b><br/><font size='6.5' color='#526273'>{escape(label)}</font>", styles["center"]))
    rows = [cells[:3], cells[3:]]
    table = Table(rows, colWidths=[(A4[0] - 32 * mm) / 3] * 3, rowHeights=[18 * mm, 18 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), _LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, _BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _add_text_block(story: list, value: Any, styles: dict, chunk_size: int = 5000) -> None:
    raw = _text(value)
    if raw == "—":
        story.append(_paragraph("Not available.", styles["small"]))
        return
    # Chunk long source text so a very large paragraph does not overwhelm layout.
    for start in range(0, len(raw), chunk_size):
        chunk = raw[start:start + chunk_size]
        story.append(_paragraph(chunk, styles["mono"]))


def build_pdf_report(
    *,
    file_name: str,
    prototype_version: str,
    extraction_engine_version: str,
    document_summary: dict[str, Any],
    candidate_procedures: list[dict[str, Any]],
    toxicity_evidence: list[dict[str, Any]] | None = None,
    input_artifact_sha256: str = "",
    full_text: str = "",
    report_mode: str = "Comprehensive",
    include_evidence: bool = True,
    include_characterization: bool = True,
    include_related_context: bool = True,
    include_chemical_mentions: bool = True,
    include_full_text: bool = False,
) -> bytes:
    """Return a PDF report as bytes. All evidence remains source-linked."""
    styles = _styles()
    summary = document_summary or {}
    procedures = candidate_procedures or []
    toxicity_records = toxicity_evidence or []
    artifact_sha256 = str(input_artifact_sha256 or "").strip()
    report_mode = "Summary" if str(report_mode).lower().startswith("summary") else "Comprehensive"

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"MoleculeTrace Report — {file_name}",
        author="MoleculeTrace",
        subject="Source-linked candidate experimental procedure extraction",
    )
    story: list[Any] = []
    generated = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    story.append(Paragraph("MoleculeTrace", styles["title"]))
    story.append(Paragraph("SCIENTIFIC DOCUMENT INTELLIGENCE REPORT", styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=1.2, color=_TEAL, spaceBefore=1 * mm, spaceAfter=4 * mm))
    story.append(_paragraph(file_name, styles["h1"]))
    story.append(_paragraph(f"Generated: {generated}  |  Report mode: {report_mode}  |  Application: {prototype_version}  |  Extraction engine: {extraction_engine_version}", styles["small"]))
    if artifact_sha256:
        story.append(_paragraph(f"Input artifact SHA-256: {artifact_sha256}", styles["small"]))
    story.append(Spacer(1, 4 * mm))
    story.append(_paragraph(
        "IMPORTANT: This report presents candidate information extracted by deterministic, rule-based methods. "
        "A detected match is not proof that the interpretation is correct. A field marked 'Not detected' "
        "is not proof that the experiment did not use it. Verify every value, chemical identity, role, "
        "condition and source location against the original document. Human edits are labeled separately; "
        "the original machine extraction and source evidence are preserved. This report does not establish safety, "
        "experimental success, yield validity or reproducibility.", styles["notice"]
    ))
    story.append(_paragraph("Document ingestion summary", styles["h2"]))
    story.append(_make_table([
        [Paragraph("Metric", styles["table_header"]), Paragraph("Value", styles["table_header"])],
        [Paragraph("Characters extracted", styles["table"]), Paragraph(_text(summary.get("characters_extracted")), styles["table"])],
        [Paragraph("Text segments", styles["table"]), Paragraph(_text(summary.get("segments")), styles["table"])],
        [Paragraph("PDF pages", styles["table"]), Paragraph(_text(summary.get("pdf_pages")), styles["table"])],
        [Paragraph("OCR segments", styles["table"]), Paragraph(_text(summary.get("ocr_segments", 0)), styles["table"])],
        [Paragraph("Two-column pages reconstructed", styles["table"]), Paragraph(_text(summary.get("two_column_pages", 0)), styles["table"])],
        [Paragraph("Reading-order methods", styles["table"]), Paragraph(escape(str(summary.get("reading_order_methods", {}))), styles["table"])],
        [Paragraph("Extraction modes", styles["table"]), Paragraph(escape(str(summary.get("extraction_modes", {}))), styles["table"])],
    ], [70 * mm, 108 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(_metric_table(summary, len(procedures), styles))

    ingestion_warnings = summary.get("ingestion_warnings") or []
    if ingestion_warnings:
        story.append(_paragraph("Document ingestion warnings", styles["h2"]))
        for warning in ingestion_warnings:
            if isinstance(warning, dict):
                location = _text(warning.get("location"))
                message = _text(warning.get("warning"))
                story.append(_paragraph(f"• {location}: {message}", styles["small"]))
            else:
                story.append(_paragraph(f"• {warning}", styles["small"]))

    if include_evidence:
        story.append(_paragraph(
            f"Toxicology literature evidence candidates ({len(toxicity_records)})",
            styles["h2"],
        ))
        if toxicity_records:
            story.append(_paragraph(
                "Candidate-only extraction: same-sentence name or value proximity does not establish "
                "a verified compound-to-endpoint relationship. Verify every quote, identity, value, "
                "unit and assay context against the original publication.",
                styles["notice"],
            ))
            evidence_rows = [[
                Paragraph("Evidence / endpoint", styles["table_header"]),
                Paragraph("Candidate compound names", styles["table_header"]),
                Paragraph("Candidate value / unit", styles["table_header"]),
                Paragraph("Source location", styles["table_header"]),
                Paragraph("Quoted source sentence", styles["table_header"]),
            ]]
            for item in toxicity_records:
                raw_compounds = item.get("candidate_compounds") or []
                compounds = raw_compounds if isinstance(raw_compounds, str) else ", ".join(map(str, raw_compounds))
                evidence_label = " / ".join(
                    part for part in (
                        str(item.get("evidence_type") or ""),
                        str(item.get("endpoint") or ""),
                    ) if part
                )
                source = item.get("source_location") or (
                    f"Page {item.get('source_page')}" if item.get("source_page") is not None else "Not available"
                )
                evidence_rows.append([
                    _paragraph(evidence_label, styles["table"]),
                    _paragraph(compounds, styles["table"]),
                    _paragraph(item.get("candidate_value_and_unit"), styles["table"]),
                    _paragraph(source, styles["table"]),
                    _paragraph(item.get("quote"), styles["table"]),
                ])
            story.append(_make_table(
                evidence_rows, [25 * mm, 33 * mm, 25 * mm, 28 * mm, 67 * mm], long=True
            ))
        else:
            story.append(_paragraph(
                "No supported toxicity endpoint or keyword mentions were detected by the current "
                "rule-based extractor. This does not establish that the source contains no relevant evidence.",
                styles["small"],
            ))

    story.append(_paragraph("Candidate procedure overview", styles["h2"]))
    if not procedures:
        story.append(_paragraph(
            "No candidate experimental procedure was detected by the current extraction rules. "
            "This does not establish that the source document contains no experimental procedure.", styles["body"]
        ))
    else:
        overview_rows = [[
            Paragraph("Candidate", styles["table_header"]),
            Paragraph("Source", styles["table_header"]),
            Paragraph("Detection method", styles["table_header"]),
            Paragraph("Review status", styles["table_header"]),
        ]]
        for proc in procedures:
            source = ", ".join(map(str, proc.get("source_locations") or [])) or ", ".join(map(str, proc.get("source_pages") or [])) or "Source not specified"
            overview_rows.append([
                _paragraph(f"{_text(proc.get('procedure_id'))}\n{_text(proc.get('heading'))}", styles["table"]),
                _paragraph(source, styles["table"]),
                _paragraph(str(proc.get("detection_method", "unknown")).replace("_", " "), styles["table"]),
                _paragraph(str(proc.get("review_status", "pending_human_review")).replace("_", " "), styles["table"]),
            ])
        story.append(_make_table(overview_rows, [57 * mm, 51 * mm, 37 * mm, 33 * mm], long=True))

    for index, proc in enumerate(procedures, start=1):
        story.append(PageBreak())
        story.append(_paragraph(f"Candidate procedure {index}: {_text(proc.get('heading'))}", styles["h1"]))
        source_locations = proc.get("source_locations") or []
        source_pages = proc.get("source_pages") or []
        source_label = ", ".join(map(str, source_locations)) or (", ".join(f"Page {p}" for p in source_pages) if source_pages else "Not available")
        story.append(_paragraph(
            f"ID: {_text(proc.get('procedure_id'))}  |  Source: {source_label}  |  "
            f"Detection: {str(proc.get('detection_method', 'unknown')).replace('_', ' ')}  |  "
            f"Review: {str(proc.get('review_status', 'pending_human_review')).replace('_', ' ')}",
            styles["small"],
        ))
        score = proc.get("candidate_signal_score", proc.get("quality_score", "not available"))
        score_note = proc.get("score_semantics") or proc.get("quality_score_semantics") or "Heuristic candidate signal only. Not an accuracy score."
        story.append(_paragraph(f"Candidate signal: {score} / 100 — {score_note}", styles["notice"]))

        original_procedure_text = _text(proc.get("procedure_text", ""))
        reviewed_procedure_text = proc.get("reviewed_procedure_text")
        has_procedure_edits = (
            isinstance(reviewed_procedure_text, str)
            and reviewed_procedure_text != proc.get("procedure_text", "")
        )
        procedure_text = _text(reviewed_procedure_text if has_procedure_edits else original_procedure_text)
        procedure_heading = (
            "Human-reviewed procedure text"
            if has_procedure_edits
            else ("Procedure text" if report_mode == "Comprehensive" else "Procedure text preview")
        )
        story.append(_paragraph(procedure_heading, styles["h2"]))
        if report_mode == "Summary" and procedure_text != "—":
            preview = procedure_text[:900]
            if len(procedure_text) > len(preview):
                preview += "\\n[Summary mode: remaining procedure text omitted from this report.]"
            _add_text_block(story, preview, styles)
        else:
            _add_text_block(story, procedure_text, styles)

        if has_procedure_edits:
            story.append(_paragraph("Original machine-extracted procedure text (preserved)", styles["h2"]))
            _add_text_block(story, original_procedure_text, styles)

        original_characterization = proc.get("characterization_text", "")
        reviewed_characterization = proc.get("reviewed_characterization_text")
        has_characterization_edits = (
            isinstance(reviewed_characterization, str)
            and reviewed_characterization != original_characterization
        )
        if include_characterization and original_characterization:
            story.append(_paragraph(
                "Human-reviewed product characterization"
                if has_characterization_edits
                else "Product characterization and reported product data",
                styles["h2"],
            ))
            _add_text_block(
                story,
                reviewed_characterization if has_characterization_edits else original_characterization,
                styles,
            )
            if has_characterization_edits:
                story.append(_paragraph("Original machine-extracted characterization (preserved)", styles["h2"]))
                _add_text_block(story, original_characterization, styles)

        if proc.get("review_notes"):
            story.append(_paragraph("Reviewer notes", styles["h2"]))
            _add_text_block(story, proc.get("review_notes"), styles)

        field_status = proc.get("field_status") or []
        if field_status:
            story.append(_paragraph("Extraction coverage", styles["h2"]))
            coverage_rows = [[
                Paragraph("Field", styles["table_header"]),
                Paragraph("Status", styles["table_header"]),
                Paragraph("Evidence count", styles["table_header"]),
            ]]
            for field in field_status:
                if field.get("field") == "solvent_or_reagent_mentions":
                    continue
                detected = field.get("status") == "detected"
                coverage_rows.append([
                    _paragraph(field.get("label") or field.get("field"), styles["table"]),
                    _paragraph("Detected" if detected else "Not detected in candidate text", styles["table"]),
                    _paragraph(field.get("evidence_count", 0), styles["table"]),
                ])
            story.append(_make_table(coverage_rows, [94 * mm, 48 * mm, 36 * mm], long=True))
            story.append(_paragraph(
                "Coverage is measured only within the extracted candidate procedure text. "
                "A field not detected here may still appear elsewhere in the article, tables or supplementary information.",
                styles["small"],
            ))

        characterization_status = proc.get("characterization_field_status") or []
        detected_characterization = [
            field for field in characterization_status
            if field.get("status") == "detected"
        ]
        if include_characterization and detected_characterization:
            story.append(_paragraph("Product characterization coverage", styles["h2"]))
            story.append(_paragraph(
                "These findings come from product-characterization text and are kept "
                "separate from operational reaction conditions.",
                styles["small"],
            ))
            characterization_rows = [[
                Paragraph("Field", styles["table_header"]),
                Paragraph("Status", styles["table_header"]),
                Paragraph("Evidence count", styles["table_header"]),
            ]]
            for field in detected_characterization:
                characterization_rows.append([
                    _paragraph(field.get("label") or field.get("field"), styles["table"]),
                    _paragraph("Detected", styles["table"]),
                    _paragraph(field.get("evidence_count", 0), styles["table"]),
                ])
            story.append(_make_table(
                characterization_rows, [94 * mm, 48 * mm, 36 * mm], long=True
            ))

        structured = proc.get("structured_experiment") or {}
        if structured:
            story.append(_paragraph("Structured experimental information (candidate relationships)", styles["h2"]))
            story.append(_paragraph(
                "Relationships below are conservative rule-based candidates. Amounts are linked only from immediate parenthetical text. Unlinked values remain separate. Verify against the original source.",
                styles["small"],
            ))
            component_rows = [[
                Paragraph("Chemical mention", styles["table_header"]),
                Paragraph("Configured name", styles["table_header"]),
                Paragraph("Linked amounts", styles["table_header"]),
                Paragraph("Source", styles["table_header"]),
            ]]
            for component in structured.get("reagents_and_components", []):
                amount_text = " | ".join(
                    f"{a.get('value')} {a.get('unit')}" for a in component.get("quantities", [])
                ) or "Not explicitly linked"
                component_rows.append([
                    _paragraph(component.get("mention"), styles["table"]),
                    _paragraph(component.get("canonical_name"), styles["table"]),
                    _paragraph(amount_text, styles["table"]),
                    _paragraph(component.get("source_location") or component.get("source_page"), styles["table"]),
                ])
            if len(component_rows) > 1:
                story.append(_make_table(component_rows, [43 * mm, 57 * mm, 48 * mm, 30 * mm], long=True))
            if structured.get("light_conditions"):
                light = structured["light_conditions"]
                story.append(_paragraph(
                    f"Combined light condition: {_text(light.get('power_w'))} W; {_text(light.get('source'))}. Source: {_text(light.get('source_location') or light.get('source_page'))}.",
                    styles["body"],
                ))
                if light.get("source_quote"):
                    story.append(_paragraph(
                        f"Source excerpt: {_text(light.get('source_quote'))}", styles["small"]
                    ))
            for title, key in (("Atmosphere / gas-handling sequence", "reaction_sequence"), ("Purification", "purification"), ("Work-up operations", "workup_operations")):
                items = structured.get(key) or []
                if items:
                    story.append(_paragraph(title, styles["h2"]))
                    for item in items:
                        description = item.get("matched_text") or item.get("operation") or item.get("method")
                        if item.get("eluent_text"):
                            description = f"{description}: {item.get('eluent_text')}"
                        story.append(_paragraph(
                            f"• {_text(description)} — {_text(item.get('source_location') or item.get('source_page'))}. {_text(item.get('source_quote'))}",
                            styles["small"],
                        ))
            if structured.get("unlinked_quantities"):
                story.append(_paragraph(
                    "Unlinked quantities (intentionally not assigned): " + " | ".join(x.get("matched_text", "") for x in structured["unlinked_quantities"]),
                    styles["small"],
                ))

        if include_chemical_mentions and proc.get("chemical_entities"):
            story.append(_paragraph("Recognized chemical mentions", styles["h2"]))
            story.append(_paragraph(
                "Canonical names are provided only for configured aliases. Contextual roles are tentative and are not verified chemical identities.",
                styles["small"],
            ))
            chem_rows = [[
                Paragraph("Mention", styles["table_header"]),
                Paragraph("Configured canonical name", styles["table_header"]),
                Paragraph("Tentative contextual role", styles["table_header"]),
                Paragraph("Source", styles["table_header"]),
            ]]
            for item in proc.get("chemical_entities", []):
                chem_rows.append([
                    _paragraph(item.get("mention"), styles["table"]),
                    _paragraph(item.get("canonical_name"), styles["table"]),
                    _paragraph(item.get("contextual_role"), styles["table"]),
                    _paragraph(item.get("source_location") or item.get("source_page"), styles["table"]),
                ])
            story.append(_make_table(chem_rows, [32 * mm, 53 * mm, 62 * mm, 31 * mm], long=True))

        if include_related_context and proc.get("related_document_context"):
            story.append(_paragraph("Related document-level methods (not assigned to this procedure)", styles["h2"]))
            story.append(_paragraph(
                "The following mentions were found in a labelled general-information/general-methods section. They are shown for context and must not be assumed to describe this specific procedure.",
                styles["small"],
            ))
            context_rows = [[
                Paragraph("Field", styles["table_header"]),
                Paragraph("Matched text", styles["table_header"]),
                Paragraph("Source", styles["table_header"]),
                Paragraph("Evidence quote", styles["table_header"]),
            ]]
            for item in proc.get("related_document_context", []):
                context_rows.append([
                    _paragraph(item.get("field"), styles["table"]),
                    _paragraph(item.get("matched_text"), styles["table"]),
                    _paragraph(item.get("source_location") or item.get("source_page"), styles["table"]),
                    _paragraph(item.get("quote"), styles["table"]),
                ])
            story.append(_make_table(context_rows, [31 * mm, 35 * mm, 31 * mm, 81 * mm], long=True))

        if include_evidence:
            evidence = proc.get("evidence") or []
            story.append(_paragraph(f"Source-linked evidence register ({len(evidence)} item(s))", styles["h2"]))
            if evidence:
                evidence_rows = [[
                    Paragraph("Field", styles["table_header"]),
                    Paragraph("Matched value", styles["table_header"]),
                    Paragraph("Source", styles["table_header"]),
                    Paragraph("Section", styles["table_header"]),
                    Paragraph("Source excerpt", styles["table_header"]),
                ]]
                for item in evidence:
                    source = item.get("source_location") or item.get("source_page") or "—"
                    evidence_rows.append([
                        _paragraph(item.get("field"), styles["table"]),
                        _paragraph(item.get("matched_text"), styles["table"]),
                        _paragraph(source, styles["table"]),
                        _paragraph(item.get("source_section"), styles["table"]),
                        _paragraph(item.get("quote"), styles["table"]),
                    ])
                story.append(_make_table(evidence_rows, [27 * mm, 32 * mm, 27 * mm, 29 * mm, 63 * mm], long=True))
            else:
                story.append(_paragraph("No field-level evidence was recorded for this candidate.", styles["small"]))

        warnings = proc.get("warnings") or []
        if warnings:
            story.append(_paragraph("Procedure warnings", styles["h2"]))
            for warning in warnings:
                story.append(_paragraph(f"• {warning}", styles["small"]))
        if proc.get("truncated"):
            story.append(_paragraph("The stored procedure text was truncated by the extraction engine's display limit.", styles["notice"]))

    if include_full_text and full_text.strip():
        story.append(PageBreak())
        story.append(_paragraph("Full extracted document text", styles["h1"]))
        story.append(_paragraph(
            "This is extracted text with source markers where available. It may omit image-only content, diagrams, and table structures that the loader could not interpret.",
            styles["notice"],
        ))
        _add_text_block(story, full_text, styles, chunk_size=3500)

    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=0.6, color=_BORDER, spaceBefore=2 * mm, spaceAfter=2 * mm))
    story.append(_paragraph(
        "End of report. Keep this report with the original source file. Review every candidate value and its quoted evidence before using it in scientific work.",
        styles["small"],
    ))

    source_name = Path(file_name).name
    callback = lambda canvas, document: _header_footer(canvas, document, source_name, prototype_version)
    doc.build(story, onFirstPage=callback, onLaterPages=callback)
    return buffer.getvalue()


def build_evidence_csv(candidate_procedures: list[dict[str, Any]]) -> bytes:
    """Return a UTF-8-BOM CSV evidence register that opens cleanly in Excel."""
    output = io.StringIO(newline="")
    fields = [
        "record_type", "procedure_id", "procedure_heading", "review_status", "review_notes", "field",
        "matched_text", "canonical_name", "contextual_role", "source_section",
        "source_page", "source_location", "evidence_quote", "evidence_quote_truncated",
    ]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for proc in candidate_procedures or []:
        common = {
            "procedure_id": proc.get("procedure_id", ""),
            "procedure_heading": proc.get("heading", ""),
            "review_status": proc.get("review_status", "pending_human_review"),
            "review_notes": proc.get("review_notes", ""),
        }
        for item in proc.get("evidence") or []:
            writer.writerow({
                **common,
                "record_type": "procedure_evidence",
                "field": item.get("field", ""),
                "matched_text": item.get("matched_text", ""),
                "canonical_name": item.get("canonical_name", ""),
                "contextual_role": item.get("contextual_role", ""),
                "source_section": item.get("source_section", ""),
                "source_page": item.get("source_page", ""),
                "source_location": item.get("source_location", ""),
                "evidence_quote": item.get("quote", ""),
                "evidence_quote_truncated": item.get("quote_truncated", False),
            })
        structured = proc.get("structured_experiment") or {}
        for component in structured.get("reagents_and_components", []):
            quantities = component.get("quantities") or []
            if not quantities:
                writer.writerow({
                    **common, "record_type": "structured_chemical_mention",
                    "field": "chemical_mention", "matched_text": component.get("mention", ""),
                    "canonical_name": component.get("canonical_name", ""),
                    "contextual_role": component.get("contextual_role", ""),
                    "source_page": component.get("source_page", ""),
                    "source_location": component.get("source_location", ""),
                    "evidence_quote": component.get("evidence_quote", ""),
                    "evidence_quote_truncated": component.get("evidence_quote_truncated", False),
                })
            for quantity in quantities:
                writer.writerow({
                    **common, "record_type": "structured_reagent_quantity",
                    "field": quantity.get("kind", "quantity"),
                    "matched_text": f"{quantity.get('value', '')} {quantity.get('unit', '')}".strip(),
                    "canonical_name": component.get("canonical_name", ""),
                    "contextual_role": component.get("contextual_role", ""),
                    "source_page": quantity.get("source_page", component.get("source_page", "")),
                    "source_location": quantity.get("source_location", component.get("source_location", "")),
                    "evidence_quote": quantity.get("source_quote", component.get("evidence_quote", "")),
                    "evidence_quote_truncated": False,
                })
        light = structured.get("light_conditions")
        if light:
            writer.writerow({
                **common, "record_type": "structured_light_condition",
                "field": "light_conditions",
                "matched_text": f"{light.get('power_w', '')} W {light.get('source', '')}".strip(),
                "source_page": light.get("source_page", ""),
                "source_location": light.get("source_location", ""),
                "evidence_quote": light.get("source_quote", ""),
                "evidence_quote_truncated": light.get("source_quote_truncated", False),
            })
        for field_name, key in (("reaction_sequence", "reaction_sequence"), ("purification", "purification"), ("workup", "workup_operations")):
            for item in structured.get(key, []):
                matched = item.get("matched_text") or item.get("operation") or item.get("method") or ""
                if item.get("eluent_text"):
                    matched = f"{matched}: {item.get('eluent_text')}"
                writer.writerow({
                    **common, "record_type": f"structured_{field_name}",
                    "field": field_name, "matched_text": matched,
                    "source_page": item.get("source_page", ""),
                    "source_location": item.get("source_location", ""),
                    "evidence_quote": item.get("source_quote", ""),
                    "evidence_quote_truncated": item.get("source_quote_truncated", False),
                })
        for item in proc.get("related_document_context") or []:
            writer.writerow({
                **common,
                "record_type": "related_document_context_not_attributed",
                "field": item.get("field", ""),
                "matched_text": item.get("matched_text", ""),
                "canonical_name": item.get("canonical_name", ""),
                "contextual_role": item.get("contextual_role", ""),
                "source_section": item.get("source_section", "general_methods_context"),
                "source_page": item.get("source_page", ""),
                "source_location": item.get("source_location", ""),
                "evidence_quote": item.get("quote", ""),
                "evidence_quote_truncated": item.get("quote_truncated", False),
            })
    return ("\ufeff" + output.getvalue()).encode("utf-8")
