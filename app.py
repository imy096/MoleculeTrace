from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

import streamlit as st

from engine.chemistry.molecular_tools import analyze_smiles, draw_molecule
from engine.extraction.document_loader import (
    SUPPORTED_EXTENSIONS,
    get_ocr_status,
    load_document,
)
from engine.session import (
    SESSION_SCHEMA_VERSION,
    backfill_missing_structured_experiments,
    refresh_structured_experiments_if_older,
    restore_session_export,
)
from engine.extraction.procedure_extractor import (
    ENGINE_VERSION,
    extract_procedures,
)
from engine.chemistry.molecule_intelligence import (
    analyze_molecule_records,
    cluster_molecules,
    extract_molecules_from_segments,
    molecule_records_csv,
    pairwise_similarity,
    predict_physical_property,
    scaffold_summary,
    train_physical_property_model,
)

# PDF reporting is optional at import time so the rest of the application can
# still open if ReportLab has not yet been installed in an existing environment.
try:
    from engine.reports import build_evidence_csv, build_pdf_report
    PDF_REPORT_IMPORT_ERROR = None
except Exception as _pdf_import_exc:  # pragma: no cover - depends on local installation
    build_evidence_csv = None
    build_pdf_report = None
    PDF_REPORT_IMPORT_ERROR = str(_pdf_import_exc)

APP_VERSION = "0.9.12"


st.set_page_config(
    page_title="MoleculeTrace | Illustrated Research Workbench",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner=False, max_entries=5)
def _cached_ocr_status():
    return get_ocr_status("eng")


@st.cache_data(show_spinner=False, max_entries=2, ttl=1800, scope="session")
def _process_uploaded_document(data: bytes, filename: str, ocr_languages: str, ocr_dpi: int):
    """Load and extract once per file/settings; restore review edits from session JSON."""
    segments = load_document(
        data,
        filename,
        ocr_fallback=True,
        ocr_languages=ocr_languages,
        ocr_dpi=ocr_dpi,
    )
    restored = restore_session_export(data) if filename.lower().endswith(".json") else None
    if restored is not None:
        procedures = restored["candidate_procedures"]
        # Reprocess machine-generated structured records from an older engine.
        # The previous structured object is retained separately; human review fields
        # and manually edited procedure text are not changed.
        refresh_structured_experiments_if_older(
            procedures, segments, restored.get("extraction_engine_version")
        )
        backfill_missing_structured_experiments(procedures, segments)
        return segments, procedures, True, restored.get("document_summary", {})
    procedures = extract_procedures(segments)
    return segments, procedures, False, {}


def _show_source_quote(label: str, item: dict, quote_key: str = "source_quote") -> None:
    """Render source evidence as readable text instead of hiding it in a table cell."""
    quote = item.get(quote_key) or item.get("evidence_quote") or item.get("quote")
    if not quote:
        return
    with st.expander(label):
        st.write(f"“{quote}”")
        location = item.get("source_location") or item.get("source_page")
        if location:
            st.caption(f"Source: {location}")
        truncated = item.get("source_quote_truncated", item.get("evidence_quote_truncated", item.get("quote_truncated", False)))
        if truncated:
            st.caption("This quotation is a shortened context excerpt. Consult the full source text for the complete passage.")

# MoleculeTrace 0.9.6 understated research-workbench navigation:
# watercolor paper, fine ink outlines, warm laboratory colors and no character art.
ASSET_DIR = Path(__file__).resolve().parent / "assets"

LOGO_MARK = """<svg class="mt-mark" viewBox="0 0 104 76" role="img" aria-label="MoleculeTrace flask and molecular trace mark">
<path d="M23 8 C22 6 24 4 27 4 L43 4 C46 4 47 7 45 9 L42 12 L42 30 L63 58 C67 64 63 70 55 70 L16 70 C8 70 5 64 10 57 L30 30 L30 12 Z" fill="#fffaf0" stroke="#173b5d" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M17 53 C26 49 39 56 48 52 C54 49 58 52 62 55 L66 61 C67 65 63 68 57 68 L16 68 C10 68 8 64 12 59 Z" fill="#f2a34b" opacity=".86"/>
<path d="M16 53 C27 49 38 56 49 52 C55 50 59 52 62 55" fill="none" stroke="#df7138" stroke-width="2.1" stroke-linecap="round"/>
<path d="M49 22 L63 13 L77 21 L88 11 M63 13 L65 3 M77 21 L82 33" fill="none" stroke="#4b9f9a" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="49" cy="22" r="4.2" fill="#e8793e" stroke="#173b5d" stroke-width="1.5"/><circle cx="63" cy="13" r="4.2" fill="#dcecf1" stroke="#173b5d" stroke-width="1.5"/><circle cx="77" cy="21" r="4.2" fill="#f2b45f" stroke="#173b5d" stroke-width="1.5"/><circle cx="88" cy="11" r="4.2" fill="#dcecf1" stroke="#173b5d" stroke-width="1.5"/><circle cx="65" cy="3" r="3.1" fill="#e8793e" stroke="#173b5d" stroke-width="1.3"/><circle cx="82" cy="33" r="3.1" fill="#4b9f9a" stroke="#173b5d" stroke-width="1.3"/>
</svg>"""

def _asset_data_uri(filename: str) -> str:
    path = ASSET_DIR / filename
    if not path.is_file():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    suffix = path.suffix.lower()
    mime = "image/svg+xml" if suffix == ".svg" else "image/png"
    return f"data:{mime};base64,{encoded}"

NAV_ITEMS = [
    ("Workspace", "Workspace", "workspace.png"),
    ("Molecular Analysis", "Molecular Analyzer", "molecular_analysis.png"),
    ("Molecular Intelligence", "Molecular Intelligence", "molecular_analysis.png"),
    ("Document Intelligence", "Document Intelligence", "document_intelligence.png"),
    ("Reports & Export", "Reports & Export", "reports_export.png"),
    ("About & Methods", "About & Methods", "about_methods.png"),
]
NAV_MAP = {label: view for label, view, _icon in NAV_ITEMS}

def _set_active_nav(label: str) -> None:
    st.session_state["mt_active_nav_v096"] = label

def _set_active_workspace(destination: str) -> None:
    destination_to_nav = {
        "Molecular Analysis": "Molecular Analysis",
        "Molecular Intelligence": "Molecular Intelligence",
        "Document Intelligence": "Document Intelligence",
        "Reports & Export": "Reports & Export",
        "About & Methods": "About & Methods",
    }
    st.session_state["mt_active_nav_v096"] = destination_to_nav.get(destination, "Workspace")


def _toggle_sidebar() -> None:
    """Toggle the illustrated navigation panel from the understated application header."""
    st.session_state["mt_sidebar_open_v096"] = not bool(
        st.session_state.get("mt_sidebar_open_v096", True)
    )

