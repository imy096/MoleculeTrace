from __future__ import annotations

import base64
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path

import streamlit as st

from engine.chemistry.molecular_tools import analyze_smiles, draw_molecule, draw_molecule_highlighted
from engine.chemistry.research_validation import audit_research_dataset
from engine.chemistry.toxicity import (
    alert_template_csv,
    csv_headers,
    dataset_template_csv,
    evaluate_external_dataset,
    external_validation_csv,
    evaluate_smarts_alerts,
    parse_alert_csv,
    parse_csv_bytes,
    predict_batch,
    predict_smiles,
    prediction_results_csv,
    prepared_dataset_csv,
    prepare_binary_dataset,
    toxicity_evidence_csv,
    toxicity_evidence_from_segments,
    train_toxicity_model,
)
from engine.chemistry.model_project import create_model_project, read_model_project
from engine.chemistry.regression_project import create_regression_project, read_regression_project
from engine.chemistry.toxicity_regression import (
    REGRESSION_AUTO_MODEL,
    REGRESSION_MODEL_NAMES,
    evaluate_external_regression_dataset,
    predict_regression,
    prepare_regression_dataset,
    regression_prediction_csv,
    train_regression_model,
)
from engine.extraction.document_loader import (
    SUPPORTED_EXTENSIONS,
    get_ocr_status,
    load_document,
)
from engine.session import (
    SESSION_SCHEMA_VERSION,
    backfill_missing_structured_experiments,
    clear_model_dependent_session_results,
    refresh_structured_experiments_if_older,
    restore_session_export,
)
from engine.extraction.procedure_extractor import (
    ENGINE_VERSION,
    extract_procedures,
)

# PDF reporting is optional at import time so the rest of the application can
# still open if ReportLab has not yet been installed in an existing environment.
try:
    from engine.reports import build_evidence_csv, build_external_validation_pdf_report, build_pdf_report, build_toxicity_pdf_report
    PDF_REPORT_IMPORT_ERROR = None
except Exception as _pdf_import_exc:  # pragma: no cover - depends on local installation
    build_evidence_csv = None
    build_pdf_report = None
    build_toxicity_pdf_report = None
    build_external_validation_pdf_report = None
    PDF_REPORT_IMPORT_ERROR = str(_pdf_import_exc)

APP_VERSION = "0.9.11"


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
    ("Document Intelligence", "Document Intelligence", "document_intelligence.png"),
    ("Toxicity Prediction", "Toxicity Prediction", "toxicity_prediction.png"),
    ("Model Evaluation", "Model Evaluation", "model_evaluation.png"),
    ("Datasets", "Datasets", "datasets.png"),
    ("Reports & Export", "Reports & Export", "reports_export.png"),
    ("About & Methods", "About & Methods", "about_methods.png"),
]
NAV_MAP = {label: view for label, view, _icon in NAV_ITEMS}

def _set_active_nav(label: str) -> None:
    st.session_state["mt_active_nav_v096"] = label

