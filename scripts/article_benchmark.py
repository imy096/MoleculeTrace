#!/usr/bin/env python3
"""Reproducible, stratified negative-control benchmark for MoleculeTrace PDFs.

The article frame is limited to open-access environmental, ecology, and
remote-sensing research. It is not a positive chemistry-procedure corpus and
must not be used to claim chemistry-extraction recall.

Only article metadata and aggregate diagnostics are written to disk.
Downloaded PDFs and extracted full text remain in memory.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

# Running a script from scripts/ puts that folder, not the repository root,
# at sys.path[0]. Add the root so the same engine imports used by app.py resolve.
ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from engine.chemistry.toxicity import toxicity_evidence_from_segments
from engine.extraction.document_loader import load_document
from engine.extraction.procedure_extractor import ENGINE_VERSION, extract_procedures

SEED = int(os.environ.get("MOLECULETRACE_BENCHMARK_SEED", "20261208"))
MAX_PDF_BYTES = 45 * 1024 * 1024
MIN_SUCCESSFUL_ARTICLES = 10
OUTPUT_DIR = Path("article_benchmark_output")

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
    "frontiers_fr_sen_1188635": {
        "stratum": "Frontiers",
        "title": "An integrated hierarchical classification and machine learning approach for mapping land use and land cover in complex social-ecological systems",
        "doi": "10.3389/frsen.2023.1188635",
        "url": "https://www.frontiersin.org/journals/remote-sensing/articles/10.3389/frsen.2023.1188635/pdf",
    },
    "frontiers_fenvs_1378443": {
        "stratum": "Frontiers",
        "title": "Comparison of machine and deep learning algorithms using Google Earth Engine and Python for land classifications",
        "doi": "10.3389/fenvs.2024.1378443",
        "url": "https://www.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2024.1378443/pdf",
    },
    "frontiers_fenvs_1329517": {
        "stratum": "Frontiers",
        "title": "Lightweight land cover classification via semantic segmentation of remote sensing imagery and analysis of influencing factors",
        "doi": "10.3389/fenvs.2024.1329517",
        "url": "https://www.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2024.1329517/pdf",
    },
    "plos_0316830": {
        "stratum": "PLOS",
        "title": "Land cover classification of high-resolution remote sensing images based on improved spectral clustering",
        "doi": "10.1371/journal.pone.0316830",
        "url": "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0316830&type=printable",
    },
    "mdpi_s24051587": {
        "stratum": "MDPI",
        "title": "Automated Mapping of Land Cover Type within International Heterogeneous Landscapes Using Sentinel-2 Imagery with Ancillary Geospatial Data",
        "doi": "10.3390/s24051587",
        "url": "https://www.mdpi.com/1424-8220/24/5/1587/pdf",
    },
    "springer_pfg_00299_7": {
        "stratum": "Springer",
        "title": "Transformer models for Land Cover Classification with Satellite Image Time Series",
        "doi": "10.1007/s41064-024-00299-7",
        "url": "https://link.springer.com/content/pdf/10.1007/s41064-024-00299-7.pdf",
    },
    "springer_env_ai_00198_1": {
        "stratum": "Springer",
        "title": "Artificial intelligence in environmental monitoring: in-depth analysis",
        "doi": "10.1007/s44163-024-00198-1",
        "url": "https://link.springer.com/content/pdf/10.1007/s44163-024-00198-1.pdf",
    },
    "springer_landscape_ai_00103_7": {
        "stratum": "Springer",
        "title": "Artificial Intelligence in Landscape Ecology: Recent Advances, Perspectives, and Opportunities",
        "doi": "10.1007/s40823-024-00103-7",
        "url": "https://link.springer.com/content/pdf/10.1007/s40823-024-00103-7.pdf",
    },
    "nature_comm_55240_8": {
        "stratum": "Nature",
        "title": "Challenges in data-driven geospatial modeling for environmental research and practice",
        "doi": "10.1038/s41467-024-55240-8",
        "url": "https://www.nature.com/articles/s41467-024-55240-8.pdf",
    },
}

STRATUM_ALLOCATION = {
    "PLOS": 4,
    "Frontiers": 2,
    "MDPI": 1,
    "Springer": 2,
    "Nature": 1,
}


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
            raise RuntimeError(f"Not enough candidates in stratum {stratum}")
        selected.extend(rng.sample(candidates, count))
    return selected


def _referer_for_url(url: str) -> str | None:
    """Return a publisher Referer only for an exact, trusted HTTPS hostname."""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None

    if parsed.scheme.lower() != "https" or parsed.username or parsed.password:
        return None

    hostname = (parsed.hostname or "").lower().rstrip(".")
    trusted_referers = {
        "pmc.ncbi.nlm.nih.gov": "https://pmc.ncbi.nlm.nih.gov/",
        "link.springer.com": "https://link.springer.com/",
        "www.mdpi.com": "https://www.mdpi.com/",
    }
    return trusted_referers.get(hostname)


def download_pdf(url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    referer = _referer_for_url(url)
    if referer:
        headers["Referer"] = referer

    request = Request(url, headers=headers)
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=90) as response:
                data = response.read(MAX_PDF_BYTES + 1)
            if len(data) > MAX_PDF_BYTES:
                raise ValueError("PDF exceeds the 45 MB benchmark limit")
            if not data.startswith(b"%PDF-"):
                raise ValueError("Publisher endpoint did not return a PDF")
            return data
        except HTTPError as exc:
            last_error = exc
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
        except URLError as exc:
            last_error = exc
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)
    raise RuntimeError(f"PDF download failed after retries: {last_error}")


def normalize_space(value):
    return re.sub(r"\s+", " ", value or "").strip()


def validate_procedure_sources(procedures, segments):
    page_text = {
        int(segment["page"]): segment.get("text", "")
        for segment in segments
        if segment.get("page") is not None
    }
    valid_locations = {
        str(segment.get("location"))
        for segment in segments
        if segment.get("location")
    }
    pages_valid = 0
    locations_valid = 0
    quote_total = 0
    quote_valid = 0

    for procedure in procedures:
        source_pages = procedure.get("source_pages") or []
        if source_pages and all(
            str(page).isdigit() and int(page) in page_text for page in source_pages
        ):
            pages_valid += 1

        source_locations = procedure.get("source_locations") or []
        if source_locations and all(str(location) in valid_locations for location in source_locations):
            locations_valid += 1

        for evidence in procedure.get("evidence") or []:
            quote = normalize_space(str(evidence.get("quote") or ""))
            source_page = evidence.get("source_page")
            if not quote or source_page is None:
                continue
            quote_total += 1
            try:
                source_page = int(source_page)
            except (TypeError, ValueError):
                continue
            if source_page in page_text and quote in normalize_space(page_text[source_page]):
                quote_valid += 1

    count = len(procedures)
    return {
        "candidate_count": count,
        "candidates_with_valid_page_references": pages_valid,
        "candidates_with_valid_location_references": locations_valid,
        "candidate_page_reference_rate": round(pages_valid / count, 4) if count else None,
        "candidate_location_reference_rate": round(locations_valid / count, 4) if count else None,
        "evidence_quote_count": quote_total,
        "evidence_quotes_matching_source_page": quote_valid,
        "evidence_quote_match_rate": round(quote_valid / quote_total, 4) if quote_total else None,
    }


def process_article(article_id, article):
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

        # OCR is disabled to isolate native PDF text extraction.
        segments = load_document(pdf_bytes, f"{article_id}.pdf", ocr_fallback=False)
        if not segments:
            raise ValueError("PDF loader returned no page segments")

        page_count = len(segments)
        page_texts = [str(segment.get("text") or "") for segment in segments]
        nonempty_pages = sum(bool(text.strip()) for text in page_texts)
        readable_pages = sum(len(normalize_space(text)) >= 80 for text in page_texts)
        warning_count = sum(len(segment.get("warnings") or []) for segment in segments)
        extraction_modes = Counter(
            str(segment.get("extraction_mode") or "unknown") for segment in segments
        )

        procedures = extract_procedures(segments)
        source_checks = validate_procedure_sources(procedures, segments)
        toxicity_candidates = toxicity_evidence_from_segments(segments)
        valid_locations = {
            str(segment.get("location")) for segment in segments if segment.get("location")
        }

        record.update({
            "status": "processed",
            "pdf_pages": page_count,
            "nonempty_text_pages": nonempty_pages,
            "readable_text_pages_80_chars": readable_pages,
            "page_text_coverage": round(readable_pages / page_count, 4) if page_count else 0.0,
            "total_extracted_characters": sum(len(text) for text in page_texts),
            "ingestion_warning_count": warning_count,
            "extraction_modes": dict(extraction_modes),
            "procedure_source_checks": source_checks,
            "toxicity_evidence_candidate_count": len(toxicity_candidates),
            "toxicity_evidence_locations_valid": sum(
                1 for item in toxicity_candidates
                if item.get("source_location") in valid_locations
            ),
            "procedure_headings_for_review": [
                {
                    "heading": str(item.get("heading") or "")[:160],
                    "source_pages": item.get("source_pages") or [],
                    "candidate_signal_score": item.get("candidate_signal_score"),
                    "detection_method": item.get("detection_method"),
                    "evidence_count": len(item.get("evidence") or []),
                    "review_status": item.get("review_status", "not supplied"),
                }
                for item in procedures
            ],
        })
    except Exception as exc:
        record["error"] = f"{type(exc).__name__}: {exc}"[:500]
    finally:
        record["elapsed_seconds"] = round(time.monotonic() - started, 2)
    return record


def build_report(results):
    processed = [item for item in results if item["status"] == "processed"]
    total_pages = sum(item.get("pdf_pages", 0) for item in processed)
    readable_pages = sum(item.get("readable_text_pages_80_chars", 0) for item in processed)
    total_procedures = sum(
        item.get("procedure_source_checks", {}).get("candidate_count", 0)
        for item in processed
    )
    total_toxicity_candidates = sum(
        item.get("toxicity_evidence_candidate_count", 0) for item in processed
    )
    return {
        "benchmark": "MoleculeTrace open-access non-chemistry negative-control article benchmark",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": SEED,
        "sampling_design": "Stratified random sample without replacement by publisher",
        "stratum_allocation": STRATUM_ALLOCATION,
        "candidate_frame_size": len(ARTICLES),
        "sample_size": len(results),
        "processed_articles": len(processed),
        "failed_articles": len(results) - len(processed),
        "total_pdf_pages": total_pages,
        "readable_pages_80_chars": readable_pages,
        "overall_page_text_coverage": round(readable_pages / total_pages, 4) if total_pages else None,
        "procedure_candidates": total_procedures,
        "toxicity_evidence_candidates": total_toxicity_candidates,
        "procedure_extraction_engine_version": ENGINE_VERSION,
        "interpretation": (
            "This is a non-chemistry negative-control sample. It tests PDF ingestion, "
            "native text coverage, source-location integrity, and possible off-domain "
            "candidate generation. It does not measure recall on true chemical procedures, "
            "toxicity-model validity, or scientific accuracy without human adjudication."
        ),
        "results": results,
    }


def render_markdown(report):
    lines = [
        "# MoleculeTrace article benchmark",
        "",
        f"- Random seed: {report['random_seed']}",
        f"- Sampling: {report['sampling_design']}",
        f"- Candidate frame: {report['candidate_frame_size']} open-access articles",
        f"- Random sample: {report['sample_size']} articles",
        f"- Successfully processed: {report['processed_articles']}",
        f"- Failed downloads/parses: {report['failed_articles']}",
        f"- PDF pages processed: {report['total_pdf_pages']}",
        f"- Readable pages (80+ characters): {report['readable_pages_80_chars']}",
        f"- Page text coverage: {report['overall_page_text_coverage']}",
        f"- Procedure candidates: {report['procedure_candidates']}",
        f"- Toxicity-evidence candidates: {report['toxicity_evidence_candidates']}",
        f"- Procedure extractor version: {report['procedure_extraction_engine_version']}",
        "",
        "## Per-article results",
        "",
        "| Article | Publisher | Status | Pages | Readable pages | Procedure candidates | Toxicity candidates |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in report["results"]:
        lines.append(
            "| {title} | {publisher} | {status} | {pages} | {readable} | {procedures} | {toxicity} |".format(
                title=item["title"].replace("|", "/"),
                publisher=item["stratum"],
                status=item["status"],
                pages=item.get("pdf_pages", "—"),
                readable=item.get("readable_text_pages_80_chars", "—"),
                procedures=item.get("procedure_source_checks", {}).get("candidate_count", "—"),
                toxicity=item.get("toxicity_evidence_candidate_count", "—"),
            )
        )
    lines.extend([
        "",
        "## Interpretation boundary",
        "",
        report["interpretation"],
        "",
        "Candidate headings and source references require manual review. Candidate scores are heuristics, not accuracy probabilities.",
        "OCR was disabled; this benchmark measures native selectable-text PDFs only.",
        "Full article PDFs and extracted article text were not saved in the report.",
    ])
    return "\n".join(lines) + "\n"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sample = choose_sample()
    print(f"Sampling seed: {SEED}")
    print(f"Predefined candidate frame: {len(ARTICLES)} articles")
    print("Selected sample:")
    for article_id, article in sample:
        print(f"  - {article_id} [{article['stratum']}] DOI {article['doi']}")

    results = []
    for index, (article_id, article) in enumerate(sample, start=1):
        print(f"\n[{index}/{len(sample)}] {article_id}: {article['title']}")
        result = process_article(article_id, article)
        results.append(result)
        if result["status"] == "processed":
            checks = result["procedure_source_checks"]
            print(
                f"  processed: pages={result['pdf_pages']}, "
                f"readable={result['readable_text_pages_80_chars']}, "
                f"procedures={checks['candidate_count']}, "
                f"toxicity_hits={result['toxicity_evidence_candidate_count']}"
            )
        else:
            print(f"  FAILED: {result.get('error')}")
        time.sleep(0.4)

    report = build_report(results)
    json_path = OUTPUT_DIR / "article_benchmark_report.json"
    markdown_path = OUTPUT_DIR / "article_benchmark_report.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")

    print("\n" + render_markdown(report))
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {markdown_path}")

    if report["processed_articles"] < MIN_SUCCESSFUL_ARTICLES:
        print(
            f"Benchmark incomplete: fewer than {MIN_SUCCESSFUL_ARTICLES} articles processed.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