st.markdown(
    """
    <style>
    :root {
        --mt-paper: #fbf7ef;
        --mt-sheet: #fffdf8;
        --mt-ink: #142f4d;
        --mt-muted: #687b87;
        --mt-line: #e3d5c4;
        --mt-navy: #173b5d;
        --mt-blue: #cfe4ef;
        --mt-blue-deep: #4c83a0;
        --mt-orange: #e96f32;
        --mt-orange-soft: #fff0df;
        --mt-green: #e5f0df;
        --mt-lavender: #eee8f5;
        --mt-teal: #4d9e98;
    }
    .stApp, [data-testid="stAppViewContainer"] {
        background-color: var(--mt-paper);
        background-image:
            radial-gradient(ellipse at 4% 8%, rgba(207,228,239,.30), transparent 27%),
            radial-gradient(ellipse at 96% 4%, rgba(245,205,163,.20), transparent 25%),
            radial-gradient(ellipse at 92% 92%, rgba(226,219,240,.22), transparent 26%);
        color: var(--mt-ink);
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 1680px;
        padding-top: .8rem;
        padding-bottom: 2.8rem;
    }
    [data-testid="stHeader"] { background: rgba(251,247,239,.92); }
    [data-testid="stSidebar"] {
        background:
            radial-gradient(ellipse at 0% 100%, rgba(210,229,214,.35), transparent 32%),
            linear-gradient(180deg, #fffaf1 0%, #f8f1e5 100%);
        border-right: 1px solid #dfd1bf;
    }
    [data-testid="stSidebar"] > div:first-child { padding-top: 1.1rem; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] label p { color: var(--mt-ink) !important; }
    [data-testid="stSidebar"] hr { border-color: var(--mt-line); margin: .85rem 0; }
    .mt-side-title {
        color: #73818a; font-size: .67rem; letter-spacing: .15em;
        text-transform: uppercase; margin: 4px 0 11px 5px;
        font-weight: 700;
    }
    [data-testid="stSidebar"] div[role="radiogroup"] { gap: 5px; }
    [data-testid="stSidebar"] div[role="radiogroup"] label {
        border: 1px solid transparent; border-radius: 12px;
        padding: .52rem .58rem; margin: 0;
        transition: background .15s ease, border-color .15s ease;
    }
    [data-testid="stSidebar"] div[role="radiogroup"] label:hover {
        background: #f4eadb; border-color: #e6d7c5;
    }
    [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
        background: #ffe8d3; border-color: #e8793e;
        box-shadow: inset 3px 0 0 #e8793e;
    }
    [data-testid="stSidebar"] div[role="radiogroup"] label p {
        color: var(--mt-ink) !important; font-size: .88rem; font-weight: 600;
    }
    .mt-sidebar-foot {
        border-top: 1px solid var(--mt-line); margin-top: 18px;
        padding-top: 12px; color: #74828a; font-size: .68rem; line-height: 1.7;
    }
    .mt-header {
        display:flex; align-items:center; justify-content:space-between;
        gap:16px; padding: 3px 0 11px; border-bottom:1px solid var(--mt-line);
        margin-bottom: 12px;
    }
    .mt-brand { display:flex; align-items:center; gap:10px; min-width:250px; }
    .mt-mark { width:61px; height:54px; flex:0 0 auto; }
    .mt-brand-name {
        font-family: "Trebuchet MS", "Segoe UI", sans-serif;
        font-size:1.72rem; line-height:1.02; color:var(--mt-navy);
        letter-spacing:-.045em; font-weight:800;
    }
    .mt-brand-name span { color:var(--mt-orange); }
    .mt-brand-note { color:#5f7887; font-size:.68rem; margin-top:4px; letter-spacing:.015em; }
    .mt-hero {
        position:relative; overflow:hidden; min-height:174px;
        border:1px solid #dfd1c0; border-radius:17px;
        background-color:#f5f2ed; background-size:cover; background-position:center;
        margin: 8px 0 18px;
        box-shadow:0 3px 12px rgba(78,63,42,.055);
    }
    .mt-hero-copy {
        position:relative; z-index:1; max-width:58%;
        padding:22px 25px 18px;
    }
    .mt-hero-eyebrow {
        color:#d76b35; font-size:.66rem; letter-spacing:.16em;
        text-transform:uppercase; font-weight:800; margin-bottom:6px;
    }
    .mt-hero h1 {
        color:#173b5d !important; font-family:"Trebuchet MS","Segoe UI",sans-serif !important;
        font-size:1.75rem !important; line-height:1.12 !important;
        letter-spacing:-.035em !important; margin:0 0 7px 0 !important;
        font-weight:800 !important;
    }
    .mt-hero p {
        color:#526d7c; font-size:.83rem; line-height:1.45;
        margin:0; max-width:590px;
    }
    .mt-hero-tag {
        position:absolute; right:16px; bottom:13px; z-index:1;
        background:rgba(255,253,248,.88); border:1px solid #d9cdbd;
        border-radius:30px; padding:5px 10px; color:#47677b;
        font-size:.62rem; letter-spacing:.08em; text-transform:uppercase;
    }
    .mt-topnav-note {
        color:#7b8588; font-size:.62rem; letter-spacing:.12em;
        text-transform:uppercase; margin: 2px 0 5px;
    }
    h1, h2, h3 {
        color:var(--mt-ink) !important;
        font-family:"Trebuchet MS","Segoe UI",sans-serif !important;
        letter-spacing:-.025em;
    }
    h1 { font-size:1.8rem !important; font-weight:800 !important; }
    h2 { font-size:1.38rem !important; font-weight:800 !important; }
    h3 { font-size:1.05rem !important; font-weight:750 !important; }
    p, li, label { color:var(--mt-ink); }
    .mt-page-kicker {
        color:#d76b35; font-family:"Trebuchet MS","Segoe UI",sans-serif;
        font-size:.67rem; letter-spacing:.13em; text-transform:uppercase;
        font-weight:800; margin: 2px 0 5px;
    }
    .mt-section-label {
        color:#55768a; font-size:.66rem; letter-spacing:.12em;
        text-transform:uppercase; border-bottom:1px solid var(--mt-line);
        padding-bottom:7px; margin:12px 0 12px 0; font-weight:800;
    }
    .mt-inline-note { color:var(--mt-muted); font-size:.78rem; }
    .mt-evidence-note {
        background:linear-gradient(135deg,rgba(222,237,244,.85),rgba(255,253,248,.96));
        border:1px solid #c8dce5; border-radius:13px;
        padding:12px 14px; margin-top:12px; color:#294e68;
        font-size:.79rem; line-height:1.5;
    }
    .mt-evidence-note strong { color:#173b5d; font-size:.9rem; }
    div[data-testid="stMetric"] {
        background:rgba(255,253,248,.88); border:1px solid #e5d8c8;
        border-top:3px solid var(--mt-orange); border-radius:13px;
        padding:10px 11px 8px; box-shadow:0 2px 7px rgba(78,63,42,.035);
    }
    div[data-testid="stMetricLabel"] { color:#6a7d88; font-size:.72rem; }
    div[data-testid="stMetricValue"] {
        color:var(--mt-ink); font-family:"Trebuchet MS","Segoe UI",sans-serif;
        font-weight:800;
    }
    div[data-testid="stForm"] {
        background:rgba(255,253,248,.94); border:1px solid #e2d3c1;
        border-radius:15px; padding:1rem 1.05rem .8rem 1.05rem;
        box-shadow:0 2px 9px rgba(78,63,42,.035);
    }
    .stTextInput input, .stTextArea textarea,
    .stSelectbox div[data-baseweb="select"] > div,
    .stNumberInput input, .stDateInput input {
        background:#fffefa; border:1px solid #d5c7b6;
        border-radius:10px; color:var(--mt-ink);
    }
    .stTextInput input, .stTextArea textarea {
        font-family:"DejaVu Sans Mono",Consolas,monospace; font-size:.88rem;
    }
    .stButton button, .stDownloadButton button, .stFormSubmitButton button {
        border-radius:11px !important; border:1px solid #b9d0dc !important;
        background:#f7fbfc !important; color:#173b5d !important;
        box-shadow:none !important; font-weight:700;
        transition:transform .12s ease, box-shadow .12s ease, background .12s ease;
    }
    .stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
        background:#e96f32 !important; border-color:#d95e25 !important;
        color:#fffaf3 !important;
    }
    .stButton button:hover, .stDownloadButton button:hover,
    .stFormSubmitButton button:hover {
        border-color:#e8793e !important; box-shadow:0 3px 9px rgba(215,111,50,.12) !important;
        transform:translateY(-1px);
    }
    div[data-testid="stExpander"] {
        border:1px solid #e2d4c3; border-radius:13px;
        background:rgba(255,253,248,.90);
    }
    div[data-testid="stDataFrame"], div[data-testid="stTable"] {
        border:1px solid #e2d4c3; border-radius:12px;
        overflow:hidden; background:#fffdf8;
    }
    div[data-testid="stAlert"] { border-radius:12px; }
    [data-testid="stImage"] img { border-radius:12px; }
    [data-testid="stTabs"] button {
        color:#173b5d; font-weight:700;
    }
    [data-testid="stTabs"] button[aria-selected="true"] {
        color:#d95e25; border-bottom-color:#e96f32;
    }
    hr { border-color:var(--mt-line) !important; }
    code, pre { border-radius:9px !important; }
    a { color:#276b91 !important; }
    #MainMenu, footer { visibility:hidden; }
    @media (max-width: 1050px) {
        .mt-brand { min-width:0; }
        .mt-brand-name { font-size:1.4rem; }
        .mt-hero-copy { max-width:75%; }
        .mt-hero { min-height:160px; }
    }
    @media (max-width: 760px) {
        [data-testid="stMainBlockContainer"] { padding-left:.85rem; padding-right:.85rem; }
        .mt-header { align-items:flex-start; flex-direction:column; }
        .mt-hero-copy { max-width:100%; padding:18px; }
        .mt-hero { background-position:65% center; }
        .mt-hero-tag { display:none; }
    }
    
    /* 0.9.4 typography and clean Streamlit chrome */
    header[data-testid="stHeader"],
    [data-testid="stHeader"],
    [data-testid="stToolbar"],
    [data-testid="stDecoration"],
    [data-testid="stStatusWidget"],
    button[data-testid="stDeployButton"] {
        display: none !important;
        visibility: hidden !important;
        height: 0 !important;
        min-height: 0 !important;
        opacity: 0 !important;
        pointer-events: none !important;
    }
    [data-testid="stMainBlockContainer"] {
        padding-top: .45rem !important;
    }
    html, body, .stApp {
        font-family: "Aptos", "Segoe UI", "DejaVu Sans", sans-serif !important;
        font-size: 15px;
        color: var(--mt-ink);
    }
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li {
        font-size: .96rem;
        line-height: 1.58;
        color: #243f56;
    }
    h1, h2, h3, h4 {
        font-family: "Georgia", "Cambria", "Times New Roman", serif !important;
        letter-spacing: -.018em !important;
        color: #173b5d !important;
    }
    h1 { font-size: 2rem !important; line-height: 1.18 !important; }
    h2 { font-size: 1.48rem !important; line-height: 1.25 !important; }
    h3 { font-size: 1.18rem !important; line-height: 1.3 !important; }
    .mt-brand-name {
        font-family: "Georgia", "Cambria", serif !important;
        font-size: 1.92rem !important;
        line-height: 1.02 !important;
        font-weight: 700 !important;
        letter-spacing: -.035em !important;
        color: #173b5d !important;
    }
    .mt-brand-note {
        font-size: .78rem !important;
        line-height: 1.35 !important;
        font-weight: 600;
        color: #536f7f !important;
        letter-spacing: .02em;
    }
    .mt-hero h1 {
        font-family: "Georgia", "Cambria", serif !important;
        font-size: 2rem !important;
        line-height: 1.18 !important;
        letter-spacing: -.025em !important;
        font-weight: 700 !important;
    }
    .mt-hero p {
        font-size: .94rem !important;
        line-height: 1.55 !important;
        color: #3f6074 !important;
        font-weight: 500;
    }
    .mt-hero-eyebrow, .mt-page-kicker {
        font-size: .74rem !important;
        letter-spacing: .13em !important;
        font-weight: 800 !important;
    }
    .mt-section-label {
        font-size: .76rem !important;
        letter-spacing: .13em !important;
        font-weight: 800 !important;
        color: #416a82 !important;
    }
    .mt-side-title {
        font-size: .74rem !important;
        letter-spacing: .13em !important;
        color: #526d7d !important;
        font-weight: 800 !important;
        margin: 5px 0 14px 4px !important;
    }
    .mt-nav-icon {
        height: 43px;
        width: 100%;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .mt-nav-icon img {
        display: block;
        width: 42px;
        height: 42px;
        object-fit: contain;
        filter: drop-shadow(0 1px 1px rgba(23,59,93,.08));
    }
    [data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {
        align-items: center;
        gap: .28rem !important;
        margin: 1px 0 !important;
    }
    [data-testid="stSidebar"] .stButton > button {
        min-height: 42px !important;
        height: 42px !important;
        padding: .35rem .55rem !important;
        border-radius: 12px !important;
        font-family: "Aptos", "Segoe UI", sans-serif !important;
        font-size: .88rem !important;
        line-height: 1.2 !important;
        font-weight: 650 !important;
        text-align: left !important;
        justify-content: flex-start !important;
        background: rgba(255,253,248,.52) !important;
        color: #173b5d !important;
        border: 1px solid transparent !important;
        box-shadow: none !important;
        transform: none !important;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background: #f5eadb !important;
        border-color: #e4d2bd !important;
    }
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background: #ffe9d7 !important;
        border-color: #e5b18b !important;
        color: #173b5d !important;
        box-shadow: inset 3px 0 0 #e96f32 !important;
    }
    .mt-sidebar-foot {
        font-size: .73rem !important;
        line-height: 1.8 !important;
        color: #637985 !important;
        margin-top: 20px !important;
    }
    .mt-ready-state {
        color: #3c8e79;
        margin-top: 5px;
        font-weight: 700;
    }
    .stButton button, .stDownloadButton button, .stFormSubmitButton button {
        font-family: "Aptos", "Segoe UI", sans-serif !important;
        font-size: .88rem !important;
        font-weight: 700 !important;
        min-height: 42px;
    }
    .stTextInput input, .stTextArea textarea,
    .stSelectbox div[data-baseweb="select"] > div,
    .stNumberInput input, .stDateInput input {
        font-family: "Aptos", "Segoe UI", sans-serif !important;
        font-size: .94rem !important;
        min-height: 42px;
    }
    div[data-testid="stMetricLabel"] {
        font-size: .82rem !important;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"] {
        font-family: "Georgia", "Cambria", serif !important;
        font-size: 1.75rem !important;
    }
    @media (max-width: 760px) {
        .mt-brand-name { font-size: 1.62rem !important; }
        .mt-nav-icon { height: 39px; }
        .mt-nav-icon img { width: 37px; height: 37px; }
        [data-testid="stSidebar"] .stButton > button {
            min-height: 39px !important; height: 39px !important;
            font-size: .82rem !important;
        }
    }

    /* 0.9.6: the custom header owns sidebar visibility.
       The marker is rendered in the main document; :has() is supported by current Edge/Chrome. */
    [data-testid="stAppViewContainer"]:has(.mt-sidebar-open) [data-testid="stSidebar"] {
        display: flex !important;
        flex: 0 0 18rem !important;
        width: 18rem !important;
        min-width: 18rem !important;
        max-width: 18rem !important;
        min-height: 100vh !important;
        position: relative !important;
        inset-inline-start: 0 !important;
        transform: translateX(0) !important;
        visibility: visible !important;
        opacity: 1 !important;
    }
    [data-testid="stAppViewContainer"]:has(.mt-sidebar-closed) [data-testid="stSidebar"] {
        display: none !important;
        flex: 0 0 0 !important;
        width: 0 !important;
        min-width: 0 !important;
        max-width: 0 !important;
    }
    [data-testid="stAppViewContainer"] [data-testid="stMain"] {
        flex: 1 1 auto !important;
        min-width: 0 !important;
    }

    /* 0.9.6 — restrained header navigation, matching the cream-paper research layout. */
    /* Compact, horizontal sidebar toggle: enough room for its label without wrapping. */
    .st-key-mt-topnav-toggle {
        min-width: 0 !important;
        width: 100% !important;
    }
    .st-key-mt-topnav-toggle button {
        width: 100% !important;
        min-width: 94px !important;
        min-height: 40px !important;
        height: 40px !important;
        padding: .35rem .72rem !important;
        border-radius: 10px !important;
        border: 1px solid #dfd3c4 !important;
        background: rgba(255,253,248,.88) !important;
        color: #365b73 !important;
        box-shadow: 0 1px 3px rgba(23,59,93,.045) !important;
        font-family: "Aptos", "Segoe UI", sans-serif !important;
        font-size: .82rem !important;
        line-height: 1 !important;
        font-weight: 650 !important;
        letter-spacing: .01em !important;
        white-space: nowrap !important;
        flex-wrap: nowrap !important;
        gap: .38rem !important;
        transition: background .14s ease, border-color .14s ease, color .14s ease !important;
    }
    .st-key-mt-topnav-toggle button:hover {
        background: #fff1e4 !important;
        border-color: #e5b18b !important;
        color: #173b5d !important;
        transform: none !important;
        box-shadow: 0 2px 6px rgba(215,111,50,.09) !important;
    }
    .st-key-mt-topnav-toggle button span[class*="material-symbols"] {
        flex: 0 0 auto !important;
        font-size: 1.08rem !important;
        color: #d76b35 !important;
    }
    @media (max-width: 1050px) {
        .st-key-mt-topnav-toggle button {
            min-width: 88px !important;
            padding-left: .55rem !important;
            padding-right: .55rem !important;
            font-size: .78rem !important;
        }
    }

    .st-key-mt-topnav-analyze button,
    .st-key-mt-topnav-literature button,
        min-height: 40px !important;
        height: 40px !important;
        padding: .35rem .6rem !important;
        border-radius: 6px !important;
        border: 1px solid transparent !important;
        background: transparent !important;
        color: #536d7c !important;
        box-shadow: none !important;
        font-family: "Aptos", "Segoe UI", sans-serif !important;
        font-size: .88rem !important;
        font-weight: 550 !important;
        letter-spacing: 0 !important;
        transition: background .14s ease, border-color .14s ease, color .14s ease !important;
    }
    .st-key-mt-topnav-analyze button:hover,
    .st-key-mt-topnav-literature button:hover,
        background: #f3eee5 !important;
        border-color: #e3d5c4 !important;
        color: #173b5d !important;
        transform: none !important;
        box-shadow: none !important;
    }
    .st-key-mt-topnav-analyze button[kind="primary"],
    .st-key-mt-topnav-literature button[kind="primary"],
        background: #f8eadb !important;
        border: 1px solid #e6c8ad !important;
        color: #173b5d !important;
        box-shadow: none !important;
        font-weight: 650 !important;
    }
    .st-key-mt-topnav-analyze button span[class*="material-symbols"],
    .st-key-mt-topnav-literature button span[class*="material-symbols"],
        font-size: 1rem !important;
        color: #6a8290 !important;
    }
    .st-key-mt-topnav-analyze button[kind="primary"] span[class*="material-symbols"],
    .st-key-mt-topnav-literature button[kind="primary"] span[class*="material-symbols"],
        color: #d76b35 !important;
    }
    @media (max-width: 1050px) {
        .st-key-mt-topnav-analyze button,
        .st-key-mt-topnav-literature button,
            min-height: 38px !important;
            height: 38px !important;
            font-size: .82rem !important;
        }
    }

    </style>
    """,
    unsafe_allow_html=True,
)

