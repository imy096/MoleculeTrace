"""Randomized, loader-only robustness benchmark over public non-chemistry PDFs.

This benchmark intentionally exercises document ingestion only. It does not
invoke chemistry, procedure, toxicity, or molecular-prediction modules.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from engine.extraction.document_loader import load_document


SEED = int(os.environ.get("MOLECULETRACE_BENCHMARK_SEED", "20261210"))
MAX_PDF_BYTES = 45 * 1024 * 1024
MIN_SUCCESSFUL_ARTICLES = 20
MIN_PAGE_TEXT_COVERAGE = 0.90
OUTPUT_DIR = Path("document_ingestion_benchmark_output")

# Open-access environmental / remote-sensing papers. This corpus is used only
# to test PDF parsing, page anchors, text availability, and repeatability.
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
    "plos_0316830": {
        "stratum": "PLOS",
        "title": "Land cover classification of high-resolution remote sensing images based on improved spectral clustering",
        "doi": "10.1371/journal.pone.0316830",
        "url": "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0316830&type=printable",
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
    "frontiers_1697897": {
        "stratum": "Frontiers",
        "title": "Enhancing land cover classification in the heterogeneous landscape by integrating auxiliary data with Sentinel-2 imagery using the random forest algorithm",
        "doi": "10.3389/frsen.2025.1697897",
        "url": "https://public-pages-files-2025.frontiersin.org/journals/remote-sensing/articles/10.3389/frsen.2025.1697897/pdf",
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
    "springer_01024_9": {
        "stratum": "Springer",
        "title": "Determination of land use and land cover change using multi-temporal PlanetScope images and deep learning CNN model",
        "doi": "10.1007/s10333-025-01024-9",
        "url": "https://link.springer.com/content/pdf/10.1007/s10333-025-01024-9.pdf",
    },
    "springer_00372_5": {
        "stratum": "Springer",
        "title": "Assessment of land cover degradation due to mining activities using remote sensing and digital photogrammetry",
        "doi": "10.1186/s40068-024-00372-5",
        "url": "https://link.springer.com/content/pdf/10.1186/s40068-024-00372-5.pdf",
    },
    "nature_55240_8": {
        "stratum": "Other",
        "title": "Challenges in data-driven geospatial modeling for environmental research and practice",
        "doi": "10.1038/s41467-024-55240-8",
        "url": "https://www.nature.com/articles/s41467-024-55240-8.pdf",
    },
    "nature_52241_5": {
        "stratum": "Other",
        "title": "Large disagreements in estimates of urban land across scales and their implications",
        "doi": "10.1038/s41467-024-52241-5",
        "url": "https://www.nature.com/articles/s41467-024-52241-5.pdf",
    },
    "nature_52468_2": {
        "stratum": "Other",
        "title": "Characterizing the structural complexity of the Earth’s forests with spaceborne lidar",
        "doi": "10.1038/s41467-024-52468-2",
        "url": "https://www.nature.com/articles/s41467-024-52468-2.pdf",
    },
    "nature_45606_3": {
        "stratum": "Other",
        "title": "Mapping the global distribution of C4 vegetation using observations and optimality theory",
        "doi": "10.1038/s41467-024-45606-3",
        "url": "https://www.nature.com/articles/s41467-024-45606-3.pdf",
    },
    "nature_srep_75329_w": {
        "stratum": "Other",
        "title": "A new strategy based on multi-source remote sensing data for improving the accuracy of land use/cover change classification",
        "doi": "10.1038/s41598-024-75329-w",
        "url": "https://www.nature.com/articles/s41598-024-75329-w.pdf",
    },
    "mdpi_1379": {
        "stratum": "Other",
        "title": "How Accurately and in What Detail Can Land Use and Land Cover Be Mapped Using Copernicus Sentinel and LUCAS 2022 Data?",
        "doi": "10.3390/rs17081379",
        "url": "https://www.mdpi.com/2072-4292/17/8/1379/pdf?version=1744449539",
    },
}

STRATUM_ALLOCATION = {"PLOS": 5, "Frontiers": 5, "Springer": 5, "Other": 5}


def choose_sample():
    rng = random.Random(SEED)
    selected = []
    for stratum, count in STRATUM_ALLOCATION.items():
        candidates = [
            (article_id, article)
            for article_id, article in sorted(ARTICLES.items())
            if article["stratum"] == stratum
        ]
        if len(candidates) < count:
            raise RuntimeError(f"Not enough candidates in stratum {stratum}")
        selected.extend(rng.sample(candidates, count))
    rng.shuffle(selected)
    return selected


TRUSTED_PDF_HOSTS = {
    "journals.plos.org",
    "public-pages-files-2025.frontiersin.org",
    "www.frontiersin.org",
    "link.springer.com",
    "www.nature.com",
    "www.mdpi.com",
    "idp.springer.com",
    "idp.nature.com",
    "mdpi-res.com",
}

TRUSTED_REFERERS = {
    "link.springer.com": "https://link.springer.com/",
    "www.mdpi.com": "https://www.mdpi.com/",
    "www.frontiersin.org": "https://www.frontiersin.org/",
    "public-pages-files-2025.frontiersin.org": "https://www.frontiersin.org/",
}


def _validate_pdf_url(url: str):
    """Accept only HTTPS URLs on the benchmark's exact publisher allowlist."""
    try:
        parsed = urlsplit(url)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except (TypeError, ValueError) as exc:
        raise ValueError("Benchmark URL is malformed.") from exc
    if (
        parsed.scheme.lower() != "https"
        or hostname not in TRUSTED_PDF_HOSTS
        or parsed.username
        or parsed.password
        or port not in (None, 443)
        or parsed.fragment
    ):
        raise ValueError(f"Benchmark URL is outside the trusted HTTPS publisher allowlist (scheme={parsed.scheme!r}, hostname={hostname!r}, port={port!r}).")
    return parsed, hostname