def _set_active_workspace(destination: str) -> None:
    destination_to_nav = {
        "Molecular Analysis": "Molecular Analysis",
        "Document Intelligence": "Document Intelligence",
        "Toxicity Prediction": "Toxicity Prediction",
        "Model Evaluation": "Model Evaluation",
        "Datasets": "Datasets",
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
    .st-key-mt-topnav-toxicity button,
    .st-key-mt-topnav-literature button,
    .st-key-mt-topnav-evaluate button {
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
    .st-key-mt-topnav-toxicity button:hover,
    .st-key-mt-topnav-literature button:hover,
    .st-key-mt-topnav-evaluate button:hover {
        background: #f3eee5 !important;
        border-color: #e3d5c4 !important;
        color: #173b5d !important;
        transform: none !important;
        box-shadow: none !important;
    }
    .st-key-mt-topnav-analyze button[kind="primary"],
    .st-key-mt-topnav-toxicity button[kind="primary"],
    .st-key-mt-topnav-literature button[kind="primary"],
    .st-key-mt-topnav-evaluate button[kind="primary"] {
        background: #f8eadb !important;
        border: 1px solid #e6c8ad !important;
        color: #173b5d !important;
        box-shadow: none !important;
        font-weight: 650 !important;
    }
    .st-key-mt-topnav-analyze button span[class*="material-symbols"],
    .st-key-mt-topnav-toxicity button span[class*="material-symbols"],
    .st-key-mt-topnav-literature button span[class*="material-symbols"],
    .st-key-mt-topnav-evaluate button span[class*="material-symbols"] {
        font-size: 1rem !important;
        color: #6a8290 !important;
    }
    .st-key-mt-topnav-analyze button[kind="primary"] span[class*="material-symbols"],
    .st-key-mt-topnav-toxicity button[kind="primary"] span[class*="material-symbols"],
    .st-key-mt-topnav-literature button[kind="primary"] span[class*="material-symbols"],
    .st-key-mt-topnav-evaluate button[kind="primary"] span[class*="material-symbols"] {
        color: #d76b35 !important;
    }
    @media (max-width: 1050px) {
        .st-key-mt-topnav-analyze button,
        .st-key-mt-topnav-toxicity button,
        .st-key-mt-topnav-literature button,
        .st-key-mt-topnav-evaluate button {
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
            st.button(
                nav_label,
                key=f"mt_sidebar_nav_v095_{icon_filename.replace('.png', '')}",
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

header_cols = st.columns([0.82, 2.35, 1, 1, 1, 1], gap="small")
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
        header_cols[3], "Toxicity", "Toxicity Prediction", "mt_top_nav_toxicity_v096",
        "mt-topnav-toxicity", ":material/biotech:", {"Toxicity Prediction"}
    ),
    (
        header_cols[4], "Literature", "Document Intelligence", "mt_top_nav_literature_v096",
        "mt-topnav-literature", ":material/menu_book:", {"Document Intelligence"}
    ),
    (
        header_cols[5], "Evaluate", "Model Evaluation", "mt_top_nav_evaluate_v096",
        "mt-topnav-evaluate", ":material/analytics:", {"Model Evaluation"}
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
        "A practical starting point for molecular analysis, scientific documents, datasets, and model assessment.",
    ),
    "Molecular Analyzer": (
        "Molecular Analysis",
        "Inspect structures, calculate RDKit descriptors, and retain traceable molecular identifiers.",
    ),
    "Document Intelligence": (
        "Literature & Document Intelligence",
        "Extract experimental procedures and source-linked evidence from scientific documents.",
    ),
    "Toxicity Prediction": (
        "Toxicity Prediction",
        "Apply a researcher-trained, endpoint-specific model to single compounds or batches.",
    ),
    "Model Evaluation": (
        "Model Evaluation",
        "Examine held-out performance, calibration diagnostics, and independent validation results.",
    ),
    "Datasets": (
        "Datasets & Curation",
        "Prepare labelled experimental data and train a model for one clearly defined endpoint.",
    ),
    "Reports & Export": (
        "Reports & Export",
        "Collect document evidence, model evaluations, predictions, and research-ready files.",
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
        ("Document intelligence", "Extract candidate procedures and source-linked evidence from papers, patents, and supporting files.", "Document Intelligence", "mt_workspace_open_documents"),
        ("Datasets", "Prepare endpoint-labelled compounds and train a model from your own experimental data.", "Datasets", "mt_workspace_open_datasets"),
        ("Toxicity prediction", "Use a model trained in this session for single-compound or batch screening.", "Toxicity Prediction", "mt_workspace_open_toxicity"),
        ("Model evaluation", "Review held-out metrics and test a trained model on an independent dataset.", "Model Evaluation", "mt_workspace_open_evaluation"),
        ("Reports and export", "Prepare PDF reports and download structured evidence and model results.", "Reports & Export", "mt_workspace_open_reports"),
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
                        st.markdown(
                            '<div class="mt-evidence-note"><strong>Toxicity Prediction</strong><br>'
                            'A toxicity result is shown only after a researcher trains an endpoint-specific '
                            'model from labelled experimental data. Descriptor values alone do not establish safety.</div>',
                            unsafe_allow_html=True,
                        )
                        if st.session_state.get("moleculetrace_toxicity_model_v090"):
                            st.caption("A trained endpoint-specific model is available in this session. Open Toxicity Prediction to evaluate the selected compound.")
                        else:
                            st.caption("No endpoint-specific model is currently trained in this session.")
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
    if st.session_state.get("moleculetrace_toxicity_model_v090"):
        st.info(
            "An endpoint-specific toxicity model is available in this local session. "
            "Open Toxicity Prediction to run a prediction with its stated endpoint and limitations."
        )
    else:
        st.caption(
            "No endpoint-specific toxicity model is trained in this session. "
            "Train one from a curated experimental dataset before interpreting toxicity predictions."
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

            toxicity_candidates = toxicity_evidence_from_segments(segments)
            st.divider()
            st.subheader("Candidate toxicity endpoint evidence")
            st.caption(
                "Rule-based literature screening for endpoint terms and toxicity-related keywords. "
                "Values are only same-sentence candidates. Compound identity, assay context, "
                "units, endpoint meaning and biological interpretation are not resolved automatically."
            )
            if toxicity_candidates:
                st.success(f"Found {len(toxicity_candidates)} candidate evidence item(s). Review each quotation in the original source.")
                st.dataframe(
                    [
                        {
                            "Type": item["evidence_type"],
                            "Endpoint / term": item["endpoint"],
                            "Candidate value / unit": item.get("candidate_value_and_unit") or "—",
                            "Source": item["source_location"],
                            "Quotation": item["quote"],
                        }
                        for item in toxicity_candidates
                    ],
                    hide_index=True,
                    use_container_width=True,
                )
                st.download_button(
                    "⬇️ Download toxicity evidence register (CSV)",
                    data=toxicity_evidence_csv(toxicity_candidates),
                    file_name=f"{Path(uploaded.name).stem}_toxicity_evidence.csv",
                    mime="text/csv",
                    key=f"tox_evidence_csv_{document_digest}",
                )
                with st.expander("Inspect exact source quotations"):
                    for index, item in enumerate(toxicity_candidates, start=1):
                        st.markdown(
                            f"**{index}. {item['endpoint']}** · {item['source_location']}"
                        )
                        st.write(f"“{item['quote']}”")
                        if item.get("candidate_value_and_unit"):
                            st.caption(
                                "Candidate value/unit (same sentence only): "
                                + item["candidate_value_and_unit"]
                            )
            else:
                st.info("No supported toxicity endpoint or toxicity-keyword pattern was detected in the extracted text.")

            with st.expander("Ingestion details"):
                st.write("**Extraction modes**")
                st.json(dict(modes))
                st.write("**Source locations**")
                st.write([s.get("location") for s in segments if s.get("location")])
                st.write("**PDF reading-order methods**")
                st.write({
                    s.get("location") or f"Page {s.get('page')}": s.get("reading_order_method", "not applicable")
                    for s in segments if s.get("page") is not None
                })

            st.divider()
            st.subheader("Candidate Experimental Procedures")

            if procedures:
                st.success(
                    f"{len(procedures)} candidate procedure(s) identified. "
                    "Human verification is required."
                )

                for procedure in procedures:
                    locations = procedure.get("source_locations") or []
                    if not locations:
                        locations = (
                            [f"PDF page {p}" for p in procedure.get("source_pages", [])]
                            or ["Document source"]
                        )
                    title = (
                        f"{procedure['heading']}  ·  "
                        f"{', '.join(locations[:3])}"
                    )
                    with st.expander(title, expanded=(len(procedures) == 1)):
                        st.caption(
                            "Detection method: "
                            + procedure.get("detection_method", "unknown").replace("_", " ")
                            + " · Human review required"
                        )
                        st.caption(
                            "MoleculeTrace does not display extraction-accuracy percentages. "
                            "Rule-based candidate signals are not scientific validation."
                        )

                        st.markdown("#### Extraction coverage")
                        st.caption(
                            "Coverage is measured only within this candidate procedure text. "
                            "A field not detected here may still appear elsewhere in the article, "
                            "tables or supplementary information."
                        )
                        visible_fields = [
                            field for field in procedure.get("field_status", [])
                            if field.get("field") != "solvent_or_reagent_mentions"
                        ]
                        cols = st.columns(3)
                        for index, field in enumerate(visible_fields):
                            with cols[index % 3]:
                                if field["status"] == "detected":
                                    st.success(
                                        f"{field['label']} · {field['evidence_count']}"
                                    )
                                else:
                                    st.warning(f"{field['label']}: not detected in candidate procedure text")

                        characterization_status = procedure.get(
                            "characterization_field_status", []
                        )
                        detected_characterization = [
                            field for field in characterization_status
                            if field["status"] == "detected"
                        ]
                        if detected_characterization:
                            st.markdown("#### Product characterization coverage")
                            st.caption(
                                "These findings come from characterization text and are "
                                "kept separate from operational reaction conditions."
                            )
                            char_cols = st.columns(3)
                            for index, field in enumerate(detected_characterization):
                                with char_cols[index % 3]:
                                    st.info(
                                        f"{field['label']} · {field['evidence_count']}"
                                    )

                        chemical_entities = procedure.get("chemical_entities", [])
                        if chemical_entities:
                            st.markdown("#### Recognized chemical mentions")
                            st.dataframe(
                                chemical_entities,
                                hide_index=True,
                                use_container_width=True,
                            )
                            st.caption(
                                "Names are resolved only where an explicit alias is "
                                "configured. Contextual roles are tentative, not verified identities."
                            )
                        else:
                            st.caption(
                                "No mentions matched the configured chemical-alias dictionary. "
                                "This does not mean the procedure contains no chemicals. "
                                "unlisted names and formulas are not resolved automatically."
                            )

                        structured_value = procedure.get("structured_experiment")
                        structured = structured_value if isinstance(structured_value, dict) else {}
                        if structured:
                            st.markdown("#### Structured experimental information")
                            st.caption(
                                "Source-linked candidate relationships. These are extraction results, "
                                "not verified experimental facts. Check each value against the original publication."
                            )

                            components = structured.get("reagents_and_components", [])
                            if components:
                                st.markdown("**Reagents and components**")
                                for index, component in enumerate(components, start=1):
                                    mention = component.get("mention") or "Unlabelled chemical mention"
                                    canonical = component.get("canonical_name") or mention
                                    role = component.get("contextual_role") or "Role not resolved"
                                    amounts = component.get("quantities") or []
                                    amount_text = ", ".join(
                                        f"{amount.get('value')} {amount.get('unit')}"
                                        for amount in amounts
                                    ) or "No quantity explicitly linked"
                                    location = component.get("source_location") or component.get("source_page") or "Source location unavailable"
                                    st.markdown(f"**{index}. {mention}** — {canonical}")
                                    st.caption(f"Contextual role: {role} · Amounts / equivalents: {amount_text} · Source: {location}")
                                    _show_source_quote(f"Source evidence — {mention}", component, "evidence_quote")

                            light = structured.get("light_conditions")
                            if light:
                                st.markdown("**Irradiation condition**")
                                st.write(
                                    f"Operation: {light.get('operation', 'not specified')} · "
                                    f"Power: {light.get('power_w', 'not specified')} W · "
                                    f"Source: {light.get('source', 'not specified')}"
                                )
                                st.caption(f"Source: {light.get('source_location') or light.get('source_page') or 'location unavailable'}")
                                _show_source_quote("Source evidence — irradiation", light)

                            sequence = structured.get("reaction_sequence") or []
                            if sequence:
                                st.markdown("**Atmosphere and gas-handling sequence**")
                                st.caption(
                                    "Events are shown in source order. MoleculeTrace does not infer the final reaction atmosphere from these events."
                                )
                                event_labels = {
                                    "initial_atmosphere": "Initial atmosphere / condition",
                                    "vessel_sealed": "Vessel sealed",
                                    "gas_exchange": "Vacuum / gas-exchange operation",
                                }
                                for index, event in enumerate(sequence, start=1):
                                    event_name = event_labels.get(event.get("event"), event.get("event", "Event"))
                                    matched = event.get("matched_text") or "Event text unavailable"
                                    st.markdown(f"**{index}. {event_name}:** {matched}")
                                    _show_source_quote(f"Source evidence — sequence step {index}", event)
                                st.info("Final atmosphere: not inferred. Verify the complete gas-handling procedure in the source.")

                            purification = structured.get("purification") or []
                            if purification:
                                st.markdown("**Purification / eluent**")
                                for index, item in enumerate(purification, start=1):
                                    method = item.get("method") or "Purification method not resolved"
                                    eluent = item.get("eluent_text") or "Eluent not specified"
                                    ratio = item.get("ratio")
                                    ratio_text = f" · Source-reported ratio: {':'.join(map(str, ratio))}" if ratio else ""
                                    components_text = ", ".join(item.get("eluent_components") or [])
                                    st.markdown(f"**{index}. {method}** — {eluent}{ratio_text}")
                                    if components_text:
                                        st.caption(f"Eluent components (source order): {components_text}")
                                    _show_source_quote(f"Source evidence — purification {index}", item)

                            workups = structured.get("workup_operations") or []
                            if workups:
                                st.markdown("**Work-up operations**")
                                for index, item in enumerate(workups, start=1):
                                    st.markdown(f"**{index}.** {item.get('operation') or 'Work-up operation not resolved'}")
                                    _show_source_quote(f"Source evidence — work-up {index}", item)

                            unlinked = structured.get("unlinked_quantities") or []
                            if unlinked:
                                st.markdown("**Unlinked quantities — intentionally not assigned**")
                                for index, item in enumerate(unlinked, start=1):
                                    st.markdown(f"**{index}. {item.get('matched_text', 'Quantity')}** · {item.get('source_location') or item.get('source_page') or 'Source location unavailable'}")
                                    _show_source_quote(f"Source evidence — unlinked quantity {index}", item)

                            if not any((components, light, sequence, purification, workups, unlinked)):
                                st.info("No structured experimental relationships were detected in this candidate procedure.")
                        elif isinstance(structured_value, dict):
                            st.info("No structured experimental relationships were detected in this candidate procedure.")
                        else:
                            st.info("This saved session does not contain structured experimental information. Re-upload the original document to run the current extraction engine.")

                        st.markdown("#### Human review and corrections")
                        st.caption(
                            "Edits are saved separately from the original machine extraction. "
                            "Source quotations and automated evidence remain unchanged."
                        )
                        procedure_key = procedure["procedure_id"]
                        original_procedure_text = procedure.get("procedure_text", "")
                        edited_procedure_text = st.text_area(
                            "Review/edit procedure text",
                            value=procedure.get("reviewed_procedure_text") or original_procedure_text,
                            height=230,
                            key=f"reviewed_procedure_{document_digest}_{procedure_key}",
                        )
                        if edited_procedure_text != original_procedure_text:
                            procedure["reviewed_procedure_text"] = edited_procedure_text
                        else:
                            procedure.pop("reviewed_procedure_text", None)

                        characterization = procedure.get("characterization_text", "")
                        if characterization:
                            st.markdown("#### Product characterization text")
                            edited_characterization = st.text_area(
                                "Review/edit characterization and reported product data",
                                value=procedure.get("reviewed_characterization_text") or characterization,
                                height=160,
                                key=f"reviewed_characterization_{document_digest}_{procedure_key}",
                            )
                            if edited_characterization != characterization:
                                procedure["reviewed_characterization_text"] = edited_characterization
                            else:
                                procedure.pop("reviewed_characterization_text", None)

                        review_status_options = [
                            "pending_human_review",
                            "verified_against_source",
                            "needs_correction",
                        ]
                        review_status_labels = {
                            "pending_human_review": "Pending human review",
                            "verified_against_source": "Verified against original source by reviewer",
                            "needs_correction": "Needs correction",
                        }
                        current_review_status = procedure.get("review_status", "pending_human_review")
                        if current_review_status not in review_status_options:
                            current_review_status = "pending_human_review"
                        procedure["review_status"] = st.selectbox(
                            "Review status",
                            options=review_status_options,
                            index=review_status_options.index(current_review_status),
                            format_func=lambda value: review_status_labels[value],
                            key=f"review_status_{document_digest}_{procedure_key}",
                        )
                        review_notes = st.text_area(
                            "Reviewer notes (optional)",
                            value=procedure.get("review_notes", ""),
                            height=80,
                            key=f"review_notes_{document_digest}_{procedure_key}",
                        )
                        if review_notes.strip():
                            procedure["review_notes"] = review_notes
                        else:
                            procedure.pop("review_notes", None)

                        related_context = procedure.get("related_document_context", [])
                        if related_context:
                            st.markdown("#### Related document-level methods")
                            st.caption(
                                "These mentions come from a labelled general-information/general-methods section. "
                                "They retain their own source locations and are not confirmed conditions for this specific procedure."
                            )
                            for item in related_context:
                                with st.expander(
                                    f"{item['field']} · {item['matched_text']} · "
                                    f"{item.get('source_location') or 'document context'}"
                                ):
                                    st.write(item["quote"])
                                    st.caption(
                                        f"Context type: {item.get('source_section')} | "
                                        f"Page: {item.get('source_page') or 'not available'}"
                                    )

                        st.markdown("#### Evidence excerpts")
                        evidence = procedure.get("evidence", [])
                        if evidence:
                            for item in evidence:
                                label = (
                                    f"{item['field']} · {item['matched_text']} · "
                                    f"{item.get('source_location') or item.get('source_page') or 'source'}"
                                )
                                with st.expander(label):
                                    st.write(item["quote"])
                                    st.caption(
                                        f"Section: {item.get('source_section', 'unknown')} | "
                                        f"Page: {item.get('source_page') or 'not available'} | "
                                        f"Location: {item.get('source_location') or 'not available'}"
                                    )
                        else:
                            st.caption("No field-level evidence was detected.")

                        if procedure.get("warnings"):
                            for warning in procedure["warnings"]:
                                st.warning(warning)

            else:
                st.warning(
                    "No candidate procedure was detected by the current rules. "
                    "This does not prove that the document contains no experimental procedure."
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
                "toxicity_evidence_candidates": toxicity_candidates,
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
    st.markdown('<div class="mt-page-kicker">06 / RESEARCH OUTPUTS</div>', unsafe_allow_html=True)
    st.subheader("Reports and export centre")
    st.write(
        "Download the outputs created during this browser session. Document reports remain linked to the uploaded source, "
        "while model reports retain the endpoint and evaluation settings used to produce them."
    )
    st.info(
        "Document reports contain rule-based candidates and source-linked evidence. Verify every quotation and interpretation "
        "against the original file before sharing or citing the report."
    )
    document_report = st.session_state.get("moleculetrace_document_report_v096")
    model_bundle = st.session_state.get("moleculetrace_toxicity_model_v090")
    prepared_dataset = st.session_state.get("moleculetrace_toxicity_prepared_v090")
    regression_bundle = st.session_state.get("moleculetrace_toxicity_regression_model_v1")
    regression_prepared = st.session_state.get("moleculetrace_toxicity_regression_prepared_v1")
    external_result = st.session_state.get("moleculetrace_external_validation_result_v091")
    single_result = st.session_state.get("moleculetrace_toxicity_last_prediction_v090")
    batch_results = st.session_state.get("moleculetrace_toxicity_batch_results_v090")
    has_output = False

    if document_report:
        has_output = True
        st.markdown("### Document intelligence")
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
                    "Report detail",
                    ["Comprehensive", "Summary"],
                    index=0,
                    key="mt_report_mode_v096",
                    help="Comprehensive includes the full candidate procedure text. Summary is shorter.",
                )
                include_evidence = st.checkbox(
                    "Include evidence quotations and source locations",
                    value=True,
                    key="mt_report_evidence_v096",
                )
                include_characterization = st.checkbox(
                    "Include product characterization",
                    value=True,
                    key="mt_report_characterization_v096",
                )
            with report_col2:
                include_chemical_mentions = st.checkbox(
                    "Include recognized chemical mentions",
                    value=True,
                    key="mt_report_chemicals_v096",
                )
                include_related_context = st.checkbox(
                    "Include related general-methods context",
                    value=True,
                    key="mt_report_context_v096",
                )
                include_full_text = st.checkbox(
                    "Append all extracted document text",
                    value=False,
                    key="mt_report_fulltext_v096",
                )
        if build_pdf_report is not None:
            try:
                document_pdf = build_pdf_report(
                    file_name=document_report["file_name"],
                    prototype_version=APP_VERSION,
                    extraction_engine_version=ENGINE_VERSION,
                    document_summary=summary,
                    candidate_procedures=document_report["candidate_procedures"],
                    full_text=document_report["full_text"],
                    report_mode=report_mode,
                    include_evidence=include_evidence,
                    include_characterization=include_characterization,
                    include_related_context=include_related_context,
                    include_chemical_mentions=include_chemical_mentions,
                    include_full_text=include_full_text,
                )
                st.download_button(
                    "Download document report (PDF)",
                    data=document_pdf,
                    file_name=f"{Path(document_report['file_name']).stem}_MoleculeTrace_report.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    key="mt_export_document_pdf_v096",
                )
                if build_evidence_csv is not None:
                    evidence_csv = build_evidence_csv(document_report["candidate_procedures"])
                    st.download_button(
                        "Download source-linked evidence register (CSV)",
                        data=evidence_csv,
                        file_name=f"{Path(document_report['file_name']).stem}_MoleculeTrace_evidence.csv",
                        mime="text/csv",
                        use_container_width=True,
                        key="mt_export_document_csv_v096",
                    )
            except Exception as report_exc:
                st.error(f"Document report generation failed: {report_exc}")
        else:
            st.warning(
                "PDF reporting is unavailable in this environment. Install ReportLab to enable PDF exports."
            )
        st.download_button(
            "Download complete document review session (JSON)",
            data=json.dumps(document_report["export_result"], indent=2, ensure_ascii=False),
            file_name=f"{Path(document_report['file_name']).stem}_moleculetrace_session.json",
            mime="application/json",
            use_container_width=True,
            key="mt_export_document_json_v096",
        )
    else:
        st.info("No document report is available yet. Upload and review a file in Document Intelligence first.")

    if model_bundle:
        has_output = True
        st.divider()
        st.markdown("### Toxicity model")
        st.caption(
            f"Endpoint: {model_bundle['endpoint_name']} · Model: {model_bundle['model_type']} · "
            f"Split: {model_bundle.get('split_grouping_method', model_bundle['split_strategy'])}"
        )
        report_payload = {
            key: model_bundle[key]
            for key in [
                "model_type", "endpoint_name", "endpoint_definition", "data_source",
                "model_parameters", "positive_label", "negative_label", "smiles_column", "label_column",
                "split_strategy", "split_grouping_method", "split_group_count",
                "train_split_groups", "calibration_split_groups", "test_split_groups",
                "test_size_requested", "calibration_size_requested", "calibration_size",
                "calibration_class_counts", "conformal_alpha", "conformal_thresholds", "conformal_metrics",
                "random_state", "metrics", "baseline_metrics", "feature_importance",
                "feature_method_note", "dataset_counts", "train_size", "test_size",
                "train_class_counts", "test_class_counts", "test_predictions",
            ]
        }
        model_col1, model_col2 = st.columns(2)
        with model_col1:
            st.download_button(
                "Download model evaluation data (JSON)",
                data=json.dumps(report_payload, indent=2, ensure_ascii=False),
                file_name="MoleculeTrace_model_evaluation.json",
                mime="application/json",
                use_container_width=True,
                key="mt_export_model_json_v096",
            )
        with model_col2:
            if build_toxicity_pdf_report is not None:
                try:
                    model_pdf = build_toxicity_pdf_report(model_bundle, application_version=APP_VERSION)
                    st.download_button(
                        "Download model evaluation report (PDF)",
                        data=model_pdf,
                        file_name="MoleculeTrace_model_evaluation.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key="mt_export_model_pdf_v096",
                    )
                except Exception as model_pdf_exc:
                    st.error(f"Model report generation failed: {model_pdf_exc}")
        if prepared_dataset:
            st.download_button(
                "Download curated endpoint dataset (CSV)",
                data=prepared_dataset_csv(prepared_dataset),
                file_name="MoleculeTrace_curated_endpoint_dataset.csv",
                mime="text/csv",
                use_container_width=True,
                key="mt_export_curated_dataset_v096",
            )
            try:
                project_bytes = create_model_project(
                    prepared_dataset,
                    model_bundle,
                    app_version=APP_VERSION,
                )
                st.download_button(
                    "Save reproducible model project (.mtproject)",
                    data=project_bytes,
                    file_name="MoleculeTrace_research_model_project.mtproject",
                    mime="application/zip",
                    use_container_width=True,
                    key="mt_export_model_project_v098",
                    help="Stores the curated CSV and training settings, not executable Python objects. Restore it from Datasets to retrain the model.",
                )
                st.caption(
                    "The project file supports reproducible retraining. It does not preserve a binary snapshot of the fitted estimator."
                )
            except Exception as project_export_exc:
                st.error(f"Model project export failed: {project_export_exc}")

    regression_report_bundle = st.session_state.get("moleculetrace_toxicity_regression_model_v1")
    regression_last_result = st.session_state.get("moleculetrace_toxicity_regression_last_prediction_v1")
    regression_report_prepared = st.session_state.get("moleculetrace_toxicity_regression_prepared_v1")
    if regression_report_bundle:
        has_output = True
        st.divider()
        st.markdown("### Quantitative endpoint regression")
        regression_report_payload = {
            key: regression_report_bundle.get(key)
            for key in [
                "model_type", "requested_model_type", "model_parameters", "model_selection",
                "endpoint_name", "endpoint_definition", "units", "data_source",
                "target_transform", "metric_scale", "split_strategy", "split_grouping_method", "split_group_count",
                "random_state", "conformal_alpha", "conformal_interval", "metrics", "metrics_original_scale",
                "baseline_metrics", "baseline_metrics_original_scale", "dataset_counts",
                "train_size", "calibration_size", "test_size", "test_predictions", "warning",
            ]
        }
        st.download_button(
            "Download quantitative regression evaluation (JSON)",
            data=json.dumps(regression_report_payload, indent=2, ensure_ascii=False),
            file_name="MoleculeTrace_quantitative_regression_evaluation.json",
            mime="application/json",
            key="download_regression_evaluation_json_v1",
        )
        if regression_report_prepared:
            try:
                regression_project_bytes = create_regression_project(
                    regression_report_prepared,
                    regression_report_bundle,
                    app_version=APP_VERSION,
                )
                st.download_button(
                    "Save reproducible quantitative model project (.mtregproject)",
                    data=regression_project_bytes,
                    file_name="MoleculeTrace_quantitative_model_project.mtregproject",
                    mime="application/zip",
                    key="download_regression_project_v1",
                    help="Stores curated numeric measurements and training settings, not executable Python objects. Restore it from Datasets to retrain.",
                )
            except Exception as regression_project_export_exc:
                st.error(f"Regression project export failed: {regression_project_export_exc}")
    if regression_last_result and regression_last_result.get("valid"):
        has_output = True
        st.download_button(
            "Download quantitative endpoint prediction (CSV)",
            data=regression_prediction_csv([regression_last_result]),
            file_name="MoleculeTrace_quantitative_prediction.csv",
            mime="text/csv",
            key="export_regression_prediction_csv_v1",
        )

    if single_result and single_result.get("valid"):
        has_output = True
        st.divider()
        st.markdown("### Single-compound prediction")
        st.download_button(
            "Download prediction record (CSV)",
            data=prediction_results_csv([single_result]),
            file_name="MoleculeTrace_single_prediction.csv",
            mime="text/csv",
            key="mt_export_single_prediction_v096",
        )

    if batch_results:
        has_output = True
        st.markdown("### Batch predictions")
        st.download_button(
            "Download batch prediction results (CSV)",
            data=prediction_results_csv(batch_results),
            file_name="MoleculeTrace_batch_predictions.csv",
            mime="text/csv",
            key="mt_export_batch_predictions_v096",
        )

    if external_result:
        has_output = True
        st.divider()
        st.markdown("### Independent external validation")
        external_columns = st.columns(3)
        with external_columns[0]:
            st.download_button(
                "External predictions (CSV)",
                data=external_validation_csv(external_result),
                file_name="MoleculeTrace_external_validation_predictions.csv",
                mime="text/csv",
                use_container_width=True,
                key="mt_export_external_csv_v096",
            )
        with external_columns[1]:
            st.download_button(
                "External report (JSON)",
                data=json.dumps(external_result, indent=2, ensure_ascii=False),
                file_name="MoleculeTrace_external_validation_report.json",
                mime="application/json",
                use_container_width=True,
                key="mt_export_external_json_v096",
            )
        with external_columns[2]:
            if build_external_validation_pdf_report is not None:
                try:
                    external_pdf = build_external_validation_pdf_report(external_result, application_version=APP_VERSION)
                    st.download_button(
                        "External report (PDF)",
                        data=external_pdf,
                        file_name="MoleculeTrace_external_validation_report.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key="mt_export_external_pdf_v096",
                    )
                except Exception as external_pdf_exc:
                    st.error(f"External report generation failed: {external_pdf_exc}")

    if not has_output:
        st.info(
            "No report files have been created in this session yet. Complete a document review or train a model, "
            "then return here to collect the available outputs."
        )

elif active_view in {"Toxicity Prediction", "Model Evaluation", "Datasets"}:
    if active_view == "Datasets":
        st.markdown('<div class="mt-page-kicker">03 / DATASETS & CURATION</div>', unsafe_allow_html=True)
        st.subheader("Prepare a labelled research dataset")
        st.write(
            "Start with one clearly defined experimental endpoint. Map the structure and label columns, "
            "record the source, and train a model using a documented evaluation split."
        )
        st.warning(
            "This is a research workflow, not a validated toxicology or regulatory assessment tool. "
            "MoleculeTrace does not ship with a trained toxicity model or fabricated labels. "
            "You must provide endpoint-specific experimental data and verify its provenance."
        )
        st.caption(
            "Public web privacy: uploaded datasets are processed on the hosting server and remain in the current session. "
            "Download reports before leaving. Do not upload confidential or unpublished datasets."
        )

        template_col1, template_col2 = st.columns(2)
        with template_col1:
            st.download_button(
                "⬇️ Download labelled dataset CSV template",
                data=dataset_template_csv(),
                file_name="MoleculeTrace_toxicity_dataset_template.csv",
                mime="text/csv",
            )
        with template_col2:
            st.download_button(
                "⬇️ Download SMARTS alert library template",
                data=alert_template_csv(),
                file_name="MoleculeTrace_SMARTS_alert_template.csv",
                mime="text/csv",
            )
        st.markdown(
            "**Public benchmark dataset:** [Download the curated Ames mutagenicity dataset from Zenodo (CC BY 4.0)](https://zenodo.org/records/18937797/files/ames_dataset.csv?download=1). "
            "This is a bacterial mutagenicity endpoint, not a universal toxicity label. The dataset record describes canonical SMILES and binary Ames labels, as well as an original train/validation/test subset. "
            "MoleculeTrace currently creates the split selected below and does not automatically reproduce that embedded subset."
        )

        st.divider()
        st.subheader("1. Prepare and train an endpoint-specific model")
        st.caption(
            "Required CSV fields: one SMILES column and one binary endpoint-label column. "
            "Use a single, clearly defined assay endpoint. Do not mix unrelated endpoints or assay systems. "
            "Continuous values such as IC50 must be curated and binarized using a scientifically justified "
            "threshold before this binary-classification workflow. RDKit canonicalization does not perform "
            "full salt, tautomer, protonation-state or stereochemical standardization. Harmonize these in the source data."
        )
        st.subheader("Restore a saved research model project")
        st.caption(
            "A .mtproject file contains the curated canonical dataset and explicit training settings. "
            "It contains no executable model object; restoring it validates the archive and retrains the model."
        )
        model_project_upload = st.file_uploader(
            "Open MoleculeTrace model project (.mtproject)",
            type=["mtproject"],
            key="model_project_restore_upload_v098",
        )
        if model_project_upload is not None:
            try:
                restored_project = read_model_project(model_project_upload.getvalue())
                restored_metadata = restored_project["metadata"]
                st.caption(
                    f"Project endpoint: {restored_project['training_config']['endpoint_name']} · "
                    f"Curated compounds: {restored_metadata['curated_compounds']} · "
                    f"Saved with MoleculeTrace {restored_metadata.get('application_version', 'unknown')}."
                )
                if st.button(
                    "Restore project and retrain model",
                    key="restore_model_project_v098",
                    use_container_width=True,
                ):
                    with st.spinner("Validating the saved project and reproducing its training run..."):
                        restored_bundle = train_toxicity_model(
                            restored_project["prepared_dataset"],
                            **restored_project["training_config"],
                        )
                    st.session_state["moleculetrace_toxicity_model_v090"] = restored_bundle
                    st.session_state["moleculetrace_toxicity_prepared_v090"] = restored_project["prepared_dataset"]
                    clear_model_dependent_session_results(st.session_state)
                    st.success(
                        f"Project restored and model retrained. Selected algorithm: {restored_bundle['model_type']}."
                    )
            except Exception as project_exc:
                st.error(f"Could not restore this model project: {project_exc}")

        st.divider()
        st.subheader("Train a new endpoint-specific model")
        toxicity_dataset_upload = st.file_uploader(
            "Upload labelled experimental compounds (CSV)",
            type=["csv"],
            key="toxicity_dataset_upload_v090",
        )

        if toxicity_dataset_upload is not None:
            try:
                dataset_bytes = toxicity_dataset_upload.getvalue()
                dataset_headers = csv_headers(dataset_bytes)
                smiles_candidates = [
                    h for h in dataset_headers
                    if h.casefold() in {"smiles", "canonical_smiles", "canonical smiles", "isomeric_smiles", "structure", "mol"}
                ]
                label_candidates = [
                    h for h in dataset_headers
                    if h.casefold() in {"label", "endpoint", "endpoint_label", "activity", "active", "toxicity", "toxicity_label", "class", "outcome", "y", "ames", "ames_label", "mutagenicity"}
                ]
                default_label_column = label_candidates[0] if label_candidates else dataset_headers[-1]
                dataset_digest = hashlib.sha256(toxicity_dataset_upload.getvalue()).hexdigest()[:10]
                label_column = st.selectbox(
                    "Endpoint label column (choose the experimental class field)",
                    dataset_headers,
                    index=dataset_headers.index(default_label_column),
                    key=f"toxicity_label_column_v090_{dataset_digest}",
                )
                label_rows = parse_csv_bytes(
                    dataset_bytes, selected_columns={label_column}
                )[1]
                label_values = sorted({
                    str(row.get(label_column, "")).strip()
                    for row in label_rows
                    if str(row.get(label_column, "")).strip()
                })
                if len(label_values) < 2:
                    st.error("The selected dataset must contain at least two distinct endpoint labels.")
                else:
                    positive_guess = next(
                        (value for value in label_values if value.casefold() in {"1", "true", "yes", "positive", "active", "toxic", "mutagenic", "ames positive"}),
                        label_values[-1],
                    )
                    negative_guess = next(
                        (value for value in label_values if value.casefold() in {"0", "false", "no", "negative", "inactive", "non-toxic", "nontoxic", "non-mutagenic", "ames negative"} and value != positive_guess),
                        next((value for value in label_values if value != positive_guess), label_values[0]),
                    )
                    mapping_col1, mapping_col2, mapping_col3 = st.columns(3)
                    with mapping_col1:
                        smiles_column = st.selectbox(
                            "SMILES column",
                            dataset_headers,
                            index=dataset_headers.index(smiles_candidates[0]) if smiles_candidates else 0,
                            key=f"toxicity_smiles_column_v090_{dataset_digest}",
                        )
                    with mapping_col2:
                        positive_label = st.selectbox(
                            "Positive class label",
                            label_values,
                            index=label_values.index(positive_guess),
                            key=f"toxicity_positive_label_v090_{dataset_digest}",
                        )
                    negative_options = [value for value in label_values if value != positive_label]
                    negative_default = negative_guess if negative_guess in negative_options else negative_options[0]
                    negative_widget_digest = hashlib.sha1(str(positive_label).encode("utf-8")).hexdigest()[:8]
                    with mapping_col3:
                        negative_label = st.selectbox(
                            "Negative class label",
                            negative_options,
                            index=negative_options.index(negative_default),
                            key=f"toxicity_negative_label_v090_{dataset_digest}_{negative_widget_digest}",
                        )
                    with st.form(f"toxicity_training_form_v090_{dataset_digest}"):
                        st.markdown("**Endpoint definition and evaluation settings**")
                        form_col1, form_col2 = st.columns(2)
                        with form_col1:
                            endpoint_name = st.text_input(
                                "Endpoint name",
                                placeholder="e.g. Ames mutagenicity (binary)",
                            )
                            endpoint_definition = st.text_area(
                                "Endpoint / assay definition",
                                placeholder="Describe the bacterial reverse-mutation assay, positive/negative label definition and any study-specific protocol details.",
                                height=100,
                            )
                            data_source = st.text_input(
                                "Dataset source / DOI / URL",
                                placeholder="e.g. Zenodo DOI: 10.5281/zenodo.18937797",
                            )
                        with form_col2:
                            model_type = st.selectbox(
                                "Model selection",
                                [
                                    "Auto (compare & tune all)",
                                    "Random Forest",
                                    "Extra Trees",
                                    "Logistic Regression",
                                    "Support Vector Machine",
                                    "HistGradientBoosting",
                                    "Gradient Boosting",
                                ],
                                help="Auto compares six classifier families using training-only cross-validation, tunes each candidate, and selects by mean ROC-AUC. The held-out test set remains untouched.",
                            )
                            split_strategy_label = st.selectbox(
                                "Evaluation split",
                                ["Study-level grouped split", "Bemis–Murcko scaffold split", "Morgan similarity-cluster split", "Random stratified split"],
                                help="Study-level mode keeps compounds from the same publication together and conservatively links studies sharing a compound. It requires complete study IDs and enough independent components. Morgan clustering is limited to 2,000 compounds.",
                            )
                            study_column_candidates = [header for header in dataset_headers if header.casefold() in {"study", "study_id", "publication", "publication_id", "source_id", "doi", "reference", "dataset_id"}]
                            study_group_column = st.selectbox(
                                "Study / publication ID column (required for study-level split)",
                                [None, *dataset_headers],
                                index=(dataset_headers.index(study_column_candidates[0]) + 1) if study_column_candidates else 0,
                                format_func=lambda value: "Not supplied" if value is None else value,
                                help="Use a stable identifier for the independent experimental study or publication, not a compound name or assay label.",
                            )
                            test_fraction = st.slider("Held-out test fraction", 0.15, 0.40, 0.25, 0.05)
                            conformal_alpha = st.slider(
                                "Conformal error level (α)",
                                0.05, 0.25, 0.10, 0.05,
                                help="Class-conditional split-conformal prediction sets. Lower alpha generally produces larger sets.",
                            )
                        train_model_button = st.form_submit_button(
                            "🧪 Curate dataset and train model",
                            use_container_width=True,
                        )

                    if train_model_button:
                        try:
                            with st.spinner("Standardizing structures, comparing algorithms, tuning parameters and calibrating the selected model..."):
                                dataset_rows = parse_csv_bytes(
                                    dataset_bytes,
                                    selected_columns={smiles_column, label_column} | ({study_group_column} if study_group_column else set()),
                                )[1]
                                prepared_dataset = prepare_binary_dataset(
                                    dataset_rows,
                                    smiles_column,
                                    label_column,
                                    positive_label,
                                    negative_label,
                                    study_column=study_group_column,
                                )
                                model_bundle = train_toxicity_model(
                                    prepared_dataset,
                                    endpoint_name=endpoint_name or "Unspecified endpoint",
                                    endpoint_definition=endpoint_definition,
                                    data_source=data_source,
                                    split_strategy=(
                                        "study" if split_strategy_label.startswith("Study") else
                                        "scaffold" if split_strategy_label.startswith("Bemis") else
                                        "similarity_cluster" if split_strategy_label.startswith("Morgan") else
                                        "random_stratified"
                                    ),
                                    model_type=model_type,
                                    test_size=test_fraction,
                                    conformal_alpha=conformal_alpha,
                                )
                            st.session_state["moleculetrace_toxicity_model_v090"] = model_bundle
                            st.session_state["moleculetrace_toxicity_prepared_v090"] = prepared_dataset
                            clear_model_dependent_session_results(st.session_state)
                            st.success(f"Training and held-out evaluation completed. Selected algorithm: {model_bundle['model_type']}.")
                        except Exception as training_exc:
                            st.error(f"Dataset preparation or model training failed: {training_exc}")
            except Exception as dataset_exc:
                st.error(f"Could not read the dataset: {dataset_exc}")

        with st.expander("Research dataset provenance and consistency audit", expanded=False):
            st.caption(
                "Run a separate quality-control screen before modelling. This checks metadata completeness, "
                "structure duplicates, cross-study compound overlap, conflicting binary labels, assay identifiers "
                "and measurement units. It does not train a model or certify scientific validity."
            )
            audit_upload = st.file_uploader(
                "Upload a research dataset for audit (CSV)",
                type=["csv"],
                key="research_dataset_audit_upload_v1",
            )
            if audit_upload is not None:
                try:
                    audit_bytes = audit_upload.getvalue()
                    audit_headers = csv_headers(audit_bytes)
                    audit_digest = hashlib.sha256(audit_bytes).hexdigest()[:10]
                    audit_col1, audit_col2 = st.columns(2)
                    with audit_col1:
                        audit_endpoint_type = st.selectbox(
                            "Endpoint data type",
                            ["binary", "continuous"],
                            key=f"audit_endpoint_type_{audit_digest}",
                            help="Binary values are compared as labels; continuous values are checked as finite numeric measurements.",
                        )
                        audit_smiles_column = st.selectbox(
                            "Molecular structure column",
                            audit_headers,
                            index=next((i for i, h in enumerate(audit_headers) if h.casefold() in {"smiles", "canonical_smiles", "isomeric_smiles", "structure", "mol"}), 0),
                            key=f"audit_smiles_column_{audit_digest}",
                        )
                    with audit_col2:
                        audit_endpoint_candidates = [
                            h for h in audit_headers
                            if h.casefold() in ({"label", "endpoint", "endpoint_label", "toxicity", "class", "outcome", "ames"} if audit_endpoint_type == "binary" else {"value", "measurement", "endpoint_value", "result", "ic50", "ec50", "lc50", "ld50", "target"})
                        ]
                        audit_endpoint_default = audit_endpoint_candidates[0] if audit_endpoint_candidates else audit_headers[-1]
                        audit_endpoint_column = st.selectbox(
                            "Endpoint label / measurement column",
                            audit_headers,
                            index=audit_headers.index(audit_endpoint_default),
                            key=f"audit_endpoint_column_{audit_digest}_{audit_endpoint_type}",
                        )
                    optional_candidates = {
                        "Study / source grouping column": [None, *audit_headers],
                        "Assay / protocol column": [None, *audit_headers],
                        "Measurement unit column": [None, *audit_headers],
                        "Publication / dataset reference column": [None, *audit_headers],
                    }
                    optional_selected = {}
                    optional_keys = [
                        ("study", "Study / source grouping column"),
                        ("assay", "Assay / protocol column"),
                        ("unit", "Measurement unit column"),
                        ("source", "Publication / dataset reference column"),
                    ]
                    optional_cols = st.columns(2)
                    for index, (key_name, label) in enumerate(optional_keys):
                        with optional_cols[index % 2]:
                            optional_selected[key_name] = st.selectbox(
                                label,
                                optional_candidates[label],
                                format_func=lambda value: "Not supplied" if value is None else value,
                                key=f"audit_{key_name}_{audit_digest}",
                            )
                    if st.button(
                        "Audit dataset provenance and consistency",
                        key=f"run_research_audit_{audit_digest}",
                        use_container_width=True,
                    ):
                        selected = {audit_smiles_column, audit_endpoint_column}
                        selected.update(value for value in optional_selected.values() if value)
                        _, audit_rows = parse_csv_bytes(audit_bytes, selected_columns=selected)
                        audit_result = audit_research_dataset(
                            audit_rows,
                            audit_smiles_column,
                            audit_endpoint_column,
                            endpoint_type=audit_endpoint_type,
                            study_column=optional_selected["study"],
                            assay_column=optional_selected["assay"],
                            unit_column=optional_selected["unit"],
                            source_column=optional_selected["source"],
                        )
                        st.session_state["moleculetrace_research_dataset_audit_v1"] = {"digest": audit_digest, "result": audit_result}
                    audit_state = st.session_state.get("moleculetrace_research_dataset_audit_v1")
                    audit_result = audit_state.get("result") if audit_state and audit_state.get("digest") == audit_digest else None
                    if audit_result:
                        st.markdown("**Audit summary**")
                        st.caption(f"Status: {audit_result['status']} · Audit version: {audit_result['audit_version']}")
                        st.dataframe(
                            [{"Quality-control item": key.replace("_", " "), "Count": value}
                             for key, value in audit_result["counts"].items()],
                            hide_index=True,
                            use_container_width=True,
                        )
                        if audit_result["warnings"]:
                            for warning in audit_result["warnings"]:
                                st.warning(warning)
                        else:
                            st.success("No obvious metadata or structure flags were detected. This is not scientific validation.")
                        st.info(audit_result["interpretation"])
                except Exception as audit_exc:
                    st.error(f"Research dataset audit failed: {audit_exc}")

        with st.expander("Restore a quantitative regression project", expanded=False):
            st.caption("A .mtregproject archive contains curated numeric measurements and settings, not executable Python objects. Restore validates it and retrains the model.")
            regression_project_upload = st.file_uploader(
                "Open quantitative regression project (.mtregproject)",
                type=["mtregproject"],
                key="regression_project_restore_upload_v1",
            )
            if regression_project_upload is not None:
                try:
                    restored_regression_project = read_regression_project(regression_project_upload.getvalue())
                    restored_regression_metadata = restored_regression_project["metadata"]
                    st.caption(
                        f"Project endpoint: {restored_regression_project['training_config']['endpoint_name']} · "
                        f"Compounds: {restored_regression_metadata['curated_compounds']} · "
                        f"Units: {restored_regression_project['training_config']['units']}."
                    )
                    if st.button("Restore project and retrain regression model", key="restore_regression_project_v1", use_container_width=True):
                        with st.spinner("Validating the project and reproducing the quantitative regression workflow..."):
                            restored_regression_bundle = train_regression_model(
                                restored_regression_project["prepared_dataset"],
                                **restored_regression_project["training_config"],
                            )
                        st.session_state["moleculetrace_toxicity_regression_model_v1"] = restored_regression_bundle
                        st.session_state["moleculetrace_toxicity_regression_prepared_v1"] = restored_regression_project["prepared_dataset"]
                        st.session_state.pop("moleculetrace_toxicity_regression_last_prediction_v1", None)
                        st.session_state.pop("moleculetrace_toxicity_regression_external_result_v1", None)
                        st.success(f"Regression project restored. Selected algorithm: {restored_regression_bundle['model_type']}.")
                except Exception as regression_project_exc:
                    st.error(f"Could not restore this regression project: {regression_project_exc}")

        with st.expander("Quantitative endpoint regression (continuous experimental measurements)", expanded=False):
            st.caption(
                "Use one harmonized endpoint, assay context and unit. This workflow compares six regression "
                "families and reserves separate calibration and held-out test partitions. It does not ship a "
                "pre-trained model or convert units automatically."
            )
            regression_upload = st.file_uploader(
                "Upload numeric endpoint measurements (CSV)",
                type=["csv"],
                key="toxicity_regression_dataset_upload_v099",
            )
            if regression_upload is not None:
                try:
                    regression_bytes = regression_upload.getvalue()
                    regression_headers = csv_headers(regression_bytes)
                    regression_digest = hashlib.sha256(regression_bytes).hexdigest()[:10]
                    regression_smiles_candidates = [
                        h for h in regression_headers
                        if h.casefold() in {"smiles", "canonical_smiles", "canonical smiles", "isomeric_smiles", "structure", "mol"}
                    ]
                    regression_value_candidates = [
                        h for h in regression_headers
                        if h.casefold() in {"value", "measurement", "endpoint_value", "result", "ic50", "ec50", "lc50", "ld50", "target", "y"}
                    ]
                    regression_smiles_column = st.selectbox(
                        "Regression SMILES column",
                        regression_headers,
                        index=regression_headers.index(regression_smiles_candidates[0]) if regression_smiles_candidates else 0,
                        key=f"regression_smiles_{regression_digest}",
                    )
                    regression_value_default = regression_value_candidates[0] if regression_value_candidates else regression_headers[-1]
                    regression_value_column = st.selectbox(
                        "Numeric measurement column",
                        regression_headers,
                        index=regression_headers.index(regression_value_default),
                        key=f"regression_value_{regression_digest}",
                    )
                    with st.form(f"regression_training_form_{regression_digest}"):
                        st.markdown("**Endpoint provenance and evaluation settings**")
                        reg_col1, reg_col2 = st.columns(2)
                        with reg_col1:
                            regression_endpoint_name = st.text_input(
                                "Continuous endpoint name",
                                placeholder="e.g. assay-specific IC50 measurement",
                            )
                            regression_endpoint_definition = st.text_area(
                                "Assay definition and measurement context",
                                placeholder="Specify assay, biological system, exposure conditions and inclusion criteria.",
                                height=90,
                            )
                            regression_units = st.text_input(
                                "Measurement units (required)",
                                placeholder="e.g. µM, mg/L, log10(mol/L)",
                            )
                            regression_source = st.text_input(
                                "Dataset source / DOI",
                                placeholder="Publication, curated dataset or DOI",
                            )
                        with reg_col2:
                            regression_model_type = st.selectbox(
                                "Regression model selection",
                                [REGRESSION_AUTO_MODEL, *REGRESSION_MODEL_NAMES],
                                help="Auto compares six regressor families using training-only cross-validation and selects by mean MAE.",
                            )
                            regression_split_label = st.selectbox(
                                "Regression evaluation split",
                                ["Bemis–Murcko scaffold split", "Morgan similarity-cluster split", "Random split"],
                                help="Morgan similarity-cluster mode groups close analogues using Morgan radius-2 fingerprints and Butina Tanimoto 0.60. Limited to 2,000 compounds because pairwise distances require quadratic memory.",
                            )
                            regression_transform = st.selectbox(
                                "Target transformation",
                                ["none", "log10"],
                                help="log10 is applied only to positive numeric values. Unit conversion is not automatic.",
                            )
                            regression_test_fraction = st.slider(
                                "Held-out regression test fraction", 0.10, 0.35, 0.20, 0.05
                            )
                            regression_alpha = st.slider(
                                "Regression interval error level (α)", 0.05, 0.25, 0.10, 0.05
                            )
                        train_regression_button = st.form_submit_button(
                            "Train and compare regression models",
                            use_container_width=True,
                        )
                    if train_regression_button:
                        try:
                            with st.spinner("Curating numeric measurements, comparing regressors and evaluating the held-out partition..."):
                                regression_rows = parse_csv_bytes(
                                    regression_bytes,
                                    selected_columns={regression_smiles_column, regression_value_column},
                                )[1]
                                regression_prepared = prepare_regression_dataset(
                                    regression_rows,
                                    regression_smiles_column,
                                    regression_value_column,
                                    target_transform=regression_transform,
                                )
                                regression_model_bundle = train_regression_model(
                                    regression_prepared,
                                    endpoint_name=regression_endpoint_name,
                                    endpoint_definition=regression_endpoint_definition,
                                    units=regression_units,
                                    data_source=regression_source,
                                    split_strategy="scaffold" if regression_split_label.startswith("Bemis") else "similarity_cluster" if regression_split_label.startswith("Morgan") else "random",
                                    model_type=regression_model_type,
                                    test_size=regression_test_fraction,
                                    conformal_alpha=regression_alpha,
                                )
                            st.session_state["moleculetrace_toxicity_regression_model_v1"] = regression_model_bundle
                            st.session_state["moleculetrace_toxicity_regression_prepared_v1"] = regression_prepared
                            st.session_state.pop("moleculetrace_toxicity_regression_last_prediction_v1", None)
                            st.session_state.pop("moleculetrace_toxicity_regression_external_result_v1", None)
                            st.success(
                                f"Regression training completed. Selected algorithm: {regression_model_bundle['model_type']}."
                            )
                        except Exception as regression_exc:
                            st.error(f"Quantitative regression training failed: {regression_exc}")
                except Exception as regression_upload_exc:
                    st.error(f"Could not read the regression dataset: {regression_upload_exc}")


    elif active_view == "Toxicity Prediction":
        st.markdown('<div class="mt-page-kicker">04 / TOXICITY PREDICTION</div>', unsafe_allow_html=True)
        st.subheader("Screen compounds with a trained endpoint model")
        st.write(
            "Use the model trained from your own labelled dataset to inspect one compound or process a batch. "
            "You can also screen structures against a SMARTS alert library with traceable sources."
        )
        st.warning(
            "A model score or structural alert is a research signal, not proof of toxicity or safety. "
            "Check the endpoint, assay context, training data, and nearest-neighbour evidence before interpretation."
        )
        st.download_button(
            "Download SMARTS alert library template",
            data=alert_template_csv(),
            file_name="MoleculeTrace_SMARTS_alert_template.csv",
            mime="text/csv",
        )
    else:
        st.markdown('<div class="mt-page-kicker">05 / MODEL EVALUATION</div>', unsafe_allow_html=True)
        st.subheader("Assess model performance")
        st.write(
            "Review the held-out test results, compare the model with a simple baseline, inspect reliability diagnostics, "
            "and evaluate the model against a separate labelled dataset when one is available."
        )
    model_bundle = st.session_state.get("moleculetrace_toxicity_model_v090")
    prepared_dataset = st.session_state.get("moleculetrace_toxicity_prepared_v090")
    regression_bundle = st.session_state.get("moleculetrace_toxicity_regression_model_v1")
    regression_prepared = st.session_state.get("moleculetrace_toxicity_regression_prepared_v1")
    

    if active_view == "Datasets":
        if prepared_dataset:
            st.divider()
            st.subheader("Curated dataset in this session")
            if model_bundle:
                st.caption(f"Endpoint: {model_bundle['endpoint_name']}")
            st.dataframe(
                [{"Quality-control item": key.replace("_", " "), "Count": value}
                 for key, value in prepared_dataset["counts"].items()],
                hide_index=True,
                use_container_width=True,
            )
            st.download_button(
                "Download curated canonical dataset (CSV)",
                data=prepared_dataset_csv(prepared_dataset),
                file_name="MoleculeTrace_curated_endpoint_dataset.csv",
                mime="text/csv",
            )
        else:
            st.info("After training, the curated dataset summary and export will appear here.")

    if active_view == "Toxicity Prediction":
        if model_bundle:
            st.caption(f"Active endpoint: {model_bundle['endpoint_name']}. Model: {model_bundle['model_type']}.")
        else:
            st.info("No model is trained in this session yet. Open Datasets to prepare labelled data and train one.")

    if active_view == "Model Evaluation":
        if model_bundle:
            st.divider()
            st.subheader("1. Held-out model evaluation")
            st.markdown(
                f"**Endpoint:** {model_bundle['endpoint_name']}  \n"
                f"**Model:** {model_bundle['model_type']}  ·  **Split:** {model_bundle.get('split_grouping_method', model_bundle['split_strategy'])}  ·  "
                f"**Train/calibration/test:** {model_bundle['train_size']}/{model_bundle['calibration_size']}/{model_bundle['test_size']}"
            )
            if model_bundle.get("endpoint_definition"):
                st.caption("Endpoint definition: " + model_bundle["endpoint_definition"])
            if model_bundle.get("data_source"):
                st.caption("Dataset source: " + model_bundle["data_source"])
            else:
                st.warning("No dataset source was recorded. Add a publication, database release or other provenance before scientific reuse.")

            if prepared_dataset:
                st.markdown("**Curation summary**")
                st.dataframe(
                    [{"Quality-control item": key.replace("_", " "), "Count": value}
                     for key, value in prepared_dataset["counts"].items()],
                    hide_index=True,
                    use_container_width=True,
                )
                if model_bundle.get("split_strategy") == "scaffold" and prepared_dataset["counts"].get("acyclic_compounds_with_individual_scaffold_keys", 0):
                    st.info(
                        "Acyclic molecules are assigned individual scaffold keys because their Bemis–Murcko scaffold is empty. "
                        "Structurally related acyclic analogues may therefore still occur on both sides of a scaffold split. "
                        "Consider Morgan similarity-cluster evaluation as a complementary split."
                    )
                st.download_button(
                    "⬇️ Download curated canonical dataset (CSV)",
                    data=prepared_dataset_csv(prepared_dataset),
                    file_name="MoleculeTrace_curated_endpoint_dataset.csv",
                    mime="text/csv",
                )

            metrics = model_bundle["metrics"]
            baseline = model_bundle["baseline_metrics"]
            selection = model_bundle.get("model_selection") or {}
            if selection.get("candidate_results"):
                st.markdown("**Cross-validated algorithm comparison and hyperparameter tuning**")
                st.caption(
                    f"Selection used {selection.get('cv_folds')} folds of "
                    f"{selection.get('cv_strategy')} on the development training partition only. "
                    "The calibration and held-out test partitions were excluded."
                )
                st.dataframe(
                    [
                        {
                            "Algorithm": item["model"],
                            "CV ROC-AUC (mean)": round(item["cv_roc_auc_mean"], 4),
                            "CV ROC-AUC (SD)": round(item["cv_roc_auc_std"], 4),
                            "CV balanced accuracy": round(item["cv_balanced_accuracy_mean"], 4),
                            "CV average precision": round(item["cv_average_precision_mean"], 4),
                            "Selected": item["model"] == selection.get("selected_model"),
                            "Best parameters": item["best_params"],
                        }
                        for item in selection["candidate_results"]
                    ],
                    hide_index=True,
                    use_container_width=True,
                )
                if selection.get("failed_candidates"):
                    st.warning(
                        "Some candidate algorithms could not be fitted: "
                        + "; ".join(
                            f"{item['model']}: {item['reason']}"
                            for item in selection["failed_candidates"]
                        )
                    )
                st.caption(selection.get("interpretation_note", ""))
                st.caption("Probability calibration: " + model_bundle.get("probability_calibration", "Not recorded."))

            metric_columns = st.columns(4)
            metric_columns[0].metric("ROC-AUC", f"{metrics['roc_auc']:.3f}" if metrics["roc_auc"] is not None else "N/A")
            metric_columns[1].metric("Balanced accuracy", f"{metrics['balanced_accuracy']:.3f}")
            metric_columns[2].metric("MCC", f"{metrics['mcc']:.3f}")
            metric_columns[3].metric("Brier score", f"{metrics['brier_score']:.3f}")
            conformal_metrics = model_bundle["conformal_metrics"]
            st.markdown("**Split-conformal reliability diagnostics (held-out test set)**")
            st.caption(
                "The conformal predictor returns a set of endpoint classes rather than a second probability score. "
                "A two-class set is ambiguous. An empty set means neither class passed the selected conformal threshold."
            )
            conformal_columns = st.columns(4)
            conformal_columns[0].metric(
                "Empirical coverage",
                f"{conformal_metrics['empirical_coverage']:.3f}" if conformal_metrics["empirical_coverage"] is not None else "N/A",
            )
            conformal_columns[1].metric(
                "Mean set size",
                f"{conformal_metrics['mean_prediction_set_size']:.2f}" if conformal_metrics["mean_prediction_set_size"] is not None else "N/A",
            )
            conformal_columns[2].metric(
                "Singleton sets",
                f"{conformal_metrics['singleton_fraction']:.3f}" if conformal_metrics["singleton_fraction"] is not None else "N/A",
            )
            conformal_columns[3].metric("Target α", f"{model_bundle['conformal_alpha']:.2f}")
            minimum_conformal_calibration = math.ceil(2.0 / model_bundle["conformal_alpha"] - 1)
            if min(model_bundle["calibration_class_counts"].values()) < minimum_conformal_calibration:
                st.warning(
                    f"The calibration partition has fewer than about {minimum_conformal_calibration} compounds in at least one class for the selected α. "
                    "At the selected alpha, conformal thresholds may be maximally conservative and prediction sets may be uninformative. "
                    "Use a larger, endpoint-consistent dataset."
                )
            st.caption(
                "Coverage is measured on the held-out test partition. It is not a guarantee under chemical distribution shift. "
                "scaffold splits can violate the exchangeability assumption used by standard split-conformal prediction."
            )
            st.dataframe(
                [
                    {
                        "Class": model_bundle["negative_label"],
                        "Calibration compounds": model_bundle["calibration_class_counts"]["negative"],
                        "Held-out class-conditional coverage": conformal_metrics["class_conditional_coverage"]["0"],
                        "Conformal threshold": model_bundle["conformal_thresholds"]["0"],
                    },
                    {
                        "Class": model_bundle["positive_label"],
                        "Calibration compounds": model_bundle["calibration_class_counts"]["positive"],
                        "Held-out class-conditional coverage": conformal_metrics["class_conditional_coverage"]["1"],
                        "Conformal threshold": model_bundle["conformal_thresholds"]["1"],
                    },
                ],
                hide_index=True,
                use_container_width=True,
            )
            st.caption(
                "All metrics above are calculated on the held-out test set. Compare against the dummy baseline. "
                "small or imbalanced datasets can produce unstable estimates. A scaffold split is more demanding "
                "than a random split but is not a substitute for independent external validation."
            )
            metric_names = [
                ("ROC-AUC", "roc_auc"),
                ("Average precision", "average_precision"),
                ("Balanced accuracy", "balanced_accuracy"),
                ("Accuracy", "accuracy"),
                ("Precision", "precision"),
                ("Sensitivity / recall", "recall_sensitivity"),
                ("Specificity", "specificity"),
                ("F1", "f1"),
                ("Matthews correlation coefficient", "mcc"),
                ("Brier score", "brier_score"),
            ]
            st.dataframe(
                [
                    {
                        "Metric": label,
                        "Trained model": f"{metrics[key]:.4f}" if metrics.get(key) is not None else "N/A",
                        "Dummy baseline": f"{baseline[key]:.4f}" if baseline.get(key) is not None else "N/A",
                    }
                    for label, key in metric_names
                ],
                hide_index=True,
                use_container_width=True,
            )
            st.markdown("**Held-out confusion matrix**")
            cm = metrics["confusion_matrix"]
            st.dataframe(
                [
                    {"Actual class": model_bundle["negative_label"], "Predicted negative": cm["tn"], "Predicted positive": cm["fp"]},
                    {"Actual class": model_bundle["positive_label"], "Predicted negative": cm["fn"], "Predicted positive": cm["tp"]},
                ],
                hide_index=True,
                use_container_width=True,
            )
            if model_bundle.get("feature_importance"):
                st.markdown("**Most influential candidate features (permutation analysis)**")
                st.dataframe(model_bundle["feature_importance"], hide_index=True, use_container_width=True)
                st.caption(model_bundle["feature_method_note"])

            report_payload = {
                key: model_bundle[key]
                for key in [
                    "model_type", "requested_model_type", "model_selection", "probability_calibration",
                    "endpoint_name", "endpoint_definition", "data_source",
                    "model_parameters", "positive_label", "negative_label", "smiles_column", "label_column",
                    "split_strategy", "test_size_requested", "calibration_size_requested", "calibration_size",
                    "calibration_class_counts", "conformal_alpha", "conformal_thresholds", "conformal_metrics",
                    "random_state", "metrics",
                    "baseline_metrics", "feature_importance", "feature_method_note",
                    "dataset_counts", "train_size", "test_size", "train_class_counts",
                    "test_class_counts", "test_predictions",
                ]
            }
            st.download_button(
                "⬇️ Download model evaluation report (JSON)",
                data=json.dumps(report_payload, indent=2, ensure_ascii=False),
                file_name="MoleculeTrace_toxicity_model_evaluation.json",
                mime="application/json",
            )
            if build_toxicity_pdf_report is not None:
                try:
                    toxicity_pdf = build_toxicity_pdf_report(model_bundle, application_version=APP_VERSION)
                    st.download_button(
                        "📄 Download toxicity model evaluation report (PDF)",
                        data=toxicity_pdf,
                        file_name="MoleculeTrace_toxicity_model_evaluation.pdf",
                        mime="application/pdf",
                    )
                except Exception as toxicity_pdf_exc:
                    st.error(f"Toxicity PDF report generation failed: {toxicity_pdf_exc}")
        else:
            st.info("No model is trained in this session. Open Datasets to upload a labelled CSV and train an endpoint-specific model. No pre-trained toxicity model is bundled.")


    if active_view == "Toxicity Prediction":
        st.divider()
        st.subheader("1. Single-molecule prediction")
        if model_bundle:
            with st.form("toxicity_single_prediction_form_v090"):
                query_smiles = st.text_input("Query SMILES", placeholder="Paste a valid molecular SMILES")
                prediction_threshold = st.slider(
                    "Positive-class decision threshold",
                    min_value=0.10,
                    max_value=0.90,
                    value=0.50,
                    step=0.05,
                    help="This changes the displayed class decision. The underlying model score is unchanged.",
                )
                similarity_threshold = st.slider(
                    "Nearest-neighbour similarity screen",
                    min_value=0.10,
                    max_value=1.00,
                    value=0.50,
                    step=0.05,
                    help="A transparent Tanimoto screening threshold against training compounds, not a validated applicability-domain boundary.",
                )
                predict_button = st.form_submit_button("Predict endpoint class", use_container_width=True)
            if predict_button:
                try:
                    result = predict_smiles(
                        model_bundle,
                        query_smiles,
                        similarity_threshold=similarity_threshold,
                        classification_threshold=prediction_threshold,
                    )
                    st.session_state["moleculetrace_toxicity_last_prediction_v090"] = result
                except Exception as prediction_exc:
                    st.error(f"Prediction failed: {prediction_exc}")
            result = st.session_state.get("moleculetrace_toxicity_last_prediction_v090")
            if result:
                if not result.get("valid"):
                    st.error(result.get("error", "Invalid molecular structure."))
                else:
                    result_columns = st.columns(3)
                    result_columns[0].metric("Predicted class", result["predicted_class"])
                    result_columns[1].metric("Positive-class model score", f"{result['model_score_positive_class']:.3f}")
                    result_columns[2].metric(
                        "Nearest training similarity",
                        f"{result['nearest_training_similarity']:.3f}" if result["nearest_training_similarity"] is not None else "N/A",
                    )
                    st.write("**Canonical SMILES:**", result["canonical_smiles"])
                    st.write("**Nearest training compound:**", result["nearest_training_smiles"] or "Not available")
                    st.write("**Nearest training class:**", result["nearest_training_class"] or "Not available")
                    st.write("**Similarity screen:**", result["similarity_screen"])
                    st.write(
                        f"**Conformal prediction set (α={result['conformal_alpha']:.2f}):**",
                        ", ".join(result["conformal_prediction_set_labels"]) if result["conformal_prediction_set_labels"] else "Empty set — neither class passed the conformal threshold",
                    )
                    st.write(
                        "**Ensemble tree disagreement (standard deviation):**",
                        f"{result['ensemble_tree_disagreement_sd']:.3f}" if result["ensemble_tree_disagreement_sd"] is not None else "Not available",
                    )
                    molecule_image = draw_molecule(result["canonical_smiles"])
                    if molecule_image is not None:
                        st.image(molecule_image, caption="RDKit 2D depiction of query compound", width=420)
                    st.warning(result["warning"])
                    st.download_button(
                        "⬇️ Download prediction record (CSV)",
                        data=prediction_results_csv([result]),
                        file_name="MoleculeTrace_single_prediction.csv",
                        mime="text/csv",
                    )
        else:
            st.caption("Open Datasets to train an endpoint-specific model before using this workflow.")

        st.divider()
        st.subheader("Quantitative endpoint prediction")
        if regression_bundle:
            st.caption(
                f"Active quantitative endpoint: {regression_bundle['endpoint_name']} · "
                f"Model: {regression_bundle['model_type']} · Units: {regression_bundle['units']}."
            )
            with st.form("toxicity_regression_single_prediction_form_v1"):
                regression_query_smiles = st.text_input(
                    "SMILES for continuous endpoint estimate",
                    placeholder="Paste a valid molecular SMILES",
                    key="regression_query_smiles_v1",
                )
                regression_similarity_threshold = st.slider(
                    "Regression nearest-neighbour similarity screen",
                    0.10, 1.00, 0.50, 0.05,
                    key="regression_similarity_threshold_v1",
                    help="A screening aid, not a validated applicability-domain boundary.",
                )
                run_regression_prediction = st.form_submit_button(
                    "Estimate endpoint measurement",
                    use_container_width=True,
                )
            if run_regression_prediction:
                try:
                    regression_result = predict_regression(
                        regression_bundle,
                        regression_query_smiles,
                        similarity_threshold=regression_similarity_threshold,
                    )
                    st.session_state["moleculetrace_toxicity_regression_last_prediction_v1"] = regression_result
                except Exception as regression_prediction_exc:
                    st.error(f"Quantitative prediction failed: {regression_prediction_exc}")
            regression_result = st.session_state.get("moleculetrace_toxicity_regression_last_prediction_v1")
            if regression_result:
                if not regression_result.get("valid"):
                    st.error(regression_result.get("error", "Invalid molecular structure."))
                else:
                    st.metric(
                        f"Estimated {regression_bundle['endpoint_name']}",
                        f"{regression_result['predicted_value']:.5g} {regression_result['units']}",
                    )
                    if regression_result.get("interval"):
                        st.caption(
                            f"Split-conformal interval (α={regression_result['interval_alpha']:.2f}): "
                            f"{regression_result['interval']['lower']:.5g} – "
                            f"{regression_result['interval']['upper']:.5g} {regression_result['units']}"
                        )
                    else:
                        st.warning("The calibration sample was too small to produce a finite conformal interval.")
                    st.write("**Nearest training similarity:**", regression_result.get("nearest_training_similarity"))
                    st.write("**Nearest training structure:**", regression_result.get("nearest_training_smiles"))
                    st.write("**Similarity screen:**", regression_result.get("similarity_screen"))
                    st.write(
                        "**Training-set similarity reference (5th percentile):**",
                        regression_result.get("training_similarity_reference_p05"),
                    )
                    st.write("**Applicability-domain screen:**", regression_result.get("applicability_domain_screen"))
                    st.warning(regression_result.get("warning", "Research estimate only; verify the assay and data provenance."))
                    st.download_button(
                        "Download quantitative prediction (CSV)",
                        data=regression_prediction_csv([regression_result]),
                        file_name="MoleculeTrace_quantitative_prediction.csv",
                        mime="text/csv",
                        key="download_regression_prediction_v1",
                    )
        else:
            st.caption("Train a quantitative endpoint model in Datasets to enable continuous-value estimates.")

        st.divider()
        st.subheader("2. Batch prediction")
        if model_bundle:
            batch_upload = st.file_uploader(
                "Upload a CSV containing query SMILES",
                type=["csv"],
                key="toxicity_batch_upload_v090",
            )
            if batch_upload is not None:
                try:
                    batch_data = batch_upload.getvalue()
                    batch_digest = hashlib.sha256(batch_data).hexdigest()[:10]
                    if st.session_state.get("moleculetrace_toxicity_batch_digest_v090") != batch_digest:
                        st.session_state.pop("moleculetrace_toxicity_batch_results_v090", None)
                        st.session_state["moleculetrace_toxicity_batch_digest_v090"] = batch_digest
                    batch_headers = csv_headers(batch_data)
                    batch_smiles_candidates = [
                        h for h in batch_headers
                        if h.casefold() in {"smiles", "canonical_smiles", "canonical smiles", "isomeric_smiles", "structure", "mol"}
                    ]
                    with st.form(f"toxicity_batch_prediction_form_v090_{batch_digest}"):
                        batch_smiles_column = st.selectbox(
                            "Batch SMILES column",
                            batch_headers,
                            index=batch_headers.index(batch_smiles_candidates[0]) if batch_smiles_candidates else 0,
                            key=f"toxicity_batch_smiles_column_v090_{batch_digest}",
                        )
                        batch_similarity_threshold = st.slider(
                            "Batch similarity screen threshold",
                            0.10, 1.00, 0.50, 0.05,
                        )
                        batch_classification_threshold = st.slider(
                            "Batch positive-class decision threshold",
                            0.10, 0.90, 0.50, 0.05,
                        )
                        run_batch = st.form_submit_button("Run batch predictions", use_container_width=True)
                    if run_batch:
                        with st.spinner("Predicting compounds in the batch..."):
                            batch_rows = parse_csv_bytes(
                                batch_data,
                                selected_columns={batch_smiles_column},
                            )[1]
                            batch_results = predict_batch(
                                model_bundle,
                                [row.get(batch_smiles_column, "") for row in batch_rows],
                                similarity_threshold=batch_similarity_threshold,
                                classification_threshold=batch_classification_threshold,
                            )
                        st.session_state["moleculetrace_toxicity_batch_results_v090"] = batch_results
                except Exception as batch_exc:
                    st.error(f"Batch file could not be processed: {batch_exc}")
            batch_results = st.session_state.get("moleculetrace_toxicity_batch_results_v090")
            if batch_results:
                st.dataframe(batch_results, hide_index=True, use_container_width=True)
                st.download_button(
                    "⬇️ Download batch prediction results (CSV)",
                    data=prediction_results_csv(batch_results),
                    file_name="MoleculeTrace_batch_predictions.csv",
                    mime="text/csv",
                )
        else:
            st.caption("Train a model before using batch prediction.")



    if active_view == "Model Evaluation" and regression_bundle:
        st.divider()
        st.subheader("Quantitative regression evaluation")
        st.caption(
            f"Endpoint: {regression_bundle['endpoint_name']} · Units: {regression_bundle['units']} · "
            f"Model: {regression_bundle['model_type']} · Split: {regression_bundle.get('split_grouping_method', regression_bundle['split_strategy'])}"
        )
        st.caption(
            "Held-out metrics are reported both on the original measurement scale and, when selected, on the log10 model scale. "
            "Predictions and conformal interval bounds are back-transformed to the original units."
        )
        original_metrics = regression_bundle.get("metrics_original_scale", regression_bundle["metrics"])
        original_baseline_metrics = regression_bundle.get("baseline_metrics_original_scale", regression_bundle["baseline_metrics"])
        st.markdown(f"**Held-out metrics in original measurement units ({regression_bundle['units']})**")
        st.dataframe(
            [
                {"Metric": "MAE", "Held-out result": original_metrics.get("mae")},
                {"Metric": "RMSE", "Held-out result": original_metrics.get("rmse")},
                {"Metric": "R²", "Held-out result": original_metrics.get("r2")},
                {"Metric": "Spearman correlation", "Held-out result": original_metrics.get("spearman_r")},
                {"Metric": "Median absolute error", "Held-out result": original_metrics.get("median_absolute_error")},
                {"Metric": "Median-baseline MAE", "Held-out result": original_baseline_metrics.get("mae")},
            ],
            hide_index=True,
            use_container_width=True,
        )
        if regression_bundle.get("target_transform") == "log10":
            st.markdown("**Additional metrics on the log10 model scale**")
            st.dataframe(
                [
                    {"Metric": "MAE", "Held-out result": regression_bundle["metrics"].get("mae")},
                    {"Metric": "RMSE", "Held-out result": regression_bundle["metrics"].get("rmse")},
                    {"Metric": "R²", "Held-out result": regression_bundle["metrics"].get("r2")},
                    {"Metric": "Spearman correlation", "Held-out result": regression_bundle["metrics"].get("spearman_r")},
                    {"Metric": "Median-baseline MAE", "Held-out result": regression_bundle["baseline_metrics"].get("mae")},
                ],
                hide_index=True,
                use_container_width=True,
            )
        st.markdown("**Cross-validated regressor comparison**")
        st.dataframe(regression_bundle["model_selection"]["candidate_results"], hide_index=True, use_container_width=True)
        interval = regression_bundle.get("conformal_interval", {})
        st.caption(
            "Conformal interval diagnostics — "
            f"test coverage: {interval.get('empirical_coverage') if interval.get('empirical_coverage') is not None else 'not available'}; "
            f"mean interval width in {regression_bundle['units']}: {interval.get('mean_interval_width_original_scale') if interval.get('mean_interval_width_original_scale') is not None else 'not available'}."
        )
        st.write(regression_bundle.get("warning", "Research estimates only."))

        with st.expander("Independent external regression validation", expanded=False):
            st.caption("Use a separate experimental dataset with the same endpoint, assay definition and measurement units.")
            regression_external_upload = st.file_uploader(
                "Upload independent numeric endpoint CSV",
                type=["csv"],
                key="regression_external_upload_v1",
            )
            if regression_external_upload is not None:
                try:
                    reg_external_bytes = regression_external_upload.getvalue()
                    reg_external_headers = csv_headers(reg_external_bytes)
                    reg_external_digest = hashlib.sha256(reg_external_bytes).hexdigest()[:10]
                    reg_external_smiles_candidates = [
                        h for h in reg_external_headers
                        if h.casefold() in {"smiles", "canonical_smiles", "canonical smiles", "isomeric_smiles", "structure", "mol"}
                    ]
                    reg_external_value_candidates = [
                        h for h in reg_external_headers
                        if h.casefold() in {"value", "measurement", "endpoint_value", "result", "target", "y"}
                    ]
                    reg_external_smiles = st.selectbox(
                        "External regression SMILES column",
                        reg_external_headers,
                        index=reg_external_headers.index(reg_external_smiles_candidates[0]) if reg_external_smiles_candidates else 0,
                        key=f"reg_external_smiles_{reg_external_digest}",
                    )
                    reg_external_value_default = reg_external_value_candidates[0] if reg_external_value_candidates else reg_external_headers[-1]
                    reg_external_value = st.selectbox(
                        "External numeric measurement column",
                        reg_external_headers,
                        index=reg_external_headers.index(reg_external_value_default),
                        key=f"reg_external_value_{reg_external_digest}",
                    )
                    reg_external_source = st.text_input(
                        "External regression dataset source / DOI",
                        key=f"reg_external_source_{reg_external_digest}",
                    )
                    if st.button("Evaluate external regression dataset", key=f"run_reg_external_{reg_external_digest}"):
                        reg_external_rows = parse_csv_bytes(
                            reg_external_bytes,
                            selected_columns={reg_external_smiles, reg_external_value},
                        )[1]
                        reg_external_result = evaluate_external_regression_dataset(
                            regression_bundle,
                            reg_external_rows,
                            reg_external_smiles,
                            reg_external_value,
                            data_source=reg_external_source,
                        )
                        st.session_state["moleculetrace_toxicity_regression_external_result_v1"] = reg_external_result
                        st.success("External regression evaluation completed. Confirm endpoint, assay and source independence.")
                except Exception as reg_external_exc:
                    st.error(f"External regression evaluation failed: {reg_external_exc}")
            reg_external_result = st.session_state.get("moleculetrace_toxicity_regression_external_result_v1")
            if reg_external_result:
                st.caption(f"External metrics are calculated on the {reg_external_result.get('metric_scale', 'original measurement scale')}.")
                st.markdown(f"**External metrics in original units ({reg_external_result['units']})**")
                st.dataframe(
                    [{"Metric": key, "External result": value} for key, value in reg_external_result.get("metrics_original_scale", reg_external_result["metrics"]).items()],
                    hide_index=True,
                    use_container_width=True,
                )
                if reg_external_result.get("target_transform") == "log10":
                    st.markdown("**External metrics on the log10 model scale**")
                    st.dataframe(
                        [{"Metric": key, "External result": value} for key, value in reg_external_result["metrics"].items()],
                        hide_index=True,
                        use_container_width=True,
                    )
                st.caption(
                    f"External compounds sharing a development Bemis–Murcko scaffold: "
                    f"{reg_external_result['counts'].get('external_compounds_sharing_development_scaffold', 0)}"
                )
                st.write("Nearest-training Morgan similarity summary:")
                st.json(reg_external_result.get("nearest_training_similarity_summary", {}))
                st.write(reg_external_result["interpretation_note"])
                st.download_button(
                    "Download external regression results (JSON)",
                    data=json.dumps(reg_external_result, indent=2, ensure_ascii=False),
                    file_name="MoleculeTrace_external_regression_validation.json",
                    mime="application/json",
                    key="download_external_regression_v1",
                )

    if active_view == "Model Evaluation":
        st.divider()
        st.subheader("2. Independent external validation")
        st.caption(
            "Evaluate the trained model on a separate labelled dataset. MoleculeTrace excludes "
            "canonical structures already used anywhere in model development (training, calibration "
            "or internal test). This prevents exact-compound leakage, but does not guarantee independence "
            "of study design, assay protocol, publication source or chemical scaffold."
        )
        if model_bundle:
            external_upload = st.file_uploader(
                "Upload an independent labelled external-validation CSV",
                type=["csv"],
                key="toxicity_external_validation_upload_v091",
            )
            if external_upload is not None:
                try:
                    external_bytes = external_upload.getvalue()
                    external_digest = hashlib.sha256(external_bytes).hexdigest()[:10]
                    if st.session_state.get("moleculetrace_external_validation_digest_v091") != external_digest:
                        st.session_state.pop("moleculetrace_external_validation_result_v091", None)
                        st.session_state["moleculetrace_external_validation_digest_v091"] = external_digest

                    external_headers = csv_headers(external_bytes)
                    external_smiles_candidates = [
                        h for h in external_headers
                        if h.casefold() in {"smiles", "canonical_smiles", "canonical smiles", "isomeric_smiles", "structure", "mol"}
                    ]
                    external_label_candidates = [
                        h for h in external_headers
                        if h.casefold() in {"label", "endpoint", "endpoint_label", "activity", "active", "toxicity", "toxicity_label", "class", "outcome", "y", "ames", "ames_label", "mutagenicity"}
                    ]
                    external_default_label = (
                        external_label_candidates[0] if external_label_candidates else external_headers[-1]
                    )
                    external_label_column = st.selectbox(
                        "External endpoint-label column",
                        external_headers,
                        index=external_headers.index(external_default_label),
                        key=f"external_label_column_v091_{external_digest}",
                    )
                    external_label_rows = parse_csv_bytes(
                        external_bytes, selected_columns={external_label_column}
                    )[1]
                    external_label_values = sorted({
                        str(row.get(external_label_column, "")).strip()
                        for row in external_label_rows
                        if str(row.get(external_label_column, "")).strip()
                    })

                    if len(external_label_values) < 2:
                        st.error("The external dataset must contain at least two distinct endpoint labels.")
                    else:
                        trained_positive = str(model_bundle.get("positive_label") or "")
                        trained_negative = str(model_bundle.get("negative_label") or "")
                        external_positive_guess = (
                            trained_positive if trained_positive in external_label_values
                            else next(
                                (value for value in external_label_values if value.casefold() in {"1", "true", "yes", "positive", "active", "toxic", "mutagenic", "ames positive"}),
                                external_label_values[-1],
                            )
                        )
                        external_negative_options = [
                            value for value in external_label_values if value != external_positive_guess
                        ]
                        external_negative_guess = (
                            trained_negative if trained_negative in external_negative_options
                            else next(
                                (value for value in external_negative_options if value.casefold() in {"0", "false", "no", "negative", "inactive", "non-toxic", "nontoxic", "non-mutagenic", "ames negative"}),
                                external_negative_options[0],
                            )
                        )
                        external_map_col1, external_map_col2, external_map_col3 = st.columns(3)
                        with external_map_col1:
                            external_smiles_column = st.selectbox(
                                "External SMILES column",
                                external_headers,
                                index=external_headers.index(external_smiles_candidates[0]) if external_smiles_candidates else 0,
                                key=f"external_smiles_column_v091_{external_digest}",
                            )
                        with external_map_col2:
                            external_positive_label = st.selectbox(
                                "External positive class",
                                external_label_values,
                                index=external_label_values.index(external_positive_guess),
                                key=f"external_positive_label_v091_{external_digest}",
                            )
                        external_negative_options = [
                            value for value in external_label_values if value != external_positive_label
                        ]
                        external_negative_default = (
                            external_negative_guess if external_negative_guess in external_negative_options
                            else external_negative_options[0]
                        )
                        with external_map_col3:
                            external_negative_label = st.selectbox(
                                "External negative class",
                                external_negative_options,
                                index=external_negative_options.index(external_negative_default),
                                key=f"external_negative_label_v091_{external_digest}_{hashlib.sha1(str(external_positive_label).encode('utf-8')).hexdigest()[:8]}",
                            )

                        with st.form(f"external_validation_form_v091_{external_digest}"):
                            external_source = st.text_input(
                                "External dataset source / DOI",
                                placeholder="Independent publication, database release or DOI",
                            )
                            external_threshold_col1, external_threshold_col2 = st.columns(2)
                            with external_threshold_col1:
                                external_classification_threshold = st.slider(
                                    "Positive-class decision threshold",
                                    0.10, 0.90, 0.50, 0.05,
                                    key=f"external_class_threshold_v091_{external_digest}",
                                )
                            with external_threshold_col2:
                                external_similarity_threshold = st.slider(
                                    "Nearest-training similarity screen",
                                    0.10, 1.00, 0.50, 0.05,
                                    key=f"external_similarity_threshold_v091_{external_digest}",
                                )
                            run_external_validation = st.form_submit_button(
                                "Evaluate independent dataset",
                                use_container_width=True,
                            )

                        if run_external_validation:
                            try:
                                with st.spinner("Checking overlap and evaluating external compounds..."):
                                    external_rows = parse_csv_bytes(
                                        external_bytes,
                                        selected_columns={external_smiles_column, external_label_column},
                                    )[1]
                                    external_result = evaluate_external_dataset(
                                        model_bundle,
                                        external_rows,
                                        external_smiles_column,
                                        external_label_column,
                                        external_positive_label,
                                        external_negative_label,
                                        data_source=external_source,
                                        classification_threshold=external_classification_threshold,
                                        similarity_threshold=external_similarity_threshold,
                                    )
                                st.session_state["moleculetrace_external_validation_result_v091"] = external_result
                                st.success("External validation completed. Review dataset overlap and assay comparability before interpreting the metrics.")
                            except Exception as external_exc:
                                st.error(f"External validation failed: {external_exc}")

                    external_result = st.session_state.get("moleculetrace_external_validation_result_v091")
                    if external_result:
                        st.markdown("**Independent external-validation results**")
                        if external_result.get("data_source"):
                            st.caption("Source: " + external_result["data_source"])
                        external_counts = external_result["counts"]
                        if external_counts.get("overlap_with_development_compounds", 0):
                            st.warning(
                                f"{external_counts['overlap_with_development_compounds']} row(s) matched exact canonical structures "
                                "already used during model development and were excluded."
                            )
                        st.dataframe(
                            [
                                {"Curation item": key.replace("_", " "), "Count": value}
                                for key, value in external_counts.items()
                            ],
                            hide_index=True,
                            use_container_width=True,
                        )
                        external_metrics = external_result["metrics"]
                        external_conformal = external_result.get("conformal_metrics") or {}
                        ext_metric_cols = st.columns(4)
                        ext_metric_cols[0].metric(
                            "External ROC-AUC",
                            f"{external_metrics['roc_auc']:.3f}" if external_metrics.get("roc_auc") is not None else "N/A",
                        )
                        ext_metric_cols[1].metric("Balanced accuracy", f"{external_metrics['balanced_accuracy']:.3f}")
                        ext_metric_cols[2].metric("MCC", f"{external_metrics['mcc']:.3f}")
                        ext_metric_cols[3].metric(
                            "Conformal coverage",
                            f"{external_conformal['empirical_coverage']:.3f}"
                            if external_conformal.get("empirical_coverage") is not None else "N/A",
                        )
                        st.dataframe(
                            [
                                {
                                    "Metric": label,
                                    "External result": f"{external_metrics[key]:.4f}" if external_metrics.get(key) is not None else "N/A",
                                }
                                for label, key in [
                                    ("ROC-AUC", "roc_auc"),
                                    ("Average precision", "average_precision"),
                                    ("Balanced accuracy", "balanced_accuracy"),
                                    ("Accuracy", "accuracy"),
                                    ("Precision", "precision"),
                                    ("Sensitivity / recall", "recall_sensitivity"),
                                    ("Specificity", "specificity"),
                                    ("F1", "f1"),
                                    ("Matthews correlation coefficient", "mcc"),
                                    ("Brier score", "brier_score"),
                                ]
                            ],
                            hide_index=True,
                            use_container_width=True,
                        )
                        similarity_summary = external_result["similarity_summary"]
                        st.caption(
                            "Nearest-training similarity — "
                            f"mean: {similarity_summary['mean']:.3f}" if similarity_summary["mean"] is not None
                            else "Nearest-training similarity summary unavailable."
                        )
                        st.write(external_result["interpretation_note"])
                        st.dataframe(external_result["results"], hide_index=True, use_container_width=True)
                        st.download_button(
                            "⬇️ Download external-validation predictions (CSV)",
                            data=external_validation_csv(external_result),
                            file_name="MoleculeTrace_external_validation_predictions.csv",
                            mime="text/csv",
                        )
                        st.download_button(
                            "⬇️ Download external-validation report (JSON)",
                            data=json.dumps(external_result, indent=2, ensure_ascii=False),
                            file_name="MoleculeTrace_external_validation_report.json",
                            mime="application/json",
                        )
                        if build_external_validation_pdf_report is not None:
                            try:
                                external_pdf = build_external_validation_pdf_report(external_result)
                                st.download_button(
                                    "📄 Download external-validation report (PDF)",
                                    data=external_pdf,
                                    file_name="MoleculeTrace_external_validation_report.pdf",
                                    mime="application/pdf",
                                )
                            except Exception as external_pdf_exc:
                                st.error(f"External-validation PDF report generation failed: {external_pdf_exc}")
                except Exception as external_upload_exc:
                    st.error(f"Could not read the external-validation CSV: {external_upload_exc}")
        else:
            st.caption("Train an endpoint-specific model in Datasets before running independent external validation.")


    if active_view == "Toxicity Prediction":
        st.divider()
        st.subheader("3. Source-attributed structural alert screening")
        st.caption(
            "Upload a SMARTS alert library that you have permission to use and that includes source references. "
            "MoleculeTrace deliberately does not invent or ship an unvalidated toxicophore library. "
            "A substructure match is a screening flag, not proof of toxicity."
        )
        alert_upload = st.file_uploader(
            "Upload SMARTS alert library (CSV)",
            type=["csv"],
            key="toxicity_alert_library_upload_v090",
        )
        alert_query_smiles = st.text_input(
            "SMILES to screen against your alert library",
            placeholder="Enter a valid SMILES",
            key="toxicity_alert_query_smiles_v090",
        )
        if alert_upload is not None and st.button("Check structural alerts", key="run_alert_screen_v090"):
            try:
                alert_rows = parse_alert_csv(alert_upload.getvalue())
                alert_results = evaluate_smarts_alerts(alert_query_smiles, alert_rows)
                st.session_state["moleculetrace_toxicity_alert_results_v090"] = alert_results
            except Exception as alert_exc:
                st.error(f"Structural alert screening failed: {alert_exc}")
        alert_results = st.session_state.get("moleculetrace_toxicity_alert_results_v090")
        if alert_results is not None:
            if alert_results:
                st.dataframe(alert_results, hide_index=True, use_container_width=True)
                matched_alerts = [
                    item for item in alert_results
                    if item.get("status") == "matched" and item.get("matched_atom_indices")
                ]
                if matched_alerts:
                    st.markdown("**Visual inspection of matched substructures**")
                    st.caption(
                        "Highlighted atoms are the SMARTS substructure match. A match is a screening flag, "
                        "not evidence that the fragment causes toxicity."
                    )
                    for item in matched_alerts:
                        atom_indices = sorted({
                            atom_index
                            for match in item.get("matched_atom_indices", [])
                            for atom_index in match
                        })
                        highlighted = draw_molecule_highlighted(alert_query_smiles, atom_indices)
                        if highlighted is not None:
                            st.image(
                                highlighted,
                                caption=f"{item['alert_name']} · {len(atom_indices)} matched atom(s)",
                                use_container_width=True,
                            )
                        st.caption(
                            f"Source: {item.get('source') or 'Not supplied'}"
                            + (f" · Notes: {item['notes']}" if item.get("notes") else "")
                        )
                else:
                    st.info("No supplied SMARTS alert matched the query structure.")
            else:
                st.info("The uploaded alert library contains no valid alert rows.")


elif active_view == "About & Methods":
    st.markdown('<div class="mt-page-kicker">07 / PROJECT SCOPE & METHODS</div>', unsafe_allow_html=True)
    st.subheader("About MoleculeTrace")
    st.write(
        "MoleculeTrace is a research workbench for examining molecular structures, extracting experimental information "
        "from scientific documents, and evaluating endpoint-specific models. It brings these tasks into one place while "
        "keeping the source of each result visible."
    )
    st.write(
        "The application is designed for individual research sessions. It does not require an account, and it does not "
        "replace laboratory records, published evidence, specialist judgement, or independent scientific review."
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
        with st.container(border=True):
            st.markdown("#### Scientific document intelligence")
            st.write(
                "Upload a paper, patent, or supporting file. MoleculeTrace identifies candidate procedures and other "
                "experimental details, then retains quotations and source locations where the file format makes them available."
            )
    with capability_columns[1]:
        with st.container(border=True):
            st.markdown("#### Endpoint-specific toxicity research")
            st.write(
                "Prepare a labelled dataset for one defined endpoint and train a binary classifier. The workflow combines "
                "molecular fingerprints, selected descriptors, model comparison, similarity context, and researcher-supplied structural alerts."
            )
        with st.container(border=True):
            st.markdown("#### Evaluation and reporting")
            st.write(
                "Inspect held-out performance, compare results with a baseline, and run external validation with a separate dataset. "
                "Download evaluation reports, prediction tables, and source-linked document evidence."
            )

    st.divider()
    st.markdown("### A typical research session")
    workflow_columns = st.columns(4, gap="medium")
    workflow_steps = [
        ("01", "Prepare", "Choose a structure, source document, or endpoint-labelled dataset."),
        ("02", "Inspect", "Review the parsed structure or extracted information against the original input."),
        ("03", "Evaluate", "Check model performance, data quality, similarity, and the limits of each result."),
        ("04", "Record", "Download the report and keep the source material with your research records."),
    ]
    for column, (number, title, description) in zip(workflow_columns, workflow_steps):
        with column:
            with st.container(border=True):
                st.markdown(f"**{number} · {title}**")
                st.write(description)

    st.divider()
    st.markdown("### Scientific interpretation")
    st.info(
        "MoleculeTrace reports calculated descriptors, extraction candidates, and model outputs. Document extraction uses "
        "deterministic, rule-based patterns. It proposes candidates and source-linked matches, but it does not independently "
        "verify the scientific meaning of each claim. These outputs are not interchangeable with experimental observations. "
        "A valid SMILES string does not establish identity in every chemical context. An extracted procedure must be checked "
        "against its source. A toxicity prediction is specific to the endpoint and data used to train the model."
    )

    st.markdown("### Known boundaries")
    with st.expander("Chemical structures and descriptors"):
        st.write(
            "RDKit parsing and canonicalization do not provide complete salt, tautomer, protonation-state, or stereochemical "
            "standardization. QED is a heuristic drug-likeness measure. It is not a prediction of efficacy or safety."
        )
    with st.expander("Toxicity models and structural alerts"):
        st.write(
            "No pre-trained universal toxicity model is included. The current workflow supports binary classification from "
            "researcher-supplied labels. Model scores are not calibrated probabilities of harm. Conformal coverage may change "
            "under chemical distribution shift. A nearest-neighbour similarity value is a screening aid, not a validated "
            "applicability-domain boundary. A SMARTS match is a flag for review, not proof of toxicity."
        )
    with st.expander("Scientific documents and extraction"):
        st.write(
            "Extraction identifies candidates and can miss or misread complex tables, reaction schemes, chemical drawings, "
            "spectra, plots, handwriting, and malformed files. OCR for scanned pages requires Tesseract and the relevant language data. "
            "Every extracted value should be checked against the original document."
        )
    with st.expander("Sessions, storage, and privacy"):
        st.write(
            "The public app does not provide researcher accounts or a permanent project archive. Uploaded files are processed "
            "on the hosting server, and working results remain in the active session. Session data may be lost when the session "
            "ends or the app restarts. Use the local installation for confidential or unpublished material."
        )

    st.divider()
    st.markdown("### Research context")
    st.write(
        "The modelling workflow draws on established research themes in toxic-endpoint prediction, read-across, structural alerts, "
        "interpretability, and prediction reliability. Its combination of model results, source-attributed alerts, nearest-neighbour "
        "evidence, and conformal prediction is conceptually related to topics discussed by the Volkamer Lab and its KnowTox project. "
        "MoleculeTrace is an independent project. It does not reproduce KnowTox, use the Volkamer Lab's trained models, or have an "
        "affiliation with or endorsement from the Volkamer Lab or Saarland University."
    )
    st.markdown(
        "[Volkamer Lab machine-learning research](https://volkamerlab.org/research/machine-learning/) · "
        "[KnowTox project](https://volkamerlab.org/projects/knowtox/) · "
        "[ECHA QSAR guidance](https://echa.europa.eu/support/registration/how-to-avoid-unnecessary-testing-on-animals/qsar-models) · "
        "[OECD QSAR Toolbox](https://www.oecd.org/en/data/tools/oecd-qsar-toolbox.html)"
    )
    st.divider()
    st.caption(f"MoleculeTrace v{APP_VERSION} · Extraction engine {ENGINE_VERSION}")
