from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import streamlit as st

from engine.extraction.document_loader import SUPPORTED_EXTENSIONS, get_ocr_status, load_document
from engine.reports.document_report import build_document_csv, build_document_json, build_document_pdf
from engine.ui_errors import log_operation_exception

APP_VERSION = "1.0.0"
NAVIGATION = ("Workspace", "Document Intelligence", "Reports & Export", "About & Methods")

st.set_page_config(page_title="MoleculeTrace | Document Workbench", page_icon="📄", layout="wide")

st.markdown(
    """
    <style>
    :root { --paper:#fbf7ef; --ink:#142f4d; --navy:#173b5d; --line:#e3d5c4; --teal:#4d9e98; }
    .stApp,[data-testid="stAppViewContainer"] { background:radial-gradient(ellipse at 4% 8%,rgba(207,228,239,.3),transparent 27%),#fbf7ef; color:var(--ink); }
    [data-testid="stMainBlockContainer"] { max-width:1450px; padding-top:1.1rem; padding-bottom:3rem; }
    [data-testid="stSidebar"] { background:linear-gradient(180deg,#fffaf1 0%,#f8f1e5 100%); border-right:1px solid var(--line); }
    .mt-header { display:flex; align-items:center; gap:13px; border-bottom:1px solid var(--line); padding:3px 0 14px; margin-bottom:20px; }
    .mt-mark { width:48px;height:48px;border-radius:15px;display:grid;place-items:center;background:#173b5d;color:#fffaf1;font-weight:800; }
    .mt-brand { color:var(--navy);font-size:1.6rem;line-height:1.05;font-weight:800;letter-spacing:-.04em; }
    .mt-subbrand { color:#687b87;font-size:.72rem;letter-spacing:.14em;margin-top:4px;text-transform:uppercase; }
    .mt-kicker { color:#6f8794;font-size:.72rem;font-weight:750;letter-spacing:.16em;text-transform:uppercase;margin-bottom:8px; }
    .mt-note { border:1px solid var(--line);border-left:4px solid var(--teal);background:rgba(255,253,248,.85);padding:12px 15px;border-radius:10px;color:#40586a;font-size:.9rem;line-height:1.55; }
    .stButton>button,.stDownloadButton>button { border-radius:9px;border:1px solid #d9c9b6;font-weight:650; }
    [data-testid="stDeployButton"] { display:none; }
    </style>
    """,
    unsafe_allow_html=True,
)

def _open_documents() -> None:
    st.session_state["mt_navigation_v100"] = "Document Intelligence"

def _clear_document() -> None:
    st.session_state.pop("mt_document_record_v100", None)
    st.session_state.pop("mt_document_reviews_v100", None)
    st.session_state["mt_upload_version_v100"] = int(st.session_state.get("mt_upload_version_v100", 0)) + 1

@st.cache_data(show_spinner=False, max_entries=4, ttl=1800, scope="session")
def _load_document_cached(data: bytes, filename: str, languages: str, dpi: int) -> list[dict]:
    return load_document(data, filename, ocr_fallback=True, ocr_languages=languages, ocr_dpi=dpi)

def _normalize_segments(items: list[dict]) -> list[dict]:
    result = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        result.append({
            "page": item.get("page"),
            "location": str(item.get("location") or f"Segment {index}"),
            "text": str(item.get("text") or ""),
            "extraction_mode": str(item.get("extraction_mode") or "unknown"),
            "reading_order_method": str(item.get("reading_order_method") or ""),
            "warnings": [str(x) for x in (item.get("warnings") or [])],
        })
    return result

def _summary(segments: list[dict]) -> dict:
    modes = Counter(s["extraction_mode"] for s in segments)
    pages = {s["page"] for s in segments if s["page"] is not None}
    warnings = [
        {"location": s["location"], "warning": warning}
        for s in segments for warning in s["warnings"]
    ]
    return {
        "segments": len(segments),
        "characters_extracted": sum(len(s["text"]) for s in segments),
        "pages_with_anchors": len(pages),
        "ocr_segments": sum("ocr" in s["extraction_mode"].lower() for s in segments),
        "extraction_modes": dict(modes),
        "ingestion_warnings": warnings,
    }

def _record() -> dict | None:
    value = st.session_state.get("mt_document_record_v100")
    return value if isinstance(value, dict) else None