if "mt_active_nav_v096" not in st.session_state:
    st.session_state["mt_active_nav_v096"] = "Workspace"
if "mt_sidebar_open_v096" not in st.session_state:
    st.session_state["mt_sidebar_open_v096"] = True

sidebar_open = bool(st.session_state.get("mt_sidebar_open_v096", True))
sidebar_marker = "mt-sidebar-open" if sidebar_open else "mt-sidebar-closed"
st.markdown(
    f'<span class="mt-sidebar-state {sidebar_marker}" aria-hidden="true"></span>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown('<div class="mt-side-title">Research workspaces</div>', unsafe_allow_html=True)
    for nav_label, nav_view, icon_filename in NAV_ITEMS:
        icon_uri = _asset_data_uri(f"navigation_icons/{icon_filename}")
        icon_col, button_col = st.columns([0.23, 0.77], gap="small")
        with icon_col:
            st.markdown(
                f'<div class="mt-nav-icon"><img src="{icon_uri}" alt="{nav_label} icon"></div>',
                unsafe_allow_html=True,
            )
        with button_col:
            nav_key = {
                "Workspace": "workspace",
                "Molecular Analyzer": "molecular_analysis",
                "Molecular Intelligence": "molecular_intelligence",
                "Document Intelligence": "document_intelligence",
                "Reports & Export": "reports_export",
                "About & Methods": "about_methods",
            }[nav_view]
            st.button(
                nav_label,
                key=f"mt_sidebar_nav_v095_{nav_key}",
                type="primary" if st.session_state.get("mt_active_nav_v096") == nav_label else "secondary",
                use_container_width=True,
                on_click=_set_active_nav,
                args=(nav_label,),
            )
    active_nav = st.session_state.get("mt_active_nav_v096", "Workspace")
    active_view = NAV_MAP.get(active_nav, "Molecular Analyzer")
    st.markdown(
        f"""<div class="mt-sidebar-foot"><div>SESSION-ISOLATED WORKSPACE</div><div>Version {APP_VERSION} · RDKit engine</div><div class="mt-ready-state">● Ready for analysis</div></div>""",
        unsafe_allow_html=True,
    )

header_cols = st.columns([0.82, 2.35, 1, 1], gap="small")
with header_cols[0]:
    with st.container(key="mt-topnav-toggle"):
        st.button(
            "Hide" if sidebar_open else "Menu",
            key="mt_sidebar_toggle_v096",
            icon=":material/left_panel_close:" if sidebar_open else ":material/left_panel_open:",
            help="Show or hide the illustrated research navigation",
            use_container_width=True,
            on_click=_toggle_sidebar,
        )
with header_cols[1]:
    st.markdown(
        f"""<div class="mt-brand">{LOGO_MARK}<div><div class="mt-brand-name">Molecule<span>Trace</span></div><div class="mt-brand-note">Evidence-Driven Molecular Intelligence</div></div></div>""",
        unsafe_allow_html=True,
    )

top_navigation = [
    (
        header_cols[2], "Analyze", "Molecular Analysis", "mt_top_nav_analyze_v096",
        "mt-topnav-analyze", ":material/science:", {"Molecular Analysis"}
    ),
    (
        header_cols[3], "Literature", "Document Intelligence", "mt_top_nav_literature_v096",
        "mt-topnav-literature", ":material/menu_book:", {"Document Intelligence"}
    ),
]
for column, label, destination, key, container_key, icon, active_labels in top_navigation:
    with column:
        with st.container(key=container_key):
            st.button(
                label,
                key=key,
                icon=icon,
                type="primary" if active_nav in active_labels else "secondary",
                use_container_width=True,
                on_click=_set_active_workspace,
                args=(destination,),
            )

hero_meta = {
    "Workspace": (
        "Research Workspace",
        "A practical starting point for molecular structure analysis and scientific document review.",
    ),
    "Molecular Analyzer": (
        "Molecular Analysis",
        "Inspect structures, calculate RDKit descriptors, and retain traceable molecular identifiers.",
    ),
    "Molecular Intelligence": (
        "Molecular Intelligence",
        "Extract molecular identifiers, compare structures, discover scaffolds, and build research property models.",
    ),
    "Document Intelligence": (
        "Literature & Document Intelligence",
        "Extract experimental procedures and source-linked evidence from scientific documents.",
    ),
    "Reports & Export": (
        "Reports & Export",
        "Collect document evidence and prepare reproducible research files.",
    ),
    "About & Methods": (
        "About MoleculeTrace",
        "A clear account of the workbench, its methods, scientific scope, and practical limitations.",
    ),
}
hero_title, hero_subtitle = hero_meta[active_view]
banner_uri = _asset_data_uri("watercolor_lab_banner.png")
banner_style = (
    f"background-image:linear-gradient(90deg,rgba(255,250,241,.98) 0%,rgba(255,250,241,.88) 43%,rgba(255,250,241,.12) 100%),url('{banner_uri}');"
    if banner_uri else
    "background:linear-gradient(120deg,#e6eff4,#f7e9d8);"
)
st.markdown(
    f"""<section class="mt-hero" style="{banner_style}">
      <div class="mt-hero-copy">
        <div class="mt-hero-eyebrow">MOLECULETRACE · SCIENTIFIC RESEARCH WORKSPACE</div>
        <h1>{hero_title}</h1>
        <p>{hero_subtitle}</p>
      </div>
      <div class="mt-hero-tag">LOCAL SESSION · VERSION {APP_VERSION}</div>
    </section>""",
    unsafe_allow_html=True,
)

if active_view == "Workspace":
    st.markdown('<div class="mt-page-kicker">MOLECULETRACE / RESEARCH WORKSPACE</div>', unsafe_allow_html=True)
    st.subheader("A practical workbench for molecular research")
    st.write(
        "Move from a molecular structure to the literature and experimental evidence around it. "
        "Each workspace has a defined task, while the original source and the limits of each result remain visible."
    )
    st.markdown("### Choose a research task")
    workspace_cards = [
        ("Molecular analysis", "Validate a SMILES structure, calculate selected descriptors, and inspect its 2D depiction.", "Molecular Analysis", "mt_workspace_open_molecular"),
        ("Molecular intelligence", "Extract SMILES and InChI identifiers, compare molecular fingerprints, group scaffolds, and train physical-property models.", "Molecular Intelligence", "mt_workspace_open_molecular_intelligence"),
        ("Document intelligence", "Extract candidate procedures and source-linked evidence from papers, patents, and supporting files.", "Document Intelligence", "mt_workspace_open_documents"),        ("Reports and export", "Prepare PDF reports and download structured document evidence.", "Reports & Export", "mt_workspace_open_reports"),
    ]
    for row_start in range(0, len(workspace_cards), 3):
        card_columns = st.columns(3, gap="large")
        for column, (card_title, card_text, destination, button_key) in zip(
            card_columns, workspace_cards[row_start:row_start + 3]
        ):
            with column:
                with st.container(border=True):
                    st.markdown(f"#### {card_title}")
                    st.write(card_text)
                    st.button(
                        "Open workspace",
                        key=button_key,
                        use_container_width=True,
                        on_click=_set_active_nav,
                        args=(destination,),
                    )
    st.divider()
    st.markdown("### Working with research data")
    st.write(
        "MoleculeTrace does not require researcher accounts. Work is held in the active browser session. "
        "Download important outputs before leaving, and use the local installation for confidential or unpublished material."
    )
elif active_view == "Molecular Analyzer":
    st.markdown('<div class="mt-page-kicker">01 / STRUCTURE & DESCRIPTORS</div>', unsafe_allow_html=True)
    st.subheader("Analyze a molecule")
    st.write(
        "Inspect a molecular structure, calculate RDKit descriptors, and keep the original "
        "and canonical identifiers visible alongside the 2D depiction."
    )

    example_structures = {
        "Ethanol": "CCO",
        "Aspirin": "CC(=O)Oc1ccccc1C(=O)O",
        "Caffeine": "Cn1c(=O)c2c(ncn2C)n(C)c1=O",
    }
    input_col, reference_col = st.columns([1.45, 0.75], gap="large")
    with reference_col:
        st.markdown('<div class="mt-section-label">REFERENCE STRUCTURES</div>', unsafe_allow_html=True)
        selected_example = st.selectbox(
            "Load a reference molecule",
            list(example_structures),
            index=1,
            key="mt_reference_molecule_v094",
        )
        reference_image = draw_molecule(example_structures[selected_example])
        if reference_image is not None:
            st.image(
                reference_image,
                caption=f"{selected_example} · RDKit 2D reference",
                use_container_width=True,
            )
        st.code(example_structures[selected_example], language="text")
        if st.button("Load into structure field", use_container_width=True, key="mt_load_reference_v094"):
            st.session_state["mt_smiles_input_v092"] = example_structures[selected_example]
        st.caption(
            "These are quick-start structures for interface testing. They are not a training "
            "dataset and do not imply any biological or toxicity conclusion."
        )
        st.markdown(
            """<div class="mt-evidence-note"><strong>Literature Evidence</strong><br>
            Upload a paper, patent or supplementary file in Document Intelligence to extract
            source-linked experimental evidence. No literature records are fabricated or
            assumed for a molecule.</div>""",
            unsafe_allow_html=True,
        )
        st.button(
            "Open Document Intelligence  →",
            key="mt_open_literature_from_molecule_v094",
            use_container_width=True,
            on_click=_set_active_workspace,
            args=("Document Intelligence",),
        )

    with input_col:
        st.markdown('<div class="mt-section-label">STRUCTURE INPUT</div>', unsafe_allow_html=True)
        with st.form("molecular_analysis_form"):
            smiles_input = st.text_input(
                "SMILES string",
                placeholder="Paste a SMILES structure, e.g. CCO",
                key="mt_smiles_input_v094",
            )
            analyze_button = st.form_submit_button(
                "Analyze structure  →",
                use_container_width=True,
            )

    if analyze_button:
        if not smiles_input.strip():
            st.warning("Please enter a SMILES string.")
        else:
            try:
                result = analyze_smiles(smiles_input.strip())
                if not result.get("valid"):
                    st.error("Invalid SMILES structure. Please verify the input.")
                else:
                    st.markdown('<div class="mt-section-label">ANALYSIS RECORD</div>', unsafe_allow_html=True)
                    st.success("Structure parsed successfully by RDKit.")
                    structure_col, properties_col = st.columns([1.1, 0.9], gap="large")
                    with structure_col:
                        st.subheader("Structure canvas")
                        image = draw_molecule(smiles_input.strip())
                        if image is not None:
                            st.image(
                                image,
                                caption="2D depiction generated by RDKit",
                                use_container_width=True,
                            )
                            image_buffer = io.BytesIO()
                            image.save(image_buffer, format="PNG")
                            st.download_button(
                                "Download 2D structure (PNG)",
                                data=image_buffer.getvalue(),
                                file_name="molecule_structure.png",
                                mime="image/png",
                            )
                    with properties_col:
                        st.subheader("Descriptor ledger")
                        st.metric("Molecular formula", result["formula"])
                        descriptor_cols = st.columns(2)
                        descriptor_cols[0].metric("Molecular weight", f'{result["molecular_weight"]} g/mol')
                        descriptor_cols[1].metric("QED drug-likeness", f'{result["qed"]:.3f}')
                        descriptor_cols[0].metric("Calculated LogP", result["logP"])
                        descriptor_cols[1].metric("TPSA", f'{result["TPSA"]} Å²')
                        st.dataframe(
                            [
                                {"Descriptor": "Hydrogen-bond donors", "Value": result["H_bond_donors"]},
                                {"Descriptor": "Hydrogen-bond acceptors", "Value": result["H_bond_acceptors"]},
                                {"Descriptor": "Rotatable bonds", "Value": result["rotatable_bonds"]},
                                {"Descriptor": "Total rings", "Value": result["ring_count"]},
                                {"Descriptor": "Aromatic rings", "Value": result["aromatic_ring_count"]},
                                {"Descriptor": "Fraction Csp3", "Value": result["fraction_csp3"]},
                                {"Descriptor": "Formal charge", "Value": result["formal_charge"]},
                                {"Descriptor": "Heavy atoms", "Value": result["heavy_atoms"]},
                            ],
                            hide_index=True,
                            use_container_width=True,
                        )
                        st.caption(
                            "QED is a heuristic drug-likeness score (0–1), not a prediction of efficacy, "
                            "toxicity, clinical success or regulatory suitability."
                        )
                    st.markdown('<div class="mt-section-label">IDENTIFIERS & EXPORT</div>', unsafe_allow_html=True)
                    st.text_input(
                        "Original SMILES",
                        value=smiles_input.strip(),
                        disabled=True,
                        key="mt_original_smiles_result_v092",
                    )
                    st.text_input(
                        "Canonical SMILES",
                        value=result["canonical_smiles"],
                        disabled=True,
                        key="mt_canonical_smiles_result_v092",
                    )
                    st.download_button(
                        "Download molecular analysis (JSON)",
                        data=json.dumps(result, indent=2, ensure_ascii=False),
                        file_name="molecular_analysis.json",
                        mime="application/json",
                    )
                    st.markdown('<div class="mt-section-label">CALCULATION TRACE · PROVENANCE OF DERIVED VALUES</div>', unsafe_allow_html=True)
                    trace_cols = st.columns(4)
                    trace_steps = [
                        ("01 / INPUT", "SMILES received", "Original input retained"),
                        ("02 / PARSE", "Structure parsed", "RDKit molecular graph created"),
                        ("03 / CALCULATE", "Descriptors derived", "Calculated from parsed structure"),
                        ("04 / EXPORT", "Record available", "JSON and 2D image can be exported"),
                    ]
                    for trace_col, trace_step in zip(trace_cols, trace_steps):
                        with trace_col:
                            st.caption(trace_step[0])
                            st.markdown(f"**{trace_step[1]}**")
                            st.caption(trace_step[2])
            except Exception as exc:
                st.error(f"Molecular analysis error: {exc}")

    st.markdown('<div class="mt-section-label">WORKSPACE NOTE</div>', unsafe_allow_html=True)
    st.caption(
        "MoleculeTrace separates structure parsing and calculated descriptors from experimental "
        "evidence. A valid SMILES string is not evidence of safety, activity, or toxicity."
    )


elif active_view == "Molecular Intelligence":
    st.markdown('<div class="mt-page-kicker">02 / MOLECULAR INTELLIGENCE</div>', unsafe_allow_html=True)
    st.subheader("Discover and compare molecules")
    st.write(
        "Extract explicitly labelled molecular identifiers from research documents, validate them with RDKit, "
        "then compare structures using molecular fingerprints, scaffolds and functional-group patterns."
    )
    st.info(
        "Extraction currently recognises explicitly labelled SMILES and InChI identifiers. It does not infer "
        "structures from chemical names, drawings or reaction schemes. Review every candidate against its source."
    )

    source_report = st.session_state.get("moleculetrace_document_report_v096")
    if source_report and source_report.get("export_result", {}).get("segments"):
        if st.button("Use segments from the last Document Intelligence upload", key="mt_mol_use_last_document"):
            st.session_state["mt_mol_source_segments"] = source_report["export_result"]["segments"]
            st.session_state["mt_mol_source_label"] = source_report.get("file_name", "Previous document")
    molecule_upload = st.file_uploader(
        "Or upload a document containing labelled SMILES / InChI",
        type=SUPPORTED_EXTENSIONS,
        key="mt_mol_source_upload",
        help="Native text extraction is used here. Scanned documents should first be OCR-processed in Document Intelligence.",
    )
    pasted_source = st.text_area(
        "Or paste source text / labelled structures",
        height=130,
        placeholder="Example: Compound A — SMILES: CC(=O)Oc1ccccc1C(=O)O",
        key="mt_mol_source_text",
    )
    manual_smiles = st.text_area(
        "Optional: add one SMILES or InChI identifier per line",
        height=90,
        placeholder="CCO\nCC(=O)Oc1ccccc1C(=O)O",
        key="mt_mol_manual_structures",
    )
    if st.button("Extract and validate molecular structures", type="primary", key="mt_mol_extract_button"):
        segments = list(st.session_state.get("mt_mol_source_segments", []))
        if molecule_upload is not None:
            try:
                segments.extend(load_document(
                    molecule_upload.getvalue(), molecule_upload.name, ocr_fallback=False
                ))
                st.session_state["mt_mol_source_label"] = molecule_upload.name
            except Exception as exc:
                st.error(f"Could not read the uploaded source: {exc}")
        if pasted_source.strip():
            segments.append({"location": "Pasted source text", "text": pasted_source})
        if manual_smiles.strip():
            for line_number, line in enumerate(manual_smiles.splitlines(), start=1):
                if line.strip():
                    segments.append({
                        "location": f"Manually supplied identifier · line {line_number}",
                        "text": f"SMILES: {line.strip()}",
                    })
        if not segments:
            st.warning("Upload a source, paste text, or provide at least one molecular identifier.")
        else:
            with st.spinner("Finding and validating labelled molecular identifiers..."):
                extraction = extract_molecules_from_segments(segments)
            st.session_state["mt_mol_extraction_result"] = extraction
            st.session_state["mt_mol_analysed_records"] = []
            st.success(
                f"Found {extraction['valid_occurrences']} valid occurrence(s) and "
                f"{extraction['unique_molecules']} unique molecule(s)."
            )

    extraction = st.session_state.get("mt_mol_extraction_result")
    if extraction:
        metrics = st.columns(4)
        metrics[0].metric("Valid occurrences", extraction["valid_occurrences"])
        metrics[1].metric("Unique molecules", extraction["unique_molecules"])
        metrics[2].metric("Invalid candidates", len(extraction["invalid_candidates"]))
        metrics[3].metric("Extraction engine", extraction["engine_version"])
        st.caption(extraction["method_note"])
        if extraction["invalid_candidates"]:
            with st.expander("Candidates requiring manual review", expanded=True):
                st.dataframe(
                    [
                        {"Candidate": item["source_identifier"], "Location": item["location"], "Reason": item["review_note"]}
                        for item in extraction["invalid_candidates"]
                    ],
                    hide_index=True,
                    use_container_width=True,
                )
        records = extraction["records"]
        if records:
            with st.expander("Source traceability", expanded=False):
                st.dataframe(
                    [
                        {
                            "Molecule ID": item["molecule_id"],
                            "Canonical SMILES": item["canonical_smiles"],
                            "Occurrences": item["source_occurrences"],
                            "Locations": " | ".join(item["source_locations"]),
                            "Source context": item["source_context"],
                        }
                        for item in records
                    ],
                    hide_index=True,
                    use_container_width=True,
                )
            if st.button("Run molecular algorithms", type="primary", key="mt_mol_run_algorithms"):
                with st.spinner("Calculating descriptors, fingerprints, scaffolds and structural patterns..."):
                    st.session_state["mt_mol_analysed_records"] = analyze_molecule_records(records)
            analysed = st.session_state.get("mt_mol_analysed_records", [])
            if analysed:
                st.markdown('<div class="mt-section-label">STRUCTURE AND PROPERTY PROFILE</div>', unsafe_allow_html=True)
                table_rows = []
                for item in analysed:
                    table_rows.append({
                        "Molecule": item["molecule_id"],
                        "Formula": item["formula"],
                        "MW (g/mol)": item["molecular_weight"],
                        "LogP (calculated)": round(item["descriptors"]["MolLogP"], 3),
                        "TPSA (Å²)": round(item["descriptors"]["TPSA"], 3),
                        "HBD": item["descriptors"]["HBD"],
                        "HBA": item["descriptors"]["HBA"],
                        "Scaffold": item["scaffold"],
                        "Functional groups": ", ".join(item["functional_groups"]),
                    })
                st.dataframe(table_rows, hide_index=True, use_container_width=True)
                st.download_button(
                    "Download molecular analysis (CSV)",
                    data=molecule_records_csv(analysed),
                    file_name="moleculetrace_molecular_analysis.csv",
                    mime="text/csv",
                    key="mt_mol_download_analysis",
                )

                st.markdown('<div class="mt-section-label">MOLECULAR SIMILARITY & CLUSTERING</div>', unsafe_allow_html=True)
                sim_col, cluster_col = st.columns(2)
                with sim_col:
                    similarity_floor = st.slider(
                        "Minimum Tanimoto similarity",
                        min_value=0.0, max_value=1.0, value=0.35, step=0.05,
                        key="mt_mol_similarity_floor",
                    )
                    if len(analysed) <= 250:
                        pairs = pairwise_similarity(analysed, min_similarity=similarity_floor)
                        st.metric("Pairs above threshold", len(pairs))
                        if pairs:
                            st.dataframe(pairs[:100], hide_index=True, use_container_width=True)
                        else:
                            st.caption("No pairs met this similarity threshold.")
                    else:
                        st.warning("Pairwise similarity is limited to 250 molecules per run.")
                with cluster_col:
                    cutoff = st.slider(
                        "Butina cluster similarity cutoff",
                        min_value=0.2, max_value=0.95, value=0.6, step=0.05,
                        key="mt_mol_cluster_cutoff",
                    )
                    if len(analysed) <= 250:
                        clusters = cluster_molecules(analysed, similarity_cutoff=cutoff)
                        st.metric("Structural clusters", len(clusters))
                        st.dataframe(clusters, hide_index=True, use_container_width=True)
                    else:
                        st.warning("Clustering is limited to 250 molecules per run.")

                with st.expander("Bemis–Murcko scaffold families", expanded=False):
                    scaffold_rows = scaffold_summary(analysed)
                    st.dataframe(scaffold_rows, hide_index=True, use_container_width=True)
                with st.expander("Functional-group pattern counts", expanded=False):
                    group_counts = Counter()
                    for item in analysed:
                        group_counts.update(item["functional_groups"].keys())
                    st.dataframe(
                        [{"Functional group": name, "Molecules containing group": count}
                         for name, count in group_counts.most_common()],
                        hide_index=True,
                        use_container_width=True,
                    )

    st.divider()
    st.markdown('<div class="mt-section-label">RESEARCH PROPERTY MODEL BUILDER</div>', unsafe_allow_html=True)
    st.write(
        "Train a real molecular regression model from a curated dataset of measured physical properties. "
        "MoleculeTrace compares tree-based algorithms using scaffold-grouped cross-validation and reserves "
        "a scaffold-disjoint test set. No pre-trained accuracy is claimed."
    )
    st.caption(
        "Supported endpoints: water solubility (logS), melting point, boiling point, density, refractive index, "
        "and experimental logP. Hazard, toxicity and biological-activity endpoints are not supported in this module."
    )
    property_file = st.file_uploader(
        "Upload a CSV dataset with a SMILES column and a measured physical-property column",
        type=["csv"],
        key="mt_property_dataset_upload",
    )
    if property_file is not None:
        try:
            csv_text = property_file.getvalue().decode("utf-8-sig")
            dataset_rows = list(csv.DictReader(io.StringIO(csv_text)))
            if not dataset_rows:
                st.warning("The CSV contains no data rows.")
            else:
                available_columns = list(dataset_rows[0].keys())
                col_a, col_b = st.columns(2)
                with col_a:
                    smiles_column = st.selectbox("Structure column", available_columns, key="mt_property_smiles_col")
                with col_b:
                    value_column = st.selectbox("Measured property column", available_columns, index=min(1, len(available_columns)-1), key="mt_property_value_col")
                property_options = {
                    "Water solubility (logS)": "log10(mol/L)",
                    "Melting point": "°C",
                    "Boiling point": "°C",
                    "Density": "g/cm³",
                    "Refractive index": "unitless",
                    "Experimental logP": "log10",
                }
                property_name = st.selectbox("Property represented by the target column", list(property_options), key="mt_property_name")
                units = st.text_input("Measurement units (verify all rows use the same units)", value=property_options[property_name], key="mt_property_units")
                st.caption(f"Dataset rows: {len(dataset_rows)} · Required minimum: 40 unique valid structures and 8 scaffold/acyclic groups.")
                if st.button("Train and evaluate physical-property models", type="primary", key="mt_property_train"):
                    try:
                        with st.spinner("Auditing structures and training scaffold-aware models..."):
                            bundle = train_physical_property_model(
                                dataset_rows, smiles_column, value_column,
                                property_name=property_name, units=units,
                            )
                        st.session_state["mt_physical_property_model"] = bundle
                        st.success(f"Selected model: {bundle['model_name']}")
                    except Exception as exc:
                        st.error(f"Model training was not completed: {exc}")
                bundle = st.session_state.get("mt_physical_property_model")
                if bundle and bundle.get("property_name") == property_name:
                    st.markdown("#### Held-out evaluation")
                    metric_cols = st.columns(4)
                    metric_cols[0].metric("Test compounds", bundle["metrics"]["n_test"])
                    metric_cols[1].metric("MAE", f"{bundle['metrics']['mae']:.4g} {bundle['units']}")
                    metric_cols[2].metric("RMSE", f"{bundle['metrics']['rmse']:.4g} {bundle['units']}")
                    metric_cols[3].metric("Median baseline MAE", f"{bundle['metrics']['baseline_median_mae']:.4g} {bundle['units']}")
                    st.dataframe(bundle["comparisons"], hide_index=True, use_container_width=True)
                    st.caption(bundle["validation_method"])
                    if not bundle["metrics"]["beats_median_baseline"]:
                        st.warning("The model did not outperform the median baseline on its held-out scaffold test. Do not use it for prospective predictions.")
                    else:
                        st.info("The model outperformed the median baseline on this held-out split. Independent external validation is still required.")
                    st.markdown("#### Predict a new molecular structure")
                    query_smiles = st.text_input("Query SMILES or InChI", key="mt_property_query_structure")
                    if st.button("Predict physical property", key="mt_property_predict") and query_smiles.strip():
                        prediction = predict_physical_property(bundle, query_smiles)
                        if prediction["valid"]:
                            st.metric("Predicted " + property_name, f"{prediction['predicted_value']:.5g} {prediction['units']}")
                            st.metric("Nearest training similarity", f"{prediction['nearest_training_similarity']:.3f}" if prediction["nearest_training_similarity"] is not None else "Unavailable")
                            st.metric("Tree prediction spread", f"{prediction['tree_prediction_spread']:.4g}" if prediction["tree_prediction_spread"] is not None else "Unavailable")
                            st.caption(prediction["applicability_note"])
                            st.warning(prediction["warning"])
                        else:
                            st.error(prediction["error"])
        except Exception as exc:
            st.error(f"Could not read the property dataset: {exc}")

    st.markdown('<div class="mt-section-label">METHODS & LIMITATIONS</div>', unsafe_allow_html=True)
    st.caption(
        "Morgan radius-2 fingerprints encode local atom environments. Tanimoto similarity is a structural "
        "similarity measure, not a biological-activity score. Butina clustering groups fingerprint neighbours. "
        "Bemis–Murcko scaffolds group ring/linker frameworks. Functional-group SMARTS are pattern screens, not "
        "complete chemical interpretation. Model performance is dataset-specific and must be externally validated."
    )

elif active_view == "Document Intelligence":
    st.markdown('<div class="mt-page-kicker">02 / SOURCE DOCUMENTS</div>', unsafe_allow_html=True)
    st.subheader("Scientific document intelligence")
    st.write(
        "Upload a research article, patent, supplementary document, or structured "
        "scientific file. Extraction is format-aware and preserves available source locations."
    )
    st.caption(
        "Supported: PDF, DOCX, TXT, Markdown, HTML, XML, RTF, CSV, TSV, XLSX, PPTX, JSON, "
        "ODT, ODS, ODP, ZIP archives, and PNG/JPG/TIFF/BMP/WEBP images. OCR uses the optional Tesseract engine."
    )
    st.caption(
        "Public web privacy: uploaded documents are processed on the hosting server. "
        "Results are held in your current browser session, not in a permanent researcher account or project database. "
        "Do not upload confidential, unpublished, or personal data."
    )

    ocr_status = _cached_ocr_status()
    available_ocr_languages = ocr_status.get("languages", [])
    if ocr_status.get("installed") and available_ocr_languages:
        st.info(
            f"OCR engine found: {ocr_status.get('version') or 'version not verified'} · "
            f"Available languages: {', '.join(available_ocr_languages[:12])}"
            + (f" (+{len(available_ocr_languages) - 12} more)" if len(available_ocr_languages) > 12 else "")
        )
    elif ocr_status.get("installed"):
        st.warning(
            "Tesseract was found, but no usable language data was detected. "
            "Rerun its installer and include English (eng) language data."
        )
    else:
        st.warning(
            "Scanned-page OCR is not available yet. Native PDF text extraction still works. "
            "To enable OCR, run INSTALL_TESSERACT_OCR.cmd from the MoleculeTrace folder."
        )

    if available_ocr_languages:
        default_ocr_languages = (
            ["eng"] if "eng" in available_ocr_languages else [available_ocr_languages[0]]
        )
        selected_ocr_languages = st.multiselect(
            "OCR languages (for scanned pages)",
            options=available_ocr_languages,
            default=default_ocr_languages,
            help="Select one or more installed Tesseract languages. Multiple selections are combined for OCR.",
        )
        ocr_languages = "+".join(selected_ocr_languages) if selected_ocr_languages else default_ocr_languages[0]
    else:
        ocr_languages = "eng"
        st.caption("OCR language selection will become available after Tesseract and its language data are installed.")

    uploaded = st.file_uploader(
        "Upload a scientific document",
        type=SUPPORTED_EXTENSIONS,
        key="scientific_document_v082",
    )

    if uploaded is not None:
        try:
            data = uploaded.getvalue()
            document_digest = hashlib.sha256(data).hexdigest()[:12]
            if st.session_state.get("moleculetrace_document_report_source_v096") != document_digest:
                st.session_state.pop("moleculetrace_document_report_v096", None)
                st.session_state["moleculetrace_document_report_source_v096"] = document_digest
            with st.spinner("Reading the document and identifying candidate procedures..."):
                segments, procedures, restored_session, restored_summary = _process_uploaded_document(
                    data, uploaded.name, ocr_languages, 300
                )

            full_text = "\n\n".join(
                f"[{segment.get('location') or ('Page ' + str(segment.get('page')))}]\n"
                f"{segment.get('text', '')}"
                for segment in segments
                if segment.get("text", "").strip()
            )

            modes = Counter(
                segment.get("extraction_mode", "unknown") for segment in segments
            )
            page_numbers = sorted({
                segment.get("page")
                for segment in segments
                if segment.get("page") is not None
            })
            ocr_segments = [
                segment for segment in segments
                if segment.get("extraction_mode") == "ocr"
            ]
            two_column_segments = [
                segment for segment in segments
                if segment.get("reading_order_method") == "two_column_left_to_right"
            ]
            ingestion_warnings = []
            for segment in segments:
                for warning in segment.get("warnings", []):
                    ingestion_warnings.append({
                        "location": segment.get("location"),
                        "warning": warning,
                    })

            if restored_session and restored_summary:
                saved_modes = restored_summary.get("extraction_modes")
                if isinstance(saved_modes, dict):
                    modes = Counter(saved_modes)
                saved_warnings = restored_summary.get("ingestion_warnings")
                if isinstance(saved_warnings, list):
                    ingestion_warnings = saved_warnings

            st.success(f"Document loaded: {uploaded.name}")
            if restored_session:
                st.info(
                    "Previous MoleculeTrace session restored. Saved candidate records and manual review edits "
                    "have been retained. Keep the original publication available for independent source verification."
                )
            displayed_characters = (
                restored_summary.get("characters_extracted", len(full_text))
                if restored_session else len(full_text)
            )
            displayed_segments = (
                restored_summary.get("segments", len(segments))
                if restored_session else len(segments)
            )
            displayed_pages = (
                restored_summary.get("pdf_pages", len(page_numbers))
                if restored_session else (len(page_numbers) if page_numbers else "—")
            )
            displayed_ocr = (
                restored_summary.get("ocr_segments", len(ocr_segments))
                if restored_session else len(ocr_segments)
            )
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Characters extracted", f"{displayed_characters:,}")
            m2.metric("Text segments", displayed_segments)
            m3.metric("PDF pages", displayed_pages)
            m4.metric("OCR segments", displayed_ocr)
            m5.metric(
                "Two-column pages",
                restored_summary.get("two_column_pages", len(two_column_segments))
                if restored_session else len(two_column_segments),
            )
            if two_column_segments:
                st.info(
                    f"Two-column reading order was reconstructed on {len(two_column_segments)} page(s). "
                    "The original native extraction is retained separately in the session export."
                )

            if not full_text.strip():
                st.error(
                    "No readable text was extracted. This may be an image-only document, "
                    "an unsupported encoding, or a damaged file."
                )

            if ingestion_warnings:
                with st.expander(
                    f"Extraction diagnostics · {len(ingestion_warnings)} warning(s)",
                    expanded=True,
                ):
                    for warning in ingestion_warnings:
                        st.warning(
                            f"{warning['location'] or 'Document'}: {warning['warning']}"
                        )
            else:
                st.caption(
                    "No ingestion warnings were reported. This does not guarantee "
                    "that every table, image, or chemical diagram was interpreted."
                )

            with st.expander("Show full extracted document text"):
                st.text_area(
                    "Extracted text with source markers",
                    full_text,
                    height=400,
                )

            export_result = {
                "file_name": uploaded.name,
                "prototype_version": APP_VERSION,
                "export_type": "moleculetrace_session",
                "schema_version": SESSION_SCHEMA_VERSION,
                "extraction_engine_version": ENGINE_VERSION,
                "notice": (
                    "Rule-based candidate extraction with source-linked evidence. "
                    "Candidate scores are heuristic ranking signals, not accuracy "
                    "probabilities. Verify all values against the original source."
                ),
                "document_summary": {
                    "characters_extracted": len(full_text),
                    "segments": len(segments),
                    "pdf_pages": len(page_numbers),
                    "ocr_segments": len(ocr_segments),
                    "two_column_pages": len(two_column_segments),
                    "reading_order_methods": dict(Counter(
                        segment.get("reading_order_method", "not_applicable")
                        for segment in segments if segment.get("page") is not None
                    )),
                    "extraction_modes": dict(modes),
                    "ingestion_warnings": ingestion_warnings,
                },
                "segments": segments,
                "candidate_procedures": procedures,
            }
            st.session_state["moleculetrace_document_report_v096"] = {
                "file_name": uploaded.name,
                "document_summary": export_result["document_summary"],
                "candidate_procedures": procedures,
                "full_text": full_text,
                "export_result": export_result,
            }
            st.success(
                "Document review is ready. Open Reports & Export to prepare and download the report files."
            )

        except Exception as exc:
            st.error(f"Document processing error: {exc}")
            with st.expander("Technical details for troubleshooting"):
                st.exception(exc)



elif active_view == "Reports & Export":
    st.markdown('<div class="mt-page-kicker">04 / RESEARCH OUTPUTS</div>', unsafe_allow_html=True)
    st.subheader("Reports and export centre")
    st.write(
        "Download document-review outputs created during this browser session. "
        "Reports retain the uploaded source name and available source locations."
    )
    st.info(
        "Document reports contain rule-based candidates and source-linked evidence. "
        "Verify every quotation and interpretation against the original file before sharing or citing the report."
    )
    document_report = st.session_state.get("moleculetrace_document_report_v096")
    if not document_report:
        st.info("No document report is available yet. Upload and review a file in Document Intelligence first.")
    else:
        st.caption(f"Source document: {document_report['file_name']}")
        pending_review_count = sum(
            procedure.get("review_status", "pending_human_review") != "verified_against_source"
            for procedure in document_report["candidate_procedures"]
        )
        if pending_review_count:
            st.warning(
                f"{pending_review_count} candidate procedure(s) are not marked as verified against the original source. "
                "Their review status will remain visible in the exported report."
            )
        summary = document_report["document_summary"]
        summary_columns = st.columns(4)
        summary_columns[0].metric("Extracted segments", summary.get("segments", 0))
        summary_columns[1].metric("PDF pages", summary.get("pdf_pages", 0))
        summary_columns[2].metric("OCR segments", summary.get("ocr_segments", 0))
        summary_columns[3].metric("Candidate procedures", len(document_report["candidate_procedures"]))
        with st.expander("PDF report settings", expanded=False):
            report_col1, report_col2 = st.columns(2)
            with report_col1:
                report_mode = st.selectbox(
                    "Report detail", ["Comprehensive", "Summary"], index=0, key="mt_report_mode_v096",
                    help="Comprehensive includes the full candidate procedure text. Summary is shorter.",
                )
                include_evidence = st.checkbox(
                    "Include evidence quotations and source locations", value=True, key="mt_report_evidence_v096"
                )
                include_characterization = st.checkbox(
                    "Include product characterization", value=True, key="mt_report_characterization_v096"
                )
            with report_col2:
                include_chemical_mentions = st.checkbox(
                    "Include recognized chemical mentions", value=True, key="mt_report_chemicals_v096"
                )
                include_related_context = st.checkbox(
                    "Include related general-methods context", value=True, key="mt_report_context_v096"
                )
                include_full_text = st.checkbox(
                    "Append all extracted document text", value=False, key="mt_report_fulltext_v096"
                )
        if build_pdf_report is not None:
            try:
                document_pdf = build_pdf_report(
                    file_name=document_report["file_name"], prototype_version=APP_VERSION,
                    extraction_engine_version=ENGINE_VERSION, document_summary=summary,
                    candidate_procedures=document_report["candidate_procedures"],
                    full_text=document_report["full_text"], report_mode=report_mode,
                    include_evidence=include_evidence, include_characterization=include_characterization,
                    include_related_context=include_related_context,
                    include_chemical_mentions=include_chemical_mentions, include_full_text=include_full_text,
                )
                st.download_button(
                    "Download document report (PDF)", data=document_pdf,
                    file_name=f"{Path(document_report['file_name']).stem}_MoleculeTrace_report.pdf",
                    mime="application/pdf", use_container_width=True, key="mt_export_document_pdf_v096",
                )
                if build_evidence_csv is not None:
                    evidence_csv = build_evidence_csv(document_report["candidate_procedures"])
                    st.download_button(
                        "Download source-linked evidence register (CSV)", data=evidence_csv,
                        file_name=f"{Path(document_report['file_name']).stem}_MoleculeTrace_evidence.csv",
                        mime="text/csv", use_container_width=True, key="mt_export_document_csv_v096",
                    )
            except Exception as report_exc:
                st.error(f"Document report generation failed: {report_exc}")
        else:
            st.warning("PDF reporting is unavailable in this environment. Install ReportLab to enable PDF exports.")
        st.download_button(
            "Download complete document review session (JSON)",
            data=json.dumps(document_report["export_result"], indent=2, ensure_ascii=False),
            file_name=f"{Path(document_report['file_name']).stem}_moleculetrace_session.json",
            mime="application/json", use_container_width=True, key="mt_export_document_json_v096",
        )

elif active_view == "About & Methods":
    st.markdown('<div class="mt-page-kicker">05 / PROJECT SCOPE & METHODS</div>', unsafe_allow_html=True)
    st.subheader("About MoleculeTrace")
    st.write(
        "MoleculeTrace is a research workbench for examining molecular structures and extracting "
        "experimental information from scientific documents. It keeps source material and review status visible."
    )
    st.write(
        "The application is designed for individual research sessions. It does not require an account, "
        "and it does not replace laboratory records, published evidence, specialist judgement, or independent review."
    )
    st.markdown("### The workbench")
    capability_columns = st.columns(2, gap="large")
    with capability_columns[0]:
        with st.container(border=True):
            st.markdown("#### Molecular analysis")
            st.write(
                "Enter a SMILES string and use RDKit to check whether the structure can be parsed. "
                "The analyser returns molecular identifiers, selected physicochemical descriptors, and a 2D depiction."
            )
    with capability_columns[1]:
        with st.container(border=True):
            st.markdown("#### Scientific document intelligence")
            st.write(
                "Upload a paper, patent, or supporting file. MoleculeTrace identifies candidate procedures "
                "and experimental details, then retains quotations and source locations where available."
            )
    st.divider()
    st.markdown("### A typical research session")
    workflow_columns = st.columns(3, gap="medium")
    workflow_steps = [
        ("01", "Prepare", "Choose a molecular structure or source document."),
        ("02", "Inspect", "Review the parsed structure or extracted information against the original input."),
        ("03", "Record", "Download the report and keep the source material with your research records."),
    ]
    for column, (number, title, description) in zip(workflow_columns, workflow_steps):
        with column:
            with st.container(border=True):
                st.markdown(f"**{number} · {title}**")
                st.write(description)
    st.divider()
    st.markdown("### Scientific interpretation")
    st.info(
        "MoleculeTrace reports calculated descriptors and extraction candidates. Document extraction uses "
        "deterministic, rule-based patterns. It proposes candidates and source-linked matches, but it does not "
        "independently verify the scientific meaning of each claim. These outputs are not interchangeable with "
        "experimental observations. Every extracted procedure must be checked against its source."
    )
    st.markdown("### Known boundaries")
    with st.expander("Chemical structures and descriptors"):
        st.write(
            "RDKit parsing and canonicalization do not provide complete salt, tautomer, protonation-state, "
            "or stereochemical standardization. QED is a heuristic drug-likeness measure. It is not a prediction "
            "of efficacy or safety."
        )
    with st.expander("Scientific documents and extraction"):
        st.write(
            "Extraction identifies candidates and can miss or misread complex tables, reaction schemes, chemical "
            "drawings, spectra, plots, handwriting, and malformed files. OCR for scanned pages requires Tesseract "
            "and the relevant language data. Every extracted value should be checked against the original document."
        )
    with st.expander("Sessions, storage, and privacy"):
        st.write(
            "The public app does not provide researcher accounts or a permanent project archive. Uploaded files "
            "are processed on the hosting server, and working results remain in the active session. Session data "
            "may be lost when the session ends or the app restarts. Use the local installation for confidential "
            "or unpublished material."
        )
    st.divider()
    st.caption(f"MoleculeTrace v{APP_VERSION} · Extraction engine {ENGINE_VERSION}")
