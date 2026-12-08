"""Legacy format-aware loader retained for backward compatibility.

The current application uses :mod:`engine.extraction.document_loader`, which
supports a broader set of formats and centralized Tesseract diagnostics.
"""
from __future__ import annotations

import csv
import io
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from engine.extraction.document_loader import load_pdf_pages


class _TextHTMLParser(HTMLParser):
    BLOCK_TAGS = {
        "p", "div", "br", "li", "tr", "td", "th", "h1", "h2", "h3",
        "h4", "h5", "h6", "section", "article", "table"
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1
        elif self.skip_depth == 0 and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1
        elif self.skip_depth == 0 and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.skip_depth == 0 and data.strip():
            self.parts.append(data.strip())

    def text(self):
        return re.sub(r"\n{3,}", "\n\n", "\n".join(self.parts)).strip()


def _read_docx(data: bytes) -> list[dict[str, Any]]:
    from docx import Document

    document = Document(io.BytesIO(data))
    parts = []
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text.strip())
    # Tables often contain reagent quantities, compound identifiers and yields.
    for table_index, table in enumerate(document.tables, start=1):
        parts.append(f"\n[DOCX TABLE {table_index}]")
        for row in table.rows:
            cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    text = "\n\n".join(parts)
    return [{"page": None, "text": text, "extraction_mode": "docx_paragraphs_and_tables", "warnings": []}]


def _read_html(data: bytes) -> str:
    raw = data.decode("utf-8", errors="replace")
    parser = _TextHTMLParser()
    parser.feed(raw)
    parser.close()
    return parser.text()


def _read_xml(data: bytes) -> str:
    root = ET.fromstring(data)
    return "\n".join(t.strip() for t in root.itertext() if t and t.strip())


def _read_csv(data: bytes, delimiter: str) -> str:
    decoded = data.decode("utf-8-sig", errors="replace")
    rows = csv.reader(io.StringIO(decoded), delimiter=delimiter)
    return "\n".join(" | ".join(cell.strip() for cell in row) for row in rows)


def load_scientific_document(
    filename: str,
    data: bytes,
    *,
    ocr_fallback: bool = True,
    ocr_languages: str = "eng",
    ocr_dpi: int = 300,
) -> list[dict[str, Any]]:
    """Load a supported scientific document into source-aware text segments."""
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return load_pdf_pages(
            data, ocr_fallback=ocr_fallback,
            ocr_languages=ocr_languages, ocr_dpi=ocr_dpi,
        )
    if suffix == ".docx":
        return _read_docx(data)
    if suffix in {".txt", ".md"}:
        text = data.decode("utf-8-sig", errors="replace")
        return [{"page": None, "text": text, "extraction_mode": suffix[1:], "warnings": []}]
    if suffix in {".html", ".htm"}:
        return [{"page": None, "text": _read_html(data), "extraction_mode": "html_text", "warnings": []}]
    if suffix == ".xml":
        try:
            text = _read_xml(data)
        except ET.ParseError as exc:
            raise ValueError(f"Invalid XML document: {exc}") from exc
        return [{"page": None, "text": text, "extraction_mode": "xml_text", "warnings": []}]
    if suffix == ".csv":
        return [{"page": None, "text": _read_csv(data, ","), "extraction_mode": "csv_rows", "warnings": []}]
    if suffix == ".tsv":
        return [{"page": None, "text": _read_csv(data, "\t"), "extraction_mode": "tsv_rows", "warnings": []}]
    supported = "PDF, DOCX, TXT, MD, HTML, HTM, XML, CSV, TSV"
    raise ValueError(f"Unsupported file type '{suffix or '(no extension)'}'. Supported formats: {supported}.")