def _render_review(record: dict) -> None:
    segments = record["segments"]
    summary = record["summary"]
    reviews = st.session_state.get("mt_document_reviews_v100", {})
    st.markdown('<div class="mt-kicker">DOCUMENT OVERVIEW</div>', unsafe_allow_html=True)
    cols = st.columns(4)
    cols[0].metric("Text segments", summary["segments"])
    cols[1].metric("Characters extracted", f'{summary["characters_extracted"]:,}')
    cols[2].metric("Page anchors", summary["pages_with_anchors"])
    cols[3].metric("OCR segments", summary["ocr_segments"])
    st.caption(f'{record["file_name"]} · SHA-256 {record["source_sha256"][:20]}…')
    if summary["ingestion_warnings"]:
        with st.expander(f'Ingestion warnings ({len(summary["ingestion_warnings"])})'):
            for warning in summary["ingestion_warnings"]:
                st.warning(f'{warning["location"]}: {warning["warning"]}')
    st.divider()
    st.markdown('<div class="mt-kicker">SOURCE REVIEW</div>', unsafe_allow_html=True)
    st.caption("Search extracted text, inspect source locations, and optionally record a correction or reviewer note. Original text is retained.")
    query = st.text_input("Find text in this document", key="mt_document_search_v100")
    visible = [i for i, s in enumerate(segments) if not query.strip() or query.casefold() in s["text"].casefold()]
    if not visible:
        st.info("No segments match that search.")
        return
    index = st.selectbox(
        "Source segment", visible,
        format_func=lambda i: f'{i + 1:04d} · {segments[i]["location"][:90]}',
        key="mt_selected_segment_v100",
    )
    segment = segments[index]
    existing = reviews.get(str(index), {})
    original = segment["text"]
    st.text_area("Original extracted text", value=original[:20000], height=220, disabled=True,
                 key=f'mt_original_{record["source_sha256"][:10]}_{index}')
    if len(original) > 20000:
        st.caption("Display shortened to 20,000 characters; exports retain the full extracted text.")
    with st.form(f'mt_review_form_{record["source_sha256"][:10]}_{index}'):
        correction = st.text_area("Reviewer correction (optional)", value=str(existing.get("reviewed_text") or ""), height=130)
        notes = st.text_area("Reviewer notes", value=str(existing.get("review_notes") or ""), height=80)
        statuses = ["Not reviewed", "Reviewed", "Needs follow-up"]
        status = st.selectbox("Review status", statuses, index=statuses.index(existing.get("review_status")) if existing.get("review_status") in statuses else 0)
        save = st.form_submit_button("Save segment review", use_container_width=True)
    if save:
        updated = dict(reviews)
        updated[str(index)] = {"reviewed_text": correction.strip(), "review_notes": notes.strip(), "review_status": status}
        st.session_state["mt_document_reviews_v100"] = updated
        st.success("Review saved in this browser session.")
    count = sum(v.get("review_status") == "Reviewed" for v in reviews.values())
    st.caption(f"Reviewed segments: {count} / {len(segments)}")

with st.sidebar:
    st.markdown("### MoleculeTrace")
    st.caption("Scientific document workbench")
    page = st.radio("Navigation", NAVIGATION, key="mt_navigation_v100", label_visibility="collapsed")
    st.divider()
    st.caption(f"Version {APP_VERSION}")
    st.caption("Export your work before leaving.")

st.markdown(
    '<div class="mt-header"><div class="mt-mark">MT</div><div><div class="mt-brand">MoleculeTrace</div><div class="mt-subbrand">Scientific document workbench</div></div></div>',
    unsafe_allow_html=True,
)

if page == "Workspace":
    st.markdown('<div class="mt-kicker">WELCOME</div>', unsafe_allow_html=True)
    st.title("A careful workspace for scientific documents")
    st.write("Import research papers and supporting files, inspect extracted text with source locations, record human review, and export a traceable document record.")
    st.markdown('<div class="mt-note">This release focuses on document ingestion, OCR, source locations, manual review, and export. It does not generate scientific conclusions or provide experimental instructions.</div>', unsafe_allow_html=True)
    left, right = st.columns([1.2, 0.8], gap="large")
    with left:
        st.subheader("Start with a document")
        st.write("Upload a PDF, office document, spreadsheet, presentation, text file, image, or supported archive.")
        st.button("Open Document Intelligence →", on_click=_open_documents, type="primary", use_container_width=True)
    with right:
        st.subheader("Included workflows")
        st.markdown("- Multi-format document ingestion\n- PDF page anchors and OCR fallback\n- Searchable text segments\n- Human corrections and review notes\n- PDF, CSV, and JSON exports")
    current = _record()
    if current:
        st.divider()
        st.subheader("Current session document")
        st.write(current["file_name"])
        st.caption(f'{current["summary"]["segments"]} text segments · SHA-256 {current["source_sha256"][:20]}…')

