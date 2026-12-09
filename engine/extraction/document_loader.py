"""MoleculeTrace v0.5 document ingestion.

Supports heterogeneous, text-bearing research documents and page-wise PDF
extraction. OCR for scanned/hybrid PDF pages is optional and requires an
external Tesseract installation; the Python package does not bundle it.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any
import xml.etree.ElementTree as ET


SUPPORTED_EXTENSIONS = [
    "pdf", "docx", "txt", "md", "html", "htm", "xml", "rtf",
    "csv", "tsv", "xlsx", "pptx", "json",
    "png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp",
    "odt", "ods", "odp", "zip",
]

# Keep direct uploads within the same limit as the hosted Streamlit interface.
MAX_DOCUMENT_BYTES = 50 * 1024 * 1024
MAX_PDF_PAGES = 2000
MAX_IMAGE_PIXELS = 40_000_000
# Bound the raster size created when OCR is applied to a PDF page.
MAX_PDF_OCR_PIXELS = 40_000_000
MAX_OFFICE_ARCHIVE_ENTRIES = 1000
MAX_OFFICE_ARCHIVE_MEMBER_BYTES = 40 * 1024 * 1024
MAX_OFFICE_ARCHIVE_TOTAL_BYTES = 100 * 1024 * 1024
MAX_ZIP_ENTRIES = 100
MAX_ZIP_MEMBER_BYTES = 25 * 1024 * 1024
MAX_ZIP_TOTAL_BYTES = 100 * 1024 * 1024
MAX_XLSX_SHEETS = 100
MAX_XLSX_ROWS_PER_SHEET = 100_000
MAX_XLSX_COLUMNS_PER_SHEET = 1_000
MAX_XLSX_CELLS_PER_SHEET = 2_000_000
MAX_XLSX_TOTAL_CELLS = 5_000_000
MIN_OCR_DPI = 72
MAX_OCR_DPI = 600

def _find_tesseract_executable() -> str | None:
    """Find Tesseract, including the common UB Mannheim Windows install path."""
    executable = shutil.which("tesseract")
    if executable:
        return executable

    if os.name == "nt":
        candidates = []
        for env_name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env_name)
            if base:
                candidates.extend([
                    Path(base) / "Tesseract-OCR" / "tesseract.exe",
                    Path(base) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
                ])
        candidates.extend([
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ])
        for candidate in candidates:
            if candidate.is_file():
                install_dir = str(candidate.parent)
                current_path = os.environ.get("PATH", "")
                path_entries = current_path.split(os.pathsep)
                if install_dir.lower() not in {entry.lower() for entry in path_entries}:
                    os.environ["PATH"] = install_dir + os.pathsep + current_path
                return str(candidate)
    return None


def get_ocr_status(languages: str = "eng") -> dict[str, Any]:
    """Return a diagnostic snapshot of Tesseract and requested language data."""
    executable = _find_tesseract_executable()
    requested = [part.strip() for part in re.split(r"[+,]", languages or "eng") if part.strip()]
    if not executable:
        return {
            "installed": False,
            "available": False,
            "executable": None,
            "version": None,
            "languages": [],
            "requested_languages": requested,
            "missing_languages": requested,
            "message": "Tesseract OCR was not found. Install it to read scanned or image-only PDF pages.",
        }

    version = None
    available_languages: list[str] = []
    diagnostics = []
    try:
        version_result = subprocess.run(
            [executable, "--version"], capture_output=True, text=True,
            timeout=8, check=False,
        )
        if version_result.returncode == 0:
            version = (version_result.stdout or version_result.stderr).splitlines()[0].strip()
        else:
            diagnostics.append("Tesseract version check returned a non-zero exit code.")
    except Exception as exc:
        diagnostics.append(f"Tesseract version check failed: {exc}")

    try:
        language_result = subprocess.run(
            [executable, "--list-langs"], capture_output=True, text=True,
            timeout=8, check=False,
        )
        if language_result.returncode == 0:
            for line in (language_result.stdout or "").splitlines():
                candidate = line.strip()
                if candidate and not candidate.lower().startswith("list of available"):
                    available_languages.append(candidate)
        else:
            diagnostics.append("Tesseract language-list check returned a non-zero exit code.")
    except Exception as exc:
        diagnostics.append(f"Tesseract language-list check failed: {exc}")

    missing = [language for language in requested if language not in available_languages]
    available = bool(version) and not missing and bool(available_languages)
    if available:
        message = "Tesseract OCR is ready."
    elif missing:
        message = "Tesseract is installed, but required language data is missing: " + ", ".join(missing)
    else:
        message = "Tesseract was found, but its version or language data could not be verified."
    if diagnostics:
        message += " " + " ".join(diagnostics)

    return {
        "installed": True,
        "available": available,
        "executable": executable,
        "version": version,
        "languages": sorted(set(available_languages)),
        "requested_languages": requested,
        "missing_languages": missing,
        "message": message,
    }


def _import_pymupdf():
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
            return pymupdf
        except ImportError as exc:
            raise RuntimeError(
                "PyMuPDF is required for PDF files. Install it with: "
                "python -m pip install pymupdf"
            ) from exc


def _useful_chars(text: str) -> int:
    return sum(ch.isalnum() for ch in text)


def _validate_office_archive(data: bytes) -> None:
    """Reject unsafe or oversized OOXML/OpenDocument ZIP containers before parsing."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = [info for info in archive.infolist() if not info.is_dir()]
            if len(members) > MAX_OFFICE_ARCHIVE_ENTRIES:
                raise ValueError(
                    f"Office archive contains too many files (limit {MAX_OFFICE_ARCHIVE_ENTRIES})."
                )
            seen: set[str] = set()
            total_size = 0
            for info in members:
                name = info.filename
                member_path = PurePosixPath(name)
                if (
                    not name
                    or member_path.is_absolute()
                    or ".." in member_path.parts
                    or "\\" in name
                    or re.match(r"^[A-Za-z]:", name)
                ):
                    raise ValueError("Office archive contains an unsafe member path.")
                normalized = str(member_path)
                if normalized in seen:
                    raise ValueError("Office archive contains duplicate member paths.")
                seen.add(normalized)
                if info.flag_bits & 0x1:
                    raise ValueError("Encrypted Office archive members are not supported.")
                if info.file_size < 0 or info.file_size > MAX_OFFICE_ARCHIVE_MEMBER_BYTES:
                    raise ValueError("Office archive contains a member that exceeds the 40 MB safety limit.")
                total_size += info.file_size
                if total_size > MAX_OFFICE_ARCHIVE_TOTAL_BYTES:
                    raise ValueError("Office archive exceeds the 100 MB uncompressed safety limit.")
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Invalid Office document archive: {exc}") from exc


