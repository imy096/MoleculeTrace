#!/usr/bin/env python3
"""Randomized PDF layout/OCR stress benchmark for MoleculeTrace.

Uses open-access environmental, ecology and remote-sensing papers. Tests
document ingestion, layout metadata, OCR, source references, repeatability,
and report export. It is not a positive chemistry-procedure recall benchmark.
Only metadata and aggregate metrics are saved; article text/PDFs stay in memory.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import random
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

import pymupdf
from PIL import Image, ImageDraw

from engine.extraction.document_loader import get_ocr_status, load_document
from engine.extraction.procedure_extractor import ENGINE_VERSION, extract_procedures
from engine.reports.pdf_report import build_evidence_csv, build_pdf_report

SEED = int(os.environ.get("MOLECULETRACE_BENCHMARK_SEED", "20261209"))
MAX_PDF_BYTES = 45 * 1024 * 1024
MIN_SUCCESSFUL_ARTICLES = 10
OCR_ARTICLE_COUNT = 3
MIN_OCR_WORD_RECALL = 0.45
OUTPUT_DIR = Path("article_stress_benchmark_output")

ARTICLES = {
    "plos_0300473": {
        "stratum": "PLOS",
        "title": "Land-use classification based on high-resolution remote sensing imagery and deep learning models",
        "doi": "10.1371/journal.pone.0300473",
        "url": "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0300473&type=printable",
    },
    "plos_0312585": {
        "stratum": "PLOS",
        "title": "Automated mapping of land cover in Google Earth Engine platform using multispectral Sentinel-2 and MODIS image products",
        "doi": "10.1371/journal.pone.0312585",
        "url": "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0312585&type=printable",
    },
    "plos_0288694": {
        "stratum": "PLOS",
        "title": "Mapping, intensities and future prediction of land use/land cover dynamics using Google Earth Engine and CA-artificial neural network model",
        "doi": "10.1371/journal.pone.0288694",
        "url": "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0288694&type=printable",
    },
    "plos_0301134": {
        "stratum": "PLOS",
        "title": "SLMFNet: Enhancing land cover classification of remote sensing images through selective attentions and multi-level feature fusion",
        "doi": "10.1371/journal.pone.0301134",
        "url": "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0301134&type=printable",
    },
    "plos_0288121": {
        "stratum": "PLOS",
        "title": "Deep learning workflow to support in-flight processing of digital aerial imagery for wildlife population surveys",
        "doi": "10.1371/journal.pone.0288121",
        "url": "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0288121&type=printable",
    },
    "frontiers_1188635": {
        "stratum": "Frontiers",
        "title": "An integrated hierarchical classification and machine learning approach for mapping land use and land cover in complex social-ecological systems",
        "doi": "10.3389/frsen.2023.1188635",
        "url": "https://public-pages-files-2025.frontiersin.org/journals/remote-sensing/articles/10.3389/frsen.2023.1188635/pdf",
    },
    "frontiers_1378443": {
        "stratum": "Frontiers",
        "title": "Comparison of machine and deep learning algorithms using Google Earth Engine and Python for land classifications",
        "doi": "10.3389/fenvs.2024.1378443",
        "url": "https://public-pages-files-2025.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2024.1378443/pdf",
    },
    "frontiers_1329517": {
        "stratum": "Frontiers",
        "title": "Lightweight land cover classification via semantic segmentation of remote sensing imagery and analysis of influencing factors",
        "doi": "10.3389/fenvs.2024.1329517",
        "url": "https://public-pages-files-2025.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2024.1329517/pdf",
    },
    "frontiers_1446641": {
        "stratum": "Frontiers",
        "title": "Comparative study of machine learning methods for mapping forest fire areas using Sentinel-1B and 2A imagery",
        "doi": "10.3389/frsen.2024.1446641",
        "url": "https://public-pages-files-2025.frontiersin.org/journals/remote-sensing/articles/10.3389/frsen.2024.1446641/pdf",
    },
    "frontiers_1374862": {
        "stratum": "Frontiers",
        "title": "Machine learning versus deep learning in land system science: a decision-making framework for effective land classification",
        "doi": "10.3389/frsen.2024.1374862",
        "url": "https://public-pages-files-2025.frontiersin.org/journals/remote-sensing/articles/10.3389/frsen.2024.1374862/pdf",
    },
    "springer_00299_7": {
        "stratum": "Springer",
        "title": "Transformer models for Land Cover Classification with Satellite Image Time Series",
        "doi": "10.1007/s41064-024-00299-7",
        "url": "https://link.springer.com/content/pdf/10.1007/s41064-024-00299-7.pdf",
    },
    "springer_00198_1": {
        "stratum": "Springer",
        "title": "Artificial intelligence in environmental monitoring: in-depth analysis",
        "doi": "10.1007/s44163-024-00198-1",
        "url": "https://link.springer.com/content/pdf/10.1007/s44163-024-00198-1.pdf",
    },
    "springer_00103_7": {
        "stratum": "Springer",
        "title": "Artificial Intelligence in Landscape Ecology: Recent Advances, Perspectives, and Opportunities",
        "doi": "10.1007/s40823-024-00103-7",
        "url": "https://link.springer.com/content/pdf/10.1007/s40823-024-00103-7.pdf",
    },
    "nature_55240_8": {
        "stratum": "Nature",
        "title": "Challenges in data-driven geospatial modeling for environmental research and practice",
        "doi": "10.1038/s41467-024-55240-8",
        "url": "https://www.nature.com/articles/s41467-024-55240-8.pdf",
    },
    "nature_52241_5": {
        "stratum": "Nature",
        "title": "Large disagreements in estimates of urban land across scales and their implications",
        "doi": "10.1038/s41467-024-52241-5",
        "url": "https://www.nature.com/articles/s41467-024-52241-5.pdf",
    },
    "nature_52468_2": {
        "stratum": "Nature",
        "title": "Characterizing the structural complexity of the Earth’s forests with spaceborne lidar",
        "doi": "10.1038/s41467-024-52468-2",
        "url": "https://www.nature.com/articles/s41467-024-52468-2.pdf",
    },
    "nature_45606_3": {
        "stratum": "Nature",
        "title": "Mapping the global distribution of C4 vegetation using observations and optimality theory",
        "doi": "10.1038/s41467-024-45606-3",
        "url": "https://www.nature.com/articles/s41467-024-45606-3.pdf",
    },
    "nature_srep_75329_w": {
        "stratum": "Nature Portfolio",
        "title": "A new strategy based on multi-source remote sensing data for improving the accuracy of land use/cover change classification",
        "doi": "10.1038/s41598-024-75329-w",
        "url": "https://www.nature.com/articles/s41598-024-75329-w.pdf",
    },
}

STRATUM_ALLOCATION = {
    "PLOS": 3,
    "Frontiers": 3,
    "Springer": 2,
    "Nature": 3,
    "Nature Portfolio": 1,
}

TABLE_RE = re.compile(r"(?im)^\s*(?:table|tab)\.?\s+(?:\d+|[ivxlcdm]+)\b")
FIGURE_RE = re.compile(r"(?im)^\s*(?:figure|fig)\.?\s+(?:\d+|[ivxlcdm]+)\b")


def choose_sample():
    rng = random.Random(SEED)
    selected = []
    for stratum, count in STRATUM_ALLOCATION.items():
        candidates = [
            (article_id, article)
            for article_id, article in ARTICLES.items()
            if article["stratum"] == stratum
        ]
        if len(candidates) < count:
            raise RuntimeError(f"Insufficient candidates in {stratum}")
        selected.extend(rng.sample(candidates, count))
    return selected


def download_pdf(url):
    request = Request(
        url,
        headers={
            "User-Agent": "MoleculeTrace-Document-Stress-Benchmark/1.0",
            "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.5",
        },
    )
    with urlopen(request, timeout=90) as response:
        data = response.read(MAX_PDF_BYTES + 1)
        content_type = response.headers.get("Content-Type", "unknown")
    if len(data) > MAX_PDF_BYTES:
        raise ValueError("PDF exceeds the 45 MB benchmark limit")
    if not data.startswith(b"%PDF-"):
        raise ValueError(f"Publisher did not return a PDF (Content-Type: {content_type})")
    return data


def normalize_space(value):
    return re.sub(r"\s+", " ", value or "").strip()


def stable_segments_signature(segments):
    stable = []
    for segment in segments:
        stable.append({
            "page": segment.get("page"),
            "location": segment.get("location"),
            "text": segment.get("text", ""),
            "extraction_mode": segment.get("extraction_mode"),
            "reading_order_method": segment.get("reading_order_method"),
            "warnings": segment.get("warnings") or [],
            "embedded_image_count": segment.get("embedded_image_count", 0),
            "layout_blocks": segment.get("layout_blocks") or [],
        })
    payload = json.dumps(stable, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def stable_procedure_signature(procedures):
    payload = json.dumps(procedures, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def token_set(value):
    return set(re.findall(r"[a-z]{3,}", (value or "").lower()))


def render_as_image_only_pdf(pdf_bytes, page_index, dpi=220):
    """Render one real article page to an image-only PDF to exercise OCR."""
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as source:
        page = source.load_page(page_index)
        scale = dpi / 72.0
        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale),
            alpha=False,
            colorspace=pymupdf.csRGB,
        )
        scan = pymupdf.open()
        scan_page = scan.new_page(width=page.rect.width, height=page.rect.height)
        scan_page.insert_image(scan_page.rect, stream=pixmap.tobytes("png"))
        result = scan.tobytes(garbage=4, deflate=True)
        scan.close()
    return result


def run_ocr_stress(pdf_bytes, segments):
    candidates = [
        (index, segment)
        for index, segment in enumerate(segments)
        if len(normalize_space(str(segment.get("text") or ""))) >= 500
    ]
    if not candidates:
        return {"status": "skipped", "reason": "No page had enough native text for OCR comparison."}

    rng = random.Random(SEED + len(pdf_bytes) % 997)
    page_index, source_segment = rng.choice(candidates)
    expected_text = str(source_segment.get("text") or "")
    scan_pdf = render_as_image_only_pdf(pdf_bytes, page_index, dpi=220)
    ocr_segments = load_document(
        scan_pdf,
        "image_only_article_page.pdf",
        ocr_fallback=True,
        ocr_languages="eng",
        ocr_dpi=300,
    )
    ocr_text = "\n".join(str(item.get("text") or "") for item in ocr_segments)
    expected_tokens = token_set(expected_text)
    recognized_tokens = token_set(ocr_text)
    recall = (
        len(expected_tokens & recognized_tokens) / len(expected_tokens)
        if expected_tokens else None
    )
    mode = ocr_segments[0].get("extraction_mode") if ocr_segments else "no_segment"
    char_count = len(normalize_space(ocr_text))
    passed = bool(
        mode == "ocr"
        and char_count >= 200
        and recall is not None
        and recall >= MIN_OCR_WORD_RECALL
    )
    return {
        "status": "passed" if passed else "needs_review",
        "original_pdf_page": source_segment.get("page"),
        "ocr_pdf_mode": mode,
        "ocr_characters": char_count,
        "source_unique_words": len(expected_tokens),
        "matched_unique_words": len(expected_tokens & recognized_tokens),
        "unique_word_recall": round(recall, 4) if recall is not None else None,
        "warning_count": sum(len(item.get("warnings") or []) for item in ocr_segments),
        "threshold": MIN_OCR_WORD_RECALL,
    }


def process_article(article_id, article, do_ocr=False):
    started = time.monotonic()
    record = {
        "article_id": article_id,
        "stratum": article["stratum"],
        "title": article["title"],
        "doi": article["doi"],
        "status": "failed",
    }
    try:
        pdf_bytes = download_pdf(article["url"])
        record["download_bytes"] = len(pdf_bytes)
        record["sha256"] = hashlib.sha256(pdf_bytes).hexdigest()

        first = load_document(pdf_bytes, f"{article_id}.pdf", ocr_fallback=False)
        second = load_document(pdf_bytes, f"{article_id}.pdf", ocr_fallback=False)
        if not first:
            raise ValueError("PDF loader returned no page segments")

        page_count = len(first)
        page_texts = [str(segment.get("text") or "") for segment in first]
        normalized_pages = [normalize_space(value) for value in page_texts]
        readable_pages = sum(len(value) >= 80 for value in normalized_pages)
        layout_methods = Counter(
            str(segment.get("reading_order_method") or "not_reported")
            for segment in first
        )
        image_pages = sum(int(segment.get("embedded_image_count") or 0) > 0 for segment in first)
        table_pages = sum(bool(TABLE_RE.search(value)) for value in page_texts)
        figure_pages = sum(bool(FIGURE_RE.search(value)) for value in page_texts)
        block_pages = sum(len(segment.get("layout_blocks") or []) >= 6 for segment in first)
        page_refs_ok = all(
            segment.get("page") == index
            and segment.get("location") == f"PDF page {index}"
            for index, segment in enumerate(first, start=1)
        )
        repeatable_text = stable_segments_signature(first) == stable_segments_signature(second)

        procedures_first = extract_procedures(first)
        procedures_second = extract_procedures(second)
        repeatable_procedures = (
            stable_procedure_signature(procedures_first)
            == stable_procedure_signature(procedures_second)
        )

        candidate_page_refs_valid = 0
        candidate_page_refs_total = 0
        candidate_quote_checks = 0
        candidate_quote_matches = 0
        page_text_by_number = {
            segment.get("page"): normalize_space(str(segment.get("text") or ""))
            for segment in first
        }
        for procedure in procedures_first:
            for page in procedure.get("source_pages") or []:
                candidate_page_refs_total += 1
                if page in page_text_by_number:
                    candidate_page_refs_valid += 1
            for evidence in procedure.get("evidence") or []:
                quote = normalize_space(str(evidence.get("quote") or ""))
                page = evidence.get("source_page")
                if quote and page is not None:
                    candidate_quote_checks += 1
                    if quote in page_text_by_number.get(page, ""):
                        candidate_quote_matches += 1

        record.update({
            "status": "processed",
            "pdf_pages": page_count,
            "readable_pages_80_chars": readable_pages,
            "page_text_coverage": round(readable_pages / page_count, 4) if page_count else 0.0,
            "total_extracted_characters": sum(len(value) for value in page_texts),
            "ingestion_warning_count": sum(len(segment.get("warnings") or []) for segment in first),
            "layout_method_counts": dict(layout_methods),
            "two_column_pages": layout_methods.get("two_column_left_to_right", 0),
            "pages_with_embedded_images": image_pages,
            "pages_with_table_labels": table_pages,
            "pages_with_figure_captions": figure_pages,
            "pages_with_six_or_more_layout_blocks": block_pages,
            "page_reference_integrity": page_refs_ok,
            "repeatable_native_extraction": repeatable_text,
            "repeatable_procedure_extraction": repeatable_procedures,
            "procedure_candidate_count": len(procedures_first),
            "procedure_candidates_for_review": [
                {
                    "heading": str(item.get("heading") or "")[:160],
                    "source_pages": item.get("source_pages") or [],
                    "source_locations": item.get("source_locations") or [],
                    "detection_method": item.get("detection_method"),
                    "candidate_signal_score": item.get("candidate_signal_score"),
                }
                for item in procedures_first
            ],
            "candidate_page_reference_rate": (
                round(candidate_page_refs_valid / candidate_page_refs_total, 4)
                if candidate_page_refs_total else None
            ),
            "candidate_evidence_quote_match_rate": (
                round(candidate_quote_matches / candidate_quote_checks, 4)
                if candidate_quote_checks else None
            ),
        })
        if do_ocr:
            record["ocr_stress"] = run_ocr_stress(pdf_bytes, first)
    except Exception as exc:
        record["error"] = f"{type(exc).__name__}: {exc}"[:500]
    finally:
        record["elapsed_seconds"] = round(time.monotonic() - started, 2)
    return record


def run_structural_fixture_tests():
    """Controlled layout fixtures isolate two-column, table-text and image handling."""
    results = {}

    # Two columns: six separate text blocks with a clear central gutter.
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(pymupdf.Rect(40, 24, 555, 58), "LAYOUT FIXTURE HEADER", fontsize=14)
    for index, y in enumerate((90, 165, 240), start=1):
        page.insert_textbox(
            pymupdf.Rect(40, y, 270, y + 42),
            f"LEFT_BLOCK_{index} left column paragraph with distinct marker {index}.",
            fontsize=9,
        )
        page.insert_textbox(
            pymupdf.Rect(325, y, 555, y + 42),
            f"RIGHT_BLOCK_{index} right column paragraph with distinct marker {index}.",
            fontsize=9,
        )
    two_column_pdf = doc.tobytes(garbage=4, deflate=True)
    doc.close()
    segments = load_document(two_column_pdf, "two_column_fixture.pdf", ocr_fallback=False)
    segment = segments[0]
    extracted = str(segment.get("text") or "")
    markers = [f"LEFT_BLOCK_{i}" for i in range(1, 4)] + [f"RIGHT_BLOCK_{i}" for i in range(1, 4)]
    positions = [extracted.find(marker) for marker in markers]
    order_ok = all(position >= 0 for position in positions) and positions == sorted(positions)
    two_column_ok = (
        segment.get("reading_order_method") == "two_column_left_to_right"
        and order_ok
    )
    results["two_column"] = {
        "status": "passed" if two_column_ok else "failed",
        "reading_order_method": segment.get("reading_order_method"),
        "block_count": len(segment.get("layout_blocks") or []),
        "left_to_right_order_preserved": order_ok,
    }

    # Table-like text and a genuine embedded image on one PDF page.
    image = Image.new("RGB", (320, 160), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((12, 12, 308, 148), outline="black", width=3)
    draw.line((20, 80, 300, 80), fill="black", width=2)
    draw.line((160, 20, 160, 140), fill="black", width=2)
    image_bytes = io.BytesIO()
    image.save(image_bytes, format="PNG")

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(
        pymupdf.Rect(40, 35, 555, 72),
        "Table 1. Example observation counts",
        fontsize=11,
    )
    page.insert_textbox(
        pymupdf.Rect(40, 82, 555, 165),
        "Site | Visit | Count\nNorth | 1 | 12\nSouth | 2 | 9",
        fontsize=10,
    )
    page.insert_textbox(
        pymupdf.Rect(40, 180, 555, 215),
        "Figure 1. Schematic monitoring locations.",
        fontsize=11,
    )
    page.insert_image(
        pymupdf.Rect(40, 225, 340, 375),
        stream=image_bytes.getvalue(),
    )
    table_figure_pdf = doc.tobytes(garbage=4, deflate=True)
    doc.close()

    table_segments = load_document(
        table_figure_pdf, "table_figure_fixture.pdf", ocr_fallback=False
    )
    table_segment = table_segments[0]
    table_text = str(table_segment.get("text") or "")
    table_seen = bool(TABLE_RE.search(table_text)) and "North" in table_text and "South" in table_text
    figure_seen = bool(FIGURE_RE.search(table_text))
    image_seen = int(table_segment.get("embedded_image_count") or 0) > 0
    results["table_figure"] = {
        "status": "passed" if table_seen and figure_seen and image_seen else "failed",
        "table_caption_and_cell_text_preserved": table_seen,
        "figure_caption_preserved": figure_seen,
        "embedded_image_detected": image_seen,
        "embedded_image_count": table_segment.get("embedded_image_count", 0),
    }
    return results


def run_report_export_smoke_test():
    """Exercise PDF/CSV export with a harmless synthetic field-observation record."""
    source_text = (
        "Field observation record. "
        "A field notebook was used to record each observation. "
        "The observer recorded the location and time of each visit."
    )
    source_quote = "A field notebook was used to record each observation."
    candidate = {
        "procedure_id": "SAFE-FIXTURE-001",
        "heading": "Environmental field observation record",
        "source_pages": [1],
        "source_locations": ["PDF page 1"],
        "detection_method": "controlled_benchmark_fixture",
        "procedure_text": source_text,
        "characterization_text": "",
        "truncated": False,
        "field_status": [],
        "characterization_field_status": [],
        "evidence": [{
            "field": "field_observation",
            "matched_text": "field notebook",
            "canonical_name": "",
            "contextual_role": "record keeping",
            "source_section": "procedure",
            "source_page": 1,
            "source_location": "PDF page 1",
            "quote": source_quote,
            "quote_truncated": False,
        }],
        "chemical_entities": [],
        "structured_experiment": {},
        "candidate_signal_score": 20,
        "score_semantics": "Synthetic fixture only; not an accuracy score.",
        "review_status": "pending_human_review",
        "review_notes": "Controlled report-export smoke test.",
        "related_document_context": [],
        "warnings": [],
    }
    summary = {
        "characters_extracted": len(source_text),
        "segments": 1,
        "pdf_pages": 1,
        "ocr_segments": 0,
        "two_column_pages": 0,
        "reading_order_methods": {"native_coordinate_order": 1},
        "extraction_modes": {"native_text": 1},
        "ingestion_warnings": [],
    }

    def make_report():
        return build_pdf_report(
            file_name="safe_field_observation_fixture.pdf",
            prototype_version="0.9.6",
            extraction_engine_version=ENGINE_VERSION,
            document_summary=summary,
            candidate_procedures=[candidate],
            full_text=source_text,
            report_mode="Comprehensive",
            include_evidence=True,
            include_full_text=False,
        )

    pdf_one = make_report()
    pdf_two = make_report()

    def extract_pdf_text(data):
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return normalize_space("\n".join(page.get_text("text") for page in doc))

    report_text_one = extract_pdf_text(pdf_one)
    report_text_two = extract_pdf_text(pdf_two)
    canonical_one = re.sub(
        r"Generated:.*?Extraction engine:.*?Document ingestion summary",
        "Document ingestion summary",
        report_text_one,
    )
    canonical_two = re.sub(
        r"Generated:.*?Extraction engine:.*?Document ingestion summary",
        "Document ingestion summary",
        report_text_two,
    )
    csv_bytes = build_evidence_csv([candidate])
    csv_text = csv_bytes.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(csv_text)))

    required_strings = [
        "Environmental field observation record",
        "PDF page 1",
        "pending human review",
        source_quote,
    ]
    report_contains_required = all(value in report_text_one for value in required_strings)
    csv_contains_source = any(
        row.get("source_page") == "1"
        and row.get("source_location") == "PDF page 1"
        and row.get("evidence_quote") == source_quote
        for row in rows
    )
    with pymupdf.open(stream=pdf_one, filetype="pdf") as report_doc:
        report_page_count = len(report_doc)
    return {
        "status": "passed" if report_contains_required and csv_contains_source else "failed",
        "pdf_bytes": len(pdf_one),
        "pdf_pages": report_page_count,
        "pdf_contains_heading_source_review_and_quote": report_contains_required,
        "csv_row_count": len(rows),
        "csv_contains_source_page_location_and_quote": csv_contains_source,
        "repeatable_report_text": canonical_one == canonical_two,
        "report_text_sha256": hashlib.sha256(canonical_one.encode("utf-8")).hexdigest(),
        "csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
    }


def run_loader_error_smoke_tests():
    results = {}
    try:
        load_document(b"", "empty.pdf")
        results["empty_file_rejected"] = False
    except ValueError:
        results["empty_file_rejected"] = True
    try:
        load_document(b"not a PDF", "broken.pdf")
        results["invalid_pdf_rejected"] = False
    except ValueError:
        results["invalid_pdf_rejected"] = True
    return results


def build_report(results, selected, ocr_status, structural_smoke, report_smoke, error_smoke):
    processed = [item for item in results if item["status"] == "processed"]
    total_pages = sum(item.get("pdf_pages", 0) for item in processed)
    readable_pages = sum(item.get("readable_pages_80_chars", 0) for item in processed)
    ocr_cases = [
        item.get("ocr_stress") for item in processed
        if item.get("ocr_stress") is not None
    ]
    ocr_passes = sum(item.get("status") == "passed" for item in ocr_cases)
    total_two_column = sum(item.get("two_column_pages", 0) for item in processed)
    total_table_pages = sum(item.get("pages_with_table_labels", 0) for item in processed)
    total_figure_pages = sum(item.get("pages_with_figure_captions", 0) for item in processed)
    total_image_pages = sum(item.get("pages_with_embedded_images", 0) for item in processed)
    repeatable_articles = sum(
        item.get("repeatable_native_extraction") is True
        and item.get("repeatable_procedure_extraction") is True
        for item in processed
    )
    page_ref_passes = sum(item.get("page_reference_integrity") is True for item in processed)
    procedure_candidates = sum(item.get("procedure_candidate_count", 0) for item in processed)

    critical_checks = {
        "minimum_articles_processed": len(processed) >= MIN_SUCCESSFUL_ARTICLES,
        "native_extraction_repeatability": bool(processed) and repeatable_articles == len(processed),
        "page_reference_integrity": bool(processed) and page_ref_passes == len(processed),
        "report_export_smoke_test": report_smoke.get("status") == "passed",
        "empty_and_invalid_files_rejected": all(error_smoke.values()),
        "ocr_environment_available": bool(ocr_status.get("available")),
        "minimum_ocr_cases_passed": ocr_passes >= 2,
        "two_column_layout_fixture": structural_smoke.get("two_column", {}).get("status") == "passed",
        "table_and_figure_fixture": structural_smoke.get("table_figure", {}).get("status") == "passed",
    }
    return {
        "benchmark": "MoleculeTrace randomized document-layout and OCR stress benchmark",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": SEED,
        "sampling_design": "Stratified random sample without replacement by publisher",
        "candidate_frame_size": len(ARTICLES),
        "sample_size": len(selected),
        "stratum_allocation": STRATUM_ALLOCATION,
        "selected_articles": [
            {"article_id": article_id, **article}
            for article_id, article in selected
        ],
        "processed_articles": len(processed),
        "failed_articles": len(results) - len(processed),
        "total_pdf_pages": total_pages,
        "readable_pages_80_chars": readable_pages,
        "overall_page_text_coverage": round(readable_pages / total_pages, 4) if total_pages else None,
        "articles_repeatable": repeatable_articles,
        "articles_with_valid_page_references": page_ref_passes,
        "two_column_pages_reconstructed": total_two_column,
        "pages_with_table_labels": total_table_pages,
        "pages_with_figure_captions": total_figure_pages,
        "pages_with_embedded_images": total_image_pages,
        "procedure_candidates_in_nonchemistry_controls": procedure_candidates,
        "ocr_environment": ocr_status,
        "ocr_cases": ocr_cases,
        "ocr_cases_passed": ocr_passes,
        "structural_fixture_tests": structural_smoke,
        "report_export_smoke_test": report_smoke,
        "loader_error_smoke_tests": error_smoke,
        "critical_checks": critical_checks,
        "critical_checks_passed": sum(critical_checks.values()),
        "critical_checks_total": len(critical_checks),
        "procedure_extraction_engine_version": ENGINE_VERSION,
        "interpretation": (
            "This randomized environmental/remote-sensing corpus tests PDF ingestion, "
            "layout metadata, table/figure text presence, page-reference integrity, "
            "repeatability, OCR on image-only renderings of real article pages, and "
            "PDF/CSV report export using a harmless synthetic fixture. It is not a "
            "positive chemistry-procedure recall benchmark and does not validate "
            "chemical interpretation, toxicity predictions, or scientific conclusions."
        ),
        "results": results,
    }


def render_markdown(report):
    lines = [
        "# MoleculeTrace randomized document stress benchmark",
        "",
        f"- Random seed: {report['random_seed']}",
        f"- Sampling: {report['sampling_design']}",
        f"- Candidate frame: {report['candidate_frame_size']} open-access papers",
        f"- Random sample: {report['sample_size']} papers",
        f"- Successfully processed: {report['processed_articles']}",
        f"- Failed downloads/parses: {report['failed_articles']}",
        f"- PDF pages processed: {report['total_pdf_pages']}",
        f"- Readable pages (80+ characters): {report['readable_pages_80_chars']}",
        f"- Overall page text coverage: {report['overall_page_text_coverage']}",
        f"- Repeatable article extractions: {report['articles_repeatable']}/{report['processed_articles']}",
        f"- Articles with valid page references: {report['articles_with_valid_page_references']}/{report['processed_articles']}",
        f"- Reconstructed two-column pages: {report['two_column_pages_reconstructed']}",
        f"- Pages with table labels: {report['pages_with_table_labels']}",
        f"- Pages with figure captions: {report['pages_with_figure_captions']}",
        f"- Pages with embedded images: {report['pages_with_embedded_images']}",
        f"- OCR cases passed: {report['ocr_cases_passed']}/{len(report['ocr_cases'])}",
        f"- Non-chemistry procedure candidates (review if nonzero): {report['procedure_candidates_in_nonchemistry_controls']}",
        "",
        "## Critical checks",
        "",
        "| Check | Result |",
        "|---|---:|",
    ]
    for key, passed in report["critical_checks"].items():
        lines.append(f"| {key.replace('_', ' ')} | {'PASS' if passed else 'FAIL'} |")
    lines.extend([
        "",
        "## Per-article results",
        "",
        "| Article | Publisher | Status | Pages | Readable | 2-column | Tables | Figures | Images | Candidates | Repeatable |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for item in report["results"]:
        repeatable = (
            "yes" if item.get("repeatable_native_extraction") and item.get("repeatable_procedure_extraction")
            else "no" if item["status"] == "processed" else "—"
        )
        lines.append(
            "| {title} | {publisher} | {status} | {pages} | {readable} | {columns} | {tables} | {figures} | {images} | {candidates} | {repeatable} |".format(
                title=item["title"].replace("|", "/"),
                publisher=item["stratum"],
                status=item["status"],
                pages=item.get("pdf_pages", "—"),
                readable=item.get("readable_pages_80_chars", "—"),
                columns=item.get("two_column_pages", "—"),
                tables=item.get("pages_with_table_labels", "—"),
                figures=item.get("pages_with_figure_captions", "—"),
                images=item.get("pages_with_embedded_images", "—"),
                candidates=item.get("procedure_candidate_count", "—"),
                repeatable=repeatable,
            )
        )
    lines.extend(["", "## OCR page tests", ""])
    if report["ocr_cases"]:
        lines.extend([
            "| Status | Original page | OCR mode | Characters | Unique-word recall |",
            "|---|---:|---|---:|---:|",
        ])
        for item in report["ocr_cases"]:
            lines.append(
                f"| {item.get('status')} | {item.get('original_pdf_page')} | "
                f"{item.get('ocr_pdf_mode')} | {item.get('ocr_characters')} | "
                f"{item.get('unique_word_recall')} |"
            )
    else:
        lines.append("No OCR cases were completed.")
    lines.extend([
        "",
        "## Structural fixture tests",
        "",
        f"- Two-column layout: {report['structural_fixture_tests']['two_column'].get('status')} ({report['structural_fixture_tests']['two_column'].get('reading_order_method')})",
        f"- Table text, figure caption and embedded image: {report['structural_fixture_tests']['table_figure'].get('status')}",
        "",
        "## Report export smoke test",
        "",
        f"- Status: {report['report_export_smoke_test'].get('status')}",
        f"- PDF pages: {report['report_export_smoke_test'].get('pdf_pages')}",
        f"- PDF includes heading, source, review status and exact quote: {report['report_export_smoke_test'].get('pdf_contains_heading_source_review_and_quote')}",
        f"- CSV includes source page, location and exact quote: {report['report_export_smoke_test'].get('csv_contains_source_page_location_and_quote')}",
        f"- Repeated PDF text is stable: {report['report_export_smoke_test'].get('repeatable_report_text')}",
        "",
        "## Interpretation boundary",
        "",
        report["interpretation"],
        "",
        "Table and figure counts are caption/text-presence indicators, not proof that every cell or figure was semantically understood.",
        "OCR word recall compares recognized words against the native text layer of the same rendered page; it is a diagnostic proxy, not a gold-standard transcription score.",
        "No article full text or article PDF bytes are included in this report.",
    ])
    return "\n".join(lines) + "\n"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    selected = choose_sample()
    rng = random.Random(SEED + 701)
    ocr_selected = {
        article_id
        for article_id, _ in rng.sample(selected, min(OCR_ARTICLE_COUNT, len(selected)))
    }
    ocr_status = get_ocr_status("eng")

    print(f"Random seed: {SEED}")
    print(f"Candidate frame: {len(ARTICLES)} articles")
    print(f"Random sample: {len(selected)} articles")
    print(f"OCR status: {ocr_status.get('message')}")
    print("Selected sample:")
    for article_id, article in selected:
        print(f"  - {article_id} [{article['stratum']}] DOI {article['doi']}")

    results = []
    for index, (article_id, article) in enumerate(selected, start=1):
        print(f"\n[{index}/{len(selected)}] {article_id}: {article['title']}")
        result = process_article(article_id, article, do_ocr=article_id in ocr_selected)
        results.append(result)
        if result["status"] == "processed":
            print(
                f"  pages={result['pdf_pages']}, readable={result['readable_pages_80_chars']}, "
                f"two-column={result['two_column_pages']}, tables={result['pages_with_table_labels']}, "
                f"figures={result['pages_with_figure_captions']}, images={result['pages_with_embedded_images']}, "
                f"repeatable={result['repeatable_native_extraction'] and result['repeatable_procedure_extraction']}"
            )
            if result.get("ocr_stress"):
                print(f"  OCR stress: {result['ocr_stress']}")
        else:
            print(f"  FAILED: {result.get('error')}")
        time.sleep(0.3)

    structural_smoke = run_structural_fixture_tests()
    report_smoke = run_report_export_smoke_test()
    error_smoke = run_loader_error_smoke_tests()
    report = build_report(results, selected, ocr_status, structural_smoke, report_smoke, error_smoke)

    json_path = OUTPUT_DIR / "article_stress_benchmark_report.json"
    markdown_path = OUTPUT_DIR / "article_stress_benchmark_report.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")

    print("\n" + render_markdown(report))
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {markdown_path}")

    if not all(report["critical_checks"].values()):
        print("One or more critical benchmark checks failed; inspect the report.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