elif page == "Document Intelligence":
    st.markdown('<div class="mt-kicker">01 / DOCUMENT INGESTION</div>', unsafe_allow_html=True)
    st.title("Document Intelligence")
    st.write("Extract readable text and source locations from supported files. Review the extraction manually before relying on quotations or sharing an export.")
    ocr = get_ocr_status("eng")
    languages = ocr.get("languages") or []
    defaults = ["eng"] if "eng" in languages else []
    selected = st.multiselect("OCR languages", languages, default=defaults,
                              help="Select installed Tesseract language data.")
    language_value = "+".join(selected) if selected else "eng"
    dpi = st.slider("OCR resolution (DPI)", 100, 400, 250, 50)
    if not ocr.get("installed"):
        st.info("Tesseract OCR is not installed. Selectable text can still be extracted; scanned pages may remain unreadable.")
    elif not languages:
        st.warning("Tesseract was found, but no language data was detected.")
    upload_key = f'mt_document_upload_v100_{int(st.session_state.get("mt_upload_version_v100", 0))}'
    uploaded = st.file_uploader("Choose a document", type=SUPPORTED_EXTENSIONS, key=upload_key,
                                help="Maximum upload size: 50 MB.")
    st.caption("Supported formats: " + ", ".join(f".{ext}" for ext in SUPPORTED_EXTENSIONS))
    if uploaded is not None:
        data = uploaded.getvalue()
        filename = Path(uploaded.name).name
        digest = hashlib.sha256(data).hexdigest()
        try:
            with st.spinner("Reading document and preparing source segments…"):
                loaded = _load_document_cached(data, filename, language_value, dpi)
            segments = _normalize_segments(loaded)
            if not segments:
                st.warning("No readable text segments were found in this file.")
            else:
                signature = hashlib.sha256(json.dumps(segments, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
                previous = _record()
                if previous is None or previous.get("source_sha256") != digest or previous.get("content_signature") != signature:
                    st.session_state["mt_document_record_v100"] = {
                        "file_name": filename, "source_sha256": digest, "content_signature": signature,
                        "segments": segments, "summary": _summary(segments),
                    }
                    st.session_state["mt_document_reviews_v100"] = {}
        except Exception as exc:
            log_operation_exception("document ingestion", exc)
            st.error("The document could not be processed. Check that the file is supported and try again.")
    current = _record()
    if current:
        _render_review(current)
    else:
        st.info("Upload a supported file to begin. Your work remains in this browser session until it is cleared or the session ends.")

elif page == "Reports & Export":
    st.markdown('<div class="mt-kicker">02 / REPORTS & EXPORT</div>', unsafe_allow_html=True)
    st.title("Reports & Export")
    current = _record()
    if not current:
        st.info("No document is available in this session yet. Upload a file in Document Intelligence first.")
    else:
        reviews = st.session_state.get("mt_document_reviews_v100", {})
        st.write(f'Prepared source: **{current["file_name"]}**')
        st.caption(f'SHA-256: {current["source_sha256"]}')
        st.write("Exports preserve extracted text, source locations, ingestion metadata, and reviewer notes. They do not assert that the source content is correct.")
        try:
            pdf_data = build_document_pdf(file_name=current["file_name"], source_sha256=current["source_sha256"],
                summary=current["summary"], segments=current["segments"], reviews=reviews, application_version=APP_VERSION)
            csv_data = build_document_csv(file_name=current["file_name"], source_sha256=current["source_sha256"],
                segments=current["segments"], reviews=reviews)
            json_data = build_document_json(file_name=current["file_name"], source_sha256=current["source_sha256"],
                summary=current["summary"], segments=current["segments"], reviews=reviews, application_version=APP_VERSION)
            c1, c2, c3 = st.columns(3)
            c1.download_button("Download PDF report", pdf_data, "MoleculeTrace_document_report.pdf", "application/pdf", use_container_width=True)
            c2.download_button("Download CSV register", csv_data, "MoleculeTrace_document_register.csv", "text/csv", use_container_width=True)
            c3.download_button("Download JSON session", json_data, "MoleculeTrace_document_session.json", "application/json", use_container_width=True)
            st.success("PDF, CSV, and JSON exports were generated.")
        except Exception as exc:
            log_operation_exception("document export", exc)
            st.error("The reports could not be generated. Try again or contact the application maintainer.")
        st.divider()
        st.button("Clear current document from this session", on_click=_clear_document)

else:
    st.markdown('<div class="mt-kicker">03 / ABOUT & METHODS</div>', unsafe_allow_html=True)
    st.title("About MoleculeTrace")
    st.subheader("What the application does")
    st.write("MoleculeTrace reads supported file formats, extracts text segments and available source locations, and lets a reviewer add corrections and notes.")
    st.subheader("Processing method")
    st.markdown("1. The file is checked against upload and archive-safety limits.\n2. A format-specific reader extracts text and source anchors.\n3. OCR can be attempted on scanned or image-heavy pages when Tesseract is installed.\n4. The reviewer searches, checks, and optionally corrects individual segments.\n5. PDF, CSV, and JSON exports preserve original text and review metadata.")
    st.subheader("Known limitations")
    st.markdown("- Complex layouts, figures, handwriting, and tables may not be fully represented.\n- OCR can misread characters, numbers, symbols, and formatting.\n- A source location helps a reviewer find text; it does not prove correctness.\n- The application does not summarize, validate, or draw scientific conclusions.\n- Session data is temporary. Download exports before closing the browser.")
    st.warning("In a hosted deployment, uploaded files are processed on the hosting server. Do not upload confidential, unpublished, personal, regulated, or access-restricted material to a public anonymous instance.")
    st.caption(f"MoleculeTrace {APP_VERSION}")
