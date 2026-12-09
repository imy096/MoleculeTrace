"""Generic, source-oriented document exports for MoleculeTrace."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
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
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_NAVY = colors.HexColor("#173B5D")
_TEAL = colors.HexColor("#4D9E98")
_MUTED = colors.HexColor("#647887")
_BORDER = colors.HexColor("#DFD5C8")
_PALE = colors.HexColor("#F3F6F7")
_MAX_PDF_SEGMENTS = 400
_MAX_PDF_CHARACTERS = 200_000

def _font() -> str:
    name = "MoleculeTrace-Document"
    if name not in pdfmetrics.getRegisteredFontNames():
        path = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "DejaVuSans.ttf"
        if path.is_file():
            pdfmetrics.registerFont(TTFont(name, str(path)))
            return name
    return name if name in pdfmetrics.getRegisteredFontNames() else "Helvetica"

def _styles() -> dict[str, ParagraphStyle]:
    font = _font()
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("MTDocTitle", parent=base["Title"], fontName=font, fontSize=22, leading=27, textColor=_NAVY, alignment=TA_LEFT, spaceAfter=4*mm),
        "subtitle": ParagraphStyle("MTDocSubtitle", parent=base["Normal"], fontName=font, fontSize=8, leading=11, textColor=_MUTED, spaceAfter=3*mm),
        "heading": ParagraphStyle("MTDocHeading", parent=base["Heading2"], fontName=font, fontSize=11, leading=14, textColor=_TEAL, spaceBefore=4*mm, spaceAfter=2*mm, keepWithNext=True),
        "body": ParagraphStyle("MTDocBody", parent=base["BodyText"], fontName=font, fontSize=8, leading=11, textColor=colors.HexColor("#243342"), spaceAfter=2*mm, splitLongWords=1),
        "small": ParagraphStyle("MTDocSmall", parent=base["BodyText"], fontName=font, fontSize=7, leading=9, textColor=_MUTED, splitLongWords=1),
        "notice": ParagraphStyle("MTDocNotice", parent=base["BodyText"], fontName=font, fontSize=7.5, leading=10, textColor=_MUTED, backColor=colors.HexColor("#FFF5DE"), borderColor=colors.HexColor("#E9D7A7"), borderWidth=.5, borderPadding=7, spaceBefore=2*mm, spaceAfter=3*mm),
    }

def _para(value: Any, style: ParagraphStyle) -> Paragraph:
    raw = "" if value is None else str(value)
    safe = escape(raw).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br/>")
    return Paragraph(safe or "—", style)

def _review(reviews: dict, index: int) -> dict:
    value = reviews.get(str(index), reviews.get(index, {}))
    return value if isinstance(value, dict) else {}

def _segment(segment: dict, index: int, reviews: dict) -> dict:
    review = _review(reviews, index)
    return {
        "segment_number": index + 1,
        "page": segment.get("page"),
        "location": str(segment.get("location") or f"Segment {index + 1}"),
        "extraction_mode": str(segment.get("extraction_mode") or "unknown"),
        "reading_order_method": str(segment.get("reading_order_method") or ""),
        "original_text": str(segment.get("text") or ""),
        "reviewed_text": str(review.get("reviewed_text") or ""),
        "review_status": str(review.get("review_status") or "Not reviewed"),
        "review_notes": str(review.get("review_notes") or ""),
        "warnings": list(segment.get("warnings") or []),
    }

def build_document_json(*, file_name: str, source_sha256: str, summary: dict, segments: list[dict], reviews: dict, application_version: str) -> bytes:
    payload = {
        "export_type": "moleculetrace_document_session",
        "schema_version": "1.0",
        "application_version": application_version,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": {"file_name": Path(file_name).name, "sha256": source_sha256},
        "summary": summary,
        "segments": [_segment(item, i, reviews) for i, item in enumerate(segments)],
        "limitations": [
            "Extracted text may contain omissions or recognition errors.",
            "Source anchors assist manual verification and do not establish correctness.",
            "The original uploaded binary is not embedded in this JSON export.",
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")

def build_document_csv(*, file_name: str, source_sha256: str, segments: list[dict], reviews: dict) -> bytes:
    output = io.StringIO(newline="")
    fields = ["source_file", "source_sha256", "segment_number", "page", "source_location", "extraction_mode", "reading_order_method", "review_status", "review_notes", "original_text", "reviewed_text", "warnings"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for i, segment in enumerate(segments):
        item = _segment(segment, i, reviews)
        writer.writerow({
            "source_file": Path(file_name).name, "source_sha256": source_sha256,
            "segment_number": item["segment_number"], "page": item["page"],
            "source_location": item["location"], "extraction_mode": item["extraction_mode"],
            "reading_order_method": item["reading_order_method"], "review_status": item["review_status"],
            "review_notes": item["review_notes"], "original_text": item["original_text"],
            "reviewed_text": item["reviewed_text"], "warnings": " | ".join(item["warnings"]),
        })
    return ("\ufeff" + output.getvalue()).encode("utf-8")

def build_document_pdf(*, file_name: str, source_sha256: str, summary: dict, segments: list[dict], reviews: dict, application_version: str) -> bytes:
    styles = _styles()
    buffer = io.BytesIO()
    source_name = Path(file_name).name
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm, topMargin=18*mm, bottomMargin=18*mm, title=f"MoleculeTrace document report — {source_name}", author="MoleculeTrace")
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story: list[Any] = [
        Paragraph("MoleculeTrace", styles["title"]),
        Paragraph("SCIENTIFIC DOCUMENT REVIEW REPORT", styles["subtitle"]),
        HRFlowable(width="100%", thickness=1.2, color=_TEAL, spaceAfter=4*mm),
        _para(source_name, styles["heading"]),
        _para(f"Generated: {generated}  |  Application: {application_version}", styles["small"]),
        _para(f"Source SHA-256: {source_sha256}", styles["small"]),
        Spacer(1, 3*mm),
        _para("This report contains extracted source text and reviewer-entered corrections or notes. Extraction can omit or alter content. Verify important quotations against the original file. This report does not validate scientific claims or provide scientific conclusions.", styles["notice"]),
    ]
    rows = [
        ["Metric", "Value"],
        ["Text segments", str(summary.get("segments", len(segments)))],
        ["Characters extracted", f'{int(summary.get("characters_extracted", 0)):,}'],
        ["Pages with source anchors", str(summary.get("pages_with_anchors", "—"))],
        ["OCR segments", str(summary.get("ocr_segments", 0))],
        ["Ingestion warnings", str(len(summary.get("ingestion_warnings") or []))],
    ]
    table = Table(rows, colWidths=[75*mm, 103*mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), _NAVY), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,-1), _font()), ("FONTSIZE", (0,0), (-1,-1), 7.5),
        ("GRID", (0,0), (-1,-1), .35, _BORDER), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, _PALE]),
        ("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 6),
        ("RIGHTPADDING", (0,0), (-1,-1), 6), ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ]))
    story.extend([table, Spacer(1, 4*mm)])
    if summary.get("ingestion_warnings"):
        story.append(_para("Ingestion warnings", styles["heading"]))
        for warning in summary["ingestion_warnings"][:100]:
            if isinstance(warning, dict):
                story.append(_para(f'{warning.get("location", "Source")}: {warning.get("warning", "")}', styles["small"]))
            else:
                story.append(_para(warning, styles["small"]))
    story.append(_para("Source segments and human review", styles["heading"]))
    used = 0
    included = 0
    for i, segment in enumerate(segments[:_MAX_PDF_SEGMENTS]):
        item = _segment(segment, i, reviews)
        remaining = _MAX_PDF_CHARACTERS - used
        if remaining <= 0:
            break
        original = item["original_text"]
        excerpt = original[:min(len(original), remaining, 8000)]
        used += len(excerpt)
        included += 1
        story.append(_para(f'Segment {item["segment_number"]} — {item["location"]}', styles["heading"]))
        story.append(_para(f'Page: {item["page"] if item["page"] is not None else "not available"}  |  Extraction: {item["extraction_mode"]}  |  Review: {item["review_status"]}', styles["small"]))
        story.append(_para(excerpt, styles["body"]))
        if len(excerpt) < len(original):
            story.append(_para("Segment text shortened in this PDF export.", styles["small"]))
        for label, value, limit in (
            ("Reviewer correction", item["reviewed_text"], 8000),
            ("Reviewer notes", item["review_notes"], 2000),
        ):
            remaining = _MAX_PDF_CHARACTERS - used
            extra = value[:max(0, min(len(value), remaining, limit))]
            used += len(extra)
            if extra:
                story.append(_para(label, styles["small"]))
                story.append(_para(extra, styles["body"]))
        if used >= _MAX_PDF_CHARACTERS:
            break
    if included < len(segments):
        story.append(_para(f"PDF size safeguard: {included} of {len(segments)} segments were included. Use JSON or CSV for the complete extracted text and review record.", styles["notice"]))
    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(_BORDER)
        canvas.line(16*mm, 12*mm, A4[0]-16*mm, 12*mm)
        canvas.setFont(_font(), 6.8)
        canvas.setFillColor(_MUTED)
        canvas.drawString(16*mm, 8*mm, f"MoleculeTrace {application_version} · Source review only")
        canvas.drawRightString(A4[0]-16*mm, 8*mm, f"Page {document.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