def _order_pdf_layout_blocks(
    blocks: list[dict[str, Any]],
    page_width: float,
) -> tuple[list[dict[str, Any]], str]:
    """Reorder clearly detected two-column PDF text without changing source blocks.

    PyMuPDF's simple ``sort=True`` option sorts by coordinates, which can
    interleave the left and right columns line-by-line. This conservative
    routine detects two separated text columns and reads the left column
    top-to-bottom, followed by the right column. Full-width headers/footers
    are retained at the top/bottom. Pages with ambiguous spanning content
    fall back to the original order rather than guessing.
    """
    valid = []
    for block in blocks:
        try:
            x0, y0, x1, y1 = (float(value) for value in block["bbox"])
            text = str(block.get("text") or "").strip()
            if text and x1 > x0 and y1 > y0:
                valid.append((block, x0, y0, x1, y1))
        except (KeyError, TypeError, ValueError):
            continue

    if len(valid) < 6 or page_width <= 0:
        return blocks, "native_coordinate_order"

    # Restrict column detection to ordinary column-width text blocks. Wide
    # title, abstract, table and footer blocks are handled separately.
    narrow = [
        item for item in valid
        if (item[3] - item[1]) <= page_width * 0.62
        and (item[4] - item[2]) > 4
    ]
    centers = sorted((item[1] + item[3]) / 2 for item in narrow)
    if len(centers) < 4:
        return blocks, "native_coordinate_order"

    gaps = [(centers[index + 1] - centers[index], index) for index in range(len(centers) - 1)]
    largest_gap, split_index = max(gaps)
    if largest_gap < page_width * 0.12:
        return blocks, "native_coordinate_order"

    split_x = (centers[split_index] + centers[split_index + 1]) / 2
    left = [item for item in narrow if (item[1] + item[3]) / 2 < split_x]
    right = [item for item in narrow if (item[1] + item[3]) / 2 >= split_x]
    if len(left) < 2 or len(right) < 2:
        return blocks, "native_coordinate_order"

    # Confirm a real gutter between the two columns, not merely two clusters
    # of text within one column.
    median_left_edge = sorted(item[3] for item in left)[len(left) // 2]
    median_right_edge = sorted(item[1] for item in right)[len(right) // 2]
    if median_right_edge - median_left_edge < -page_width * 0.03:
        return blocks, "native_coordinate_order"

    body_top = min(item[2] for item in narrow)
    body_bottom = max(item[4] for item in narrow)
    top_wide, bottom_wide = [], []
    for item in valid:
        if item in narrow:
            continue
        if item[4] <= body_top + 2:
            top_wide.append(item)
        elif item[2] >= body_bottom - 2:
            bottom_wide.append(item)
        else:
            # A full-width block inside the body may be a spanning table or
            # figure. Do not reorder such a page heuristically.
            return blocks, "native_coordinate_order"

    ordered = (
        sorted(top_wide, key=lambda item: (item[2], item[1]))
        + sorted(left, key=lambda item: (item[2], item[1]))
        + sorted(right, key=lambda item: (item[2], item[1]))
        + sorted(bottom_wide, key=lambda item: (item[2], item[1]))
    )
    return [item[0] for item in ordered], "two_column_left_to_right"


def _validate_ocr_options(languages: str, dpi: int) -> None:
    if not isinstance(languages, str) or not languages.strip():
        raise ValueError("OCR language selection must be a non-empty language code.")
    language_codes = languages.strip().split("+")
    if any(
        not re.fullmatch(r"[A-Za-z0-9_./-]+", code)
        or code.startswith("-")
        for code in language_codes
    ):
        raise ValueError("OCR language selection contains an invalid language code.")
    if isinstance(dpi, bool) or not isinstance(dpi, int) or not MIN_OCR_DPI <= dpi <= MAX_OCR_DPI:
        raise ValueError(
            f"OCR DPI must be an integer between {MIN_OCR_DPI} and {MAX_OCR_DPI}."
        )


def load_pdf_pages(
    data: bytes,
    *,
    ocr_fallback: bool = True,
    ocr_languages: str = "eng",
    ocr_dpi: int = 300,
    min_native_characters: int = 80,
) -> list[dict[str, Any]]:
    """Extract every PDF page, using OCR on sparse or image-heavy pages."""
    _validate_ocr_options(ocr_languages, ocr_dpi)
    pymupdf = _import_pymupdf()
    pages = []
    ocr_status = get_ocr_status(ocr_languages) if ocr_fallback else {
        "available": False,
        "message": "OCR fallback is disabled for this document.",
    }
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Unable to open PDF: {exc}") from exc

    with document:
        if document.page_count > MAX_PDF_PAGES:
            raise ValueError(
                f"PDF contains {document.page_count} pages; the safety limit is {MAX_PDF_PAGES}."
            )
        for page_number, page in enumerate(document, start=1):
            warnings = []
            try:
                native = page.get_text("text", sort=True) or ""
            except TypeError:
                native = page.get_text("text") or ""
            except Exception as exc:
                native = ""
                warnings.append(f"native_text_extraction_error: {exc}")

            layout_blocks = []
            reading_order_method = "native_coordinate_order"
            native_text = native
            native_layout_reconstructed = False
            try:
                for block in page.get_text("blocks", sort=True):
                    if len(block) >= 5 and isinstance(block[4], str) and block[4].strip():
                        layout_blocks.append({
                            "bbox": [float(v) for v in block[:4]],
                            "text": block[4].strip(),
                            "block_type": int(block[6]) if len(block) > 6 else 0,
                        })
                ordered_blocks, reading_order_method = _order_pdf_layout_blocks(
                    layout_blocks, float(page.rect.width)
                )
                if reading_order_method == "two_column_left_to_right":
                    layout_blocks = ordered_blocks
                    native = "\n\n".join(block["text"] for block in ordered_blocks)
                    native_layout_reconstructed = True
            except Exception as exc:
                warnings.append(f"layout_block_extraction_error: {exc}")

            try:
                image_count = len(page.get_images(full=True))
            except Exception:
                image_count = 0

            native_count = _useful_chars(native)
            # Image-heavy pages with a small amount of selectable text are
            # often hybrid scans; attempt OCR rather than assuming they are done.
            should_ocr = (
                native_count < min_native_characters
                or (image_count > 0 and native_count < 300)
            )
            text, mode = native, "native_text"
            if ocr_fallback and should_ocr:
                if not ocr_status.get("available"):
                    warnings.append(
                        "ocr_unavailable: " + str(
                            ocr_status.get("message") or "Tesseract OCR is not ready."
                        )
                    )
                else:
                    try:
                        page_width_pt = float(page.rect.width)
                        page_height_pt = float(page.rect.height)
                        if (
                            not math.isfinite(page_width_pt)
                            or not math.isfinite(page_height_pt)
                            or page_width_pt <= 0
                            or page_height_pt <= 0
                        ):
                            raise ValueError("PDF page dimensions are not finite and positive.")
                        raster_width = math.ceil(page_width_pt * ocr_dpi / 72)
                        raster_height = math.ceil(page_height_pt * ocr_dpi / 72)
                        estimated_pixels = raster_width * raster_height
                    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
                        estimated_pixels = None
                        warnings.append(f"ocr_skipped_invalid_page_dimensions: {exc}")

                    if estimated_pixels is None:
                        pass
                    elif estimated_pixels > MAX_PDF_OCR_PIXELS:
                        warnings.append(
                            "ocr_skipped_page_pixel_limit: estimated "
                            f"{estimated_pixels:,} pixels exceeds the "
                            f"{MAX_PDF_OCR_PIXELS:,}-pixel OCR safety limit."
                        )
                    else:
                        try:
                            text_page = page.get_textpage_ocr(
                                language=ocr_languages, dpi=ocr_dpi, full=True
                            )
                            ocr_text = page.get_text(
                                "text", textpage=text_page, sort=True
                            ) or ""
                            if _useful_chars(ocr_text) > native_count:
                                text, mode = ocr_text, "ocr"
                                reading_order_method = "ocr_coordinate_order"
                            else:
                                warnings.append("ocr_attempted_but_did_not_improve_text")
                        except Exception as exc:
                            warnings.append(f"ocr_execution_failed: {exc}")

            if not text.strip():
                mode = "empty"
                warnings.append("no_extractable_text_on_page")

            pages.append({
                "page": page_number,
                "location": f"PDF page {page_number}",
                "text": text,
                "native_text": native_text if native_layout_reconstructed else None,
                "reading_order_method": reading_order_method,
                "extraction_mode": mode,
                "warnings": warnings,
                "layout_blocks": layout_blocks,
                "embedded_image_count": image_count,
                "native_character_count": native_count,
            })
    return pages


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _paragraph_segments(text: str, label: str) -> list[dict[str, Any]]:
    pieces = re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n"))
    segments = []
    paragraph_number = 0
    for piece in pieces:
        clean = piece.strip()
        if clean:
            paragraph_number += 1
            segments.append({
                "page": None,
                "location": f"{label} paragraph {paragraph_number}",
                "text": clean,
                "extraction_mode": "text",
                "warnings": [],
            })
    if not segments and text.strip():
        segments.append({
            "page": None, "location": f"{label} text",
            "text": text.strip(), "extraction_mode": "text", "warnings": [],
        })
    return segments


def _load_docx(data: bytes) -> list[dict[str, Any]]:
    try:
        from docx import Document
        from docx.oxml.text.paragraph import CT_P
        from docx.oxml.table import CT_Tbl
        from docx.text.paragraph import Paragraph
        from docx.table import Table
    except ImportError as exc:
        raise RuntimeError("DOCX support requires python-docx. Install requirements.txt.") from exc

    doc = Document(io.BytesIO(data))
    segments = []
    paragraph_no = 0
    table_no = 0
    # Iterate the document body in source order, retaining paragraph/table anchors.
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            paragraph_no += 1
            value = Paragraph(child, doc).text.strip()
            if value:
                segments.append({
                    "page": None,
                    "location": f"DOCX paragraph {paragraph_no}",
                    "text": value,
                    "extraction_mode": "docx_text",
                    "warnings": [],
                })
        elif isinstance(child, CT_Tbl):
            table_no += 1
            table = Table(child, doc)
            for row_no, row in enumerate(table.rows, start=1):
                cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
                cells = [cell for cell in cells if cell]
                if cells:
                    segments.append({
                        "page": None,
                        "location": f"DOCX table {table_no}, row {row_no}",
                        "text": " | ".join(cells),
                        "extraction_mode": "docx_table",
                        "warnings": [],
                    })
    # Headers and footers can contain method notes, document identifiers and
    # page-level context absent from the body. Keep them separate and labelled.
    for section_no, section in enumerate(doc.sections, start=1):
        for kind, container in (("header", section.header), ("footer", section.footer)):
            for para_no, paragraph in enumerate(container.paragraphs, start=1):
                value = paragraph.text.strip()
                if value:
                    segments.append({
                        "page": None,
                        "location": f"DOCX section {section_no} {kind} paragraph {para_no}",
                        "text": value,
                        "extraction_mode": f"docx_{kind}",
                        "warnings": [],
                    })
            for table_no, table in enumerate(container.tables, start=1):
                for row_no, row in enumerate(table.rows, start=1):
                    cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
                    cells = [cell for cell in cells if cell]
                    if cells:
                        segments.append({
                            "page": None,
                            "location": f"DOCX section {section_no} {kind} table {table_no}, row {row_no}",
                            "text": " | ".join(cells),
                            "extraction_mode": f"docx_{kind}_table",
                            "warnings": [],
                        })
    return segments


class _VisibleHTMLText(HTMLParser):
    BLOCK_TAGS = {
        "p", "div", "br", "li", "tr", "td", "th", "h1", "h2", "h3",
        "h4", "h5", "h6", "section", "article", "blockquote",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1
        elif not self.skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1
        elif not self.skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth and data.strip():
            self.parts.append(data.strip() + " ")


def _load_html(data: bytes) -> list[dict[str, Any]]:
    parser = _VisibleHTMLText()
    parser.feed(_decode_text(data))
    parser.close()
    text = re.sub(r"[ \t]+", " ", "".join(parser.parts))
    return _paragraph_segments(text, "HTML")


def _load_xml(data: bytes) -> list[dict[str, Any]]:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid XML document: {exc}") from exc
    # Extract at top-level section granularity to avoid duplicating nested text.
    elements = list(root) or [root]
    segments = []
    for index, element in enumerate(elements, start=1):
        text = " ".join(part.strip() for part in element.itertext() if part.strip())
        if text and len(text) >= 4:
            tag = element.tag.rsplit("}", 1)[-1]
            segments.append({
                "page": None,
                "location": f"XML section {tag} #{index}",
                "text": text,
                "extraction_mode": "xml_text",
                "warnings": [],
            })
    return segments


def _load_rtf(data: bytes) -> list[dict[str, Any]]:
    raw = _decode_text(data)
    # Decode RTF hex escapes and paragraph controls before stripping formatting.
    raw = re.sub(
        r"\\'([0-9a-fA-F]{2})",
        lambda m: bytes([int(m.group(1), 16)]).decode("cp1252", errors="replace"),
        raw,
    )
    raw = re.sub(r"\\(?:par|line)\b", "\n", raw, flags=re.I)
    raw = re.sub(r"\\tab\b", "\t", raw, flags=re.I)
    raw = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", raw)
    raw = raw.replace("{", " ").replace("}", " ")
    raw = raw.replace(r"\{", "{").replace(r"\}", "}").replace(r"\\", "\\")
    return _paragraph_segments(raw, "RTF")



def _load_json(data: bytes) -> list[dict[str, Any]]:
    try:
        obj = json.loads(_decode_text(data))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON document: {exc}") from exc

    # Re-import MoleculeTrace exports and other segment-based scientific exports
    # without flattening away their original page/segment anchors.
    if isinstance(obj, dict) and isinstance(obj.get("segments"), list):
        segments = []
        for index, item in enumerate(obj["segments"], start=1):
            if not isinstance(item, dict) or not str(item.get("text", "")).strip():
                continue
            page = item.get("page")
            segments.append({
                "page": page,
                "location": item.get("location") or (
                    f"JSON page {page}" if page is not None else f"JSON segment {index}"
                ),
                "text": str(item["text"]),
                "extraction_mode": "json_segment",
                "warnings": [],
            })
        if segments:
            return segments

    segments = []

    def walk(value: Any, path: str = "root") -> None:
        if isinstance(value, str):
            clean = value.strip()
            if len(clean) >= 8:
                segments.extend(_paragraph_segments(clean, f"JSON {path}"))
        elif isinstance(value, dict):
            if isinstance(value.get("text"), str):
                walk(value["text"], path + ".text")
                return
            for key, child in value.items():
                if str(key).lower() in {"url", "uri", "doi", "id", "uuid", "checksum"}:
                    continue
                walk(child, f"{path}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value, start=1):
                walk(child, f"{path}[{index}]")

    walk(obj)
    if not segments:
        raise ValueError("The JSON file contains no usable text fields or source segments.")
    return segments

def _load_csv(data: bytes, delimiter: str = ",", label: str = "CSV") -> list[dict[str, Any]]:
    text = _decode_text(data)
    segments = []
    for row_no, row in enumerate(csv.reader(io.StringIO(text), delimiter=delimiter), start=1):
        cells = [cell.strip() for cell in row if cell and cell.strip()]
        if cells:
            segments.append({
                "page": None,
                "location": f"{label} row {row_no}",
                "text": " | ".join(cells),
                "extraction_mode": "csv_row",
                "warnings": [],
            })
    return segments


def _load_xlsx(data: bytes) -> list[dict[str, Any]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise RuntimeError("XLSX support requires openpyxl. Install requirements.txt.") from exc
    workbook = load_workbook(
        io.BytesIO(data), read_only=True, data_only=False, keep_links=False
    )
    # A second sequential read exposes cached formula results where present.
    # Do not reopen an iterator from row 1 for every row: that becomes quadratic
    # on large read-only workbooks.
    cached_workbook = None
    segments = []
    total_estimated_cells = 0
    try:
        cached_workbook = load_workbook(
            io.BytesIO(data), read_only=True, data_only=True, keep_links=False
        )
        if len(workbook.worksheets) > MAX_XLSX_SHEETS:
            raise ValueError(
                f"XLSX workbook contains too many sheets (limit {MAX_XLSX_SHEETS})."
            )
        for sheet in workbook.worksheets:
            row_count = int(sheet.max_row or 0)
            column_count = int(sheet.max_column or 0)
            estimated_cells = row_count * column_count
            if row_count > MAX_XLSX_ROWS_PER_SHEET:
                raise ValueError(
                    f"XLSX sheet {sheet.title} exceeds the {MAX_XLSX_ROWS_PER_SHEET:,}-row safety limit."
                )
            if column_count > MAX_XLSX_COLUMNS_PER_SHEET:
                raise ValueError(
                    f"XLSX sheet {sheet.title} exceeds the {MAX_XLSX_COLUMNS_PER_SHEET:,}-column safety limit."
                )
            if estimated_cells > MAX_XLSX_CELLS_PER_SHEET:
                raise ValueError(
                    f"XLSX sheet {sheet.title} exceeds the {MAX_XLSX_CELLS_PER_SHEET:,}-cell safety limit."
                )
            total_estimated_cells += estimated_cells
            if total_estimated_cells > MAX_XLSX_TOTAL_CELLS:
                raise ValueError(
                    f"XLSX workbook exceeds the {MAX_XLSX_TOTAL_CELLS:,}-cell total safety limit."
                )

            cached_sheet = (
                cached_workbook[sheet.title]
                if sheet.title in cached_workbook.sheetnames else None
            )
            cached_rows = (
                cached_sheet.iter_rows(values_only=True)
                if cached_sheet is not None else None
            )
            for row_no, row in enumerate(sheet.iter_rows(values_only=False), start=1):
                cached_row = next(cached_rows, ()) if cached_rows is not None else ()
                cells = []
                for col_no, cell in enumerate(row):
                    value = cell.value
                    if value is None:
                        continue
                    rendered = str(value).strip()
                    cached_value = cached_row[col_no] if col_no < len(cached_row) else None
                    if isinstance(value, str) and value.startswith("=") and cached_value is not None:
                        rendered += f" [cached result: {cached_value}]"
                    if rendered:
                        cells.append(rendered)
                if cells:
                    segments.append({
                        "page": None,
                        "location": f"XLSX sheet {sheet.title}, row {row_no}",
                        "text": " | ".join(cells),
                        "extraction_mode": "xlsx_row_with_formula_context",
                        "warnings": [],
                    })
    finally:
        workbook.close()
        if cached_workbook is not None:
            cached_workbook.close()
    return segments


def _load_pptx(data: bytes) -> list[dict[str, Any]]:
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise RuntimeError("PPTX support requires python-pptx. Install requirements.txt.") from exc
    presentation = Presentation(io.BytesIO(data))
    segments = []
    for slide_no, slide in enumerate(presentation.slides, start=1):
        parts = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                value = shape.text.strip()
                if value:
                    parts.append(value)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        if parts:
            segments.append({
                "page": None,
                "location": f"PPTX slide {slide_no}",
                "text": "\n".join(parts),
                "extraction_mode": "pptx_slide",
                "warnings": [],
            })
        # Speaker notes frequently hold experimental detail omitted from the
        # visible slide. Preserve them as a distinct source segment.
        try:
            notes = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            notes = ""
        if notes:
            segments.append({
                "page": None,
                "location": f"PPTX slide {slide_no} speaker notes",
                "text": notes,
                "extraction_mode": "pptx_speaker_notes",
                "warnings": [],
            })
    return segments



def _load_image(data: bytes, filename: str, languages: str = "eng") -> list[dict[str, Any]]:
    """OCR a standalone scientific image while retaining its file-level source."""
    try:
        from PIL import Image
        image = Image.open(io.BytesIO(data))
        width, height = image.size
        if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
            raise ValueError(
                f"Image dimensions exceed the {MAX_IMAGE_PIXELS:,}-pixel safety limit."
            )
        image.verify()
    except Exception as exc:
        if isinstance(exc, ValueError) and "safety limit" in str(exc):
            raise
        raise ValueError(f"Invalid or unsupported image file: {exc}") from exc

    status = get_ocr_status(languages)
    if not status.get("available"):
        return [{
            "page": None,
            "location": f"Image {filename}",
            "text": "",
            "extraction_mode": "image_ocr_unavailable",
            "warnings": [status.get("message", "OCR is not ready.")],
        }]

    executable = status["executable"]
    try:
        result = subprocess.run(
            [executable, "stdin", "stdout", "-l", languages, "--psm", "3"],
            input=data, capture_output=True, timeout=90, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"OCR timed out while processing {filename}.") from exc
    except OSError as exc:
        raise RuntimeError(f"Unable to execute Tesseract OCR: {exc}") from exc

    text = _decode_text(result.stdout or b"").strip()
    warnings = []
    if result.returncode != 0:
        stderr = _decode_text(result.stderr or b"").strip()
        warnings.append(f"tesseract_exit_{result.returncode}: {stderr[:500]}")
    if not text:
        warnings.append("no_text_recognized_in_image")
    return [{
        "page": None,
        "location": f"Image {filename}",
        "text": text,
        "extraction_mode": "image_ocr",
        "warnings": warnings,
        "ocr_languages": languages,
    }]


def _odf_xml(data: bytes, member: str = "content.xml") -> ET.Element:
    """Read a bounded OpenDocument XML member without extracting the archive."""
    _validate_office_archive(data)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = archive.getinfo(member)
            if info.file_size > 40 * 1024 * 1024:
                raise ValueError(f"OpenDocument member {member} exceeds the 40 MB safety limit.")
            payload = archive.read(member)
        return ET.fromstring(payload)
    except (KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        raise ValueError(f"Invalid OpenDocument file or missing {member}: {exc}") from exc


def _load_odt(data: bytes) -> list[dict[str, Any]]:
    root = _odf_xml(data)
    segments = []
    paragraph_no = 0
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag not in {"p", "h"}:
            continue
        value = "".join(element.itertext()).strip()
        if value:
            paragraph_no += 1
            segments.append({
                "page": None, "location": f"ODT paragraph {paragraph_no}",
                "text": value, "extraction_mode": "odt_text", "warnings": [],
            })
    return segments


def _load_ods(data: bytes) -> list[dict[str, Any]]:
    root = _odf_xml(data)
    segments = []
    sheet_no = 0
    for table in (node for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "table"):
        sheet_no += 1
        sheet_name = table.attrib.get("{urn:oasis:names:tc:opendocument:xmlns:table:1.0}name", f"Sheet {sheet_no}")
        row_no = 0
        for row in (node for node in table if node.tag.rsplit("}", 1)[-1] == "table-row"):
            row_no += 1
            cells = []
            for cell in row:
                if cell.tag.rsplit("}", 1)[-1] not in {"table-cell", "covered-table-cell"}:
                    continue
                value = " ".join(part.strip() for part in cell.itertext() if part.strip())
                formula = next((v for k, v in cell.attrib.items() if k.endswith("formula")), None)
                if value:
                    cells.append(f"{value} [formula: {formula}]" if formula else value)
            if cells:
                segments.append({
                    "page": None, "location": f"ODS sheet {sheet_name}, row {row_no}",
                    "text": " | ".join(cells), "extraction_mode": "ods_row", "warnings": [],
                })
    return segments


def _load_odp(data: bytes) -> list[dict[str, Any]]:
    root = _odf_xml(data)
    segments = []
    slide_no = 0
    for slide in (node for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "page"):
        slide_no += 1
        values = []
        for element in slide.iter():
            if element.tag.rsplit("}", 1)[-1] in {"p", "h"}:
                value = "".join(element.itertext()).strip()
                if value:
                    values.append(value)
        if values:
            segments.append({
                "page": None, "location": f"ODP slide {slide_no}",
                "text": "\n".join(values), "extraction_mode": "odp_slide", "warnings": [],
            })
    return segments


def _load_zip_archive(data: bytes, *, ocr_fallback: bool, ocr_languages: str, ocr_dpi: int) -> list[dict[str, Any]]:
    """Process supported files inside ZIP archives with strict resource/path limits."""
    max_entries = MAX_ZIP_ENTRIES
    max_total_uncompressed = MAX_ZIP_TOTAL_BYTES
    max_member_size = MAX_ZIP_MEMBER_BYTES
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Invalid ZIP archive: {exc}") from exc
    segments = []
    total_size = 0
    with archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        if len(members) > max_entries:
            raise ValueError(f"ZIP archive contains {len(members)} files; the safety limit is {max_entries}.")
        for info in members:
            member_path = PurePosixPath(info.filename)
            if member_path.is_absolute() or ".." in member_path.parts or "\\" in info.filename:
                continue
            if info.flag_bits & 0x1:
                continue
            total_size += info.file_size
            if info.file_size > max_member_size or total_size > max_total_uncompressed:
                raise ValueError("ZIP archive exceeds MoleculeTrace safety limits (25 MB per file; 100 MB total).")
            extension = member_path.suffix.lower().lstrip(".")
            if extension not in SUPPORTED_EXTENSIONS or extension == "zip":
                continue
            payload = archive.read(info)
            try:
                child_segments = load_document(
                    payload, member_path.name, ocr_fallback=ocr_fallback,
                    ocr_languages=ocr_languages, ocr_dpi=ocr_dpi,
                )
            except Exception as exc:
                segments.append({
                    "page": None, "location": f"ZIP member {info.filename}", "text": "",
                    "extraction_mode": "archive_member_error",
                    "warnings": [f"member_not_processed: {exc}"],
                })
                continue
            for segment in child_segments:
                segment["location"] = f"ZIP {info.filename} → {segment.get('location') or member_path.name}"
                segment["archive_member"] = info.filename
                segments.append(segment)
    if not segments:
        raise ValueError("ZIP archive contains no supported, readable scientific documents.")
    return segments

def load_document(
    data: bytes,
    filename: str,
    *,
    ocr_fallback: bool = True,
    ocr_languages: str = "eng",
    ocr_dpi: int = 300,
) -> list[dict[str, Any]]:
    """Dispatch a document to its format-specific text/layout extractor."""
    _validate_ocr_options(ocr_languages, ocr_dpi)
    extension = PurePosixPath(filename).suffix.lower().lstrip(".")
    if not data:
        raise ValueError("The uploaded document is empty.")
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError(
            f"Document exceeds the {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB upload safety limit."
        )
    if extension in {"docx", "xlsx", "pptx", "odt", "ods", "odp"}:
        _validate_office_archive(data)

    if extension in {"png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"}:
        return _load_image(data, filename, ocr_languages)
    if extension == "pdf":
        return load_pdf_pages(
            data,
            ocr_fallback=ocr_fallback,
            ocr_languages=ocr_languages,
            ocr_dpi=ocr_dpi,
        )
    if extension == "docx":
        return _load_docx(data)
    if extension in {"txt", "md"}:
        return _paragraph_segments(_decode_text(data), extension.upper())
    if extension in {"html", "htm"}:
        return _load_html(data)
    if extension == "xml":
        return _load_xml(data)
    if extension == "rtf":
        return _load_rtf(data)
    if extension == "csv":
        return _load_csv(data, ",", "CSV")
    if extension == "tsv":
        return _load_csv(data, "\t", "TSV")
    if extension == "json":
        return _load_json(data)
    if extension == "xlsx":
        return _load_xlsx(data)
    if extension == "pptx":
        return _load_pptx(data)
    if extension == "odt":
        return _load_odt(data)
    if extension == "ods":
        return _load_ods(data)
    if extension == "odp":
        return _load_odp(data)
    if extension == "zip":
        return _load_zip_archive(
            data, ocr_fallback=ocr_fallback, ocr_languages=ocr_languages, ocr_dpi=ocr_dpi
        )

    raise ValueError(
        f"Unsupported file type '.{extension}'. Supported formats: "
        + ", ".join(f".{ext}" for ext in SUPPORTED_EXTENSIONS)
    )