def _referer_for_url(url: str) -> str | None:
    """Return a publisher Referer only for a validated HTTPS hostname."""
    try:
        _parsed, hostname = _validate_pdf_url(url)
    except ValueError:
        return None
    return TRUSTED_REFERERS.get(hostname)


class _TrustedRedirectHandler(HTTPRedirectHandler):
    """Reject redirects that leave the fixed HTTPS publisher allowlist."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_pdf_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_pdf(url: str) -> bytes:
    _validate_pdf_url(url)
    headers = {
        "User-Agent": "MoleculeTrace document-ingestion benchmark/1.0 (public PDF parser quality check)",
        "Accept": "application/pdf,application/octet-stream;q=0.9",
        "Accept-Language": "en-US,en;q=0.9",
    }
    referer = _referer_for_url(url)
    if referer:
        headers["Referer"] = referer
    request = Request(url, headers=headers)
    opener = build_opener(_TrustedRedirectHandler())
    last_error = None
    for attempt in range(4):
        try:
            with opener.open(request, timeout=75) as response:
                _validate_pdf_url(response.geturl())
                data = response.read(MAX_PDF_BYTES + 1)
            if len(data) > MAX_PDF_BYTES:
                raise ValueError("PDF exceeds the 45 MB benchmark limit")
            if not data.startswith(b"%PDF-"):
                raise ValueError("Publisher endpoint did not return a PDF")
            return data
        except HTTPError as exc:
            last_error = exc
            if exc.code not in {408, 425, 429, 500, 502, 503, 504} or attempt == 3:
                raise
        except URLError as exc:
            last_error = exc
            if attempt == 3:
                raise
        time.sleep(min(2 ** attempt, 8))
    raise RuntimeError(f"PDF download failed after retries: {last_error}")


def _signature(segments):
    return [
        (
            segment.get("page"),
            segment.get("location"),
            segment.get("text"),
            segment.get("extraction_mode"),
        )
        for segment in segments
    ]


def process_article(article_id: str, article: dict):
    started = time.monotonic()
    result = {
        "article_id": article_id,
        "title": article["title"],
        "doi": article["doi"],
        "publisher_stratum": article["stratum"],
        "status": "failed",
        "page_count": 0,
        "readable_pages": 0,
        "page_text_coverage": None,
        "text_characters": 0,
        "source_locations_valid": False,
        "repeatable": False,
        "sha256": None,
        "elapsed_seconds": None,
        "error": None,
    }
    try:
        pdf_bytes = download_pdf(article["url"])
        result["sha256"] = hashlib.sha256(pdf_bytes).hexdigest()
        first = load_document(pdf_bytes, f"{article_id}.pdf", ocr_fallback=False)
        second = load_document(pdf_bytes, f"{article_id}.pdf", ocr_fallback=False)
        if not first:
            raise ValueError("PDF parser returned no page records")
        page_numbers = [segment.get("page") for segment in first]
        expected = list(range(1, len(first) + 1))
        source_locations_valid = all(
            segment.get("page") == page
            and segment.get("location") == f"PDF page {page}"
            for page, segment in zip(expected, first)
        ) and page_numbers == expected
        readable = [segment for segment in first if str(segment.get("text") or "").strip()]
        coverage = len(readable) / len(first)
        repeatable = _signature(first) == _signature(second)
        result.update({
            "page_count": len(first),
            "readable_pages": len(readable),
            "page_text_coverage": round(coverage, 4),
            "text_characters": sum(len(str(segment.get("text") or "")) for segment in readable),
            "source_locations_valid": source_locations_valid,
            "repeatable": repeatable,
        })
        if not source_locations_valid:
            raise ValueError("Page sequence or PDF source-location anchors are invalid")
        if not repeatable:
            raise ValueError("Repeated PDF ingestion produced different page records")
        if coverage < MIN_PAGE_TEXT_COVERAGE:
            raise ValueError(
                f"Readable page coverage {coverage:.1%} is below {MIN_PAGE_TEXT_COVERAGE:.0%}"
            )
        result["status"] = "passed"
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {str(exc)[:500]}"
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return result


def build_report(results, sample):
    processed = [item for item in results if item["status"] == "passed"]
    failures = [item for item in results if item["status"] != "passed"]
    return {
        "benchmark": "MoleculeTrace loader-only random open-access article benchmark",
        "scope": (
            "PDF download, PDF parsing, page count, readable-page coverage, source-page "
            "anchors, and repeatability only. No chemistry, procedure, toxicity, or "
            "molecular-prediction extraction is invoked."
        ),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "candidate_frame_size": len(ARTICLES),
        "sample_size": len(results),
        "stratum_allocation": STRATUM_ALLOCATION,
        "selected_articles": [
            {"article_id": article_id, **article}
            for article_id, article in sample
        ],
        "processed_articles": len(processed),
        "failed_articles": len(failures),
        "repeatable_articles": sum(1 for item in processed if item["repeatable"]),
        "valid_source_location_articles": sum(1 for item in processed if item["source_locations_valid"]),
        "total_pages": sum(item["page_count"] for item in processed),
        "total_readable_pages": sum(item["readable_pages"] for item in processed),
        "overall_page_text_coverage": round(
            sum(item["readable_pages"] for item in processed)
            / max(1, sum(item["page_count"] for item in processed)),
            4,
        ),
        "articles": results,
        "release_gate": {
            "minimum_articles_processed": len(processed) >= MIN_SUCCESSFUL_ARTICLES,
            "all_sampled_articles_passed": len(processed) == len(results),
            "all_processed_articles_repeatable": all(item["repeatable"] for item in processed),
            "all_processed_source_locations_valid": all(
                item["source_locations_valid"] for item in processed
            ),
        },
    }


def write_report(report):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / "report.json"
    markdown_path = OUTPUT_DIR / "report.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        "# MoleculeTrace loader-only article benchmark",
        "",
        f"- Created (UTC): {report['created_utc']}",
        f"- Random seed: {report['seed']}",
        f"- Candidate frame: {report['candidate_frame_size']} public open-access papers",
        f"- Random stratified sample: {report['sample_size']} papers",
        f"- Successfully processed: {report['processed_articles']}",
        f"- Failed downloads/parses/quality checks: {report['failed_articles']}",
        f"- Total PDF pages: {report['total_pages']}",
        f"- Readable pages: {report['total_readable_pages']}",
        f"- Overall readable-page coverage: {report['overall_page_text_coverage']}",
        f"- Repeatable documents: {report['repeatable_articles']}/{report['processed_articles']}",
        f"- Valid source-page anchors: {report['valid_source_location_articles']}/{report['processed_articles']}",
        "",
        "**Scope:** " + report["scope"],
        "",
        "| Article | Publisher stratum | Status | Pages | Readable | Coverage | Repeatable |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in report["articles"]:
        coverage = item["page_text_coverage"]
        lines.append(
            f"| {item['title']} | {item['publisher_stratum']} | {item['status']} | "
            f"{item['page_count']} | {item['readable_pages']} | "
            f"{coverage if coverage is not None else '—'} | {item['repeatable']} |"
        )
    if any(item["error"] for item in report["articles"]):
        lines.extend(["", "## Errors", ""])
        for item in report["articles"]:
            if item["error"]:
                lines.append(f"- {item['article_id']}: {item['error']}")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, markdown_path


def main():
    selected_sample = choose_sample()
    print(f"Candidate frame: {len(ARTICLES)} open-access non-chemistry papers")
    print(f"Random sample: {len(selected_sample)} articles")
    print(f"Sampling seed: {SEED}")
    for article_id, article in selected_sample:
        print(f"  - {article_id} [{article['stratum']}] DOI {article['doi']}")

    results = []
    for index, (article_id, article) in enumerate(selected_sample, start=1):
        print(f"\n[{index}/{len(selected_sample)}] {article_id}: {article['title']}")
        result = process_article(article_id, article)
        results.append(result)
        print(
            f"  {result['status']} | pages={result['page_count']} "
            f"| readable={result['readable_pages']} "
            f"| coverage={result['page_text_coverage']} "
            f"| repeatable={result['repeatable']} "
            f"| seconds={result['elapsed_seconds']}"
        )
        if result["error"]:
            print(f"  ERROR: {result['error']}")

    report = build_report(results, selected_sample)
    json_path, markdown_path = write_report(report)
    print(f"\nJSON report: {json_path}")
    print(f"Markdown report: {markdown_path}")
    print(f"Processed: {report['processed_articles']}/{report['sample_size']}")
    print(f"Readable-page coverage: {report['overall_page_text_coverage']}")
    if not all(report["release_gate"].values()):
        print("Loader-only benchmark did not meet every release gate.", file=sys.stderr)
        raise SystemExit(1)
    print("All loader-only benchmark release gates passed.")


if __name__ == "__main__":
    main()
