"""Local diagnostics for the installed MoleculeTrace release."""
from __future__ import annotations

import importlib.metadata
import json
import platform
import sys
from pathlib import Path

from engine.extraction.document_loader import SUPPORTED_EXTENSIONS, get_ocr_status
from engine.extraction.procedure_extractor import ENGINE_VERSION

APP_VERSION = (Path(__file__).resolve().parent / "VERSION.txt").read_text(encoding="utf-8").strip()

PACKAGES = {
    "streamlit": "streamlit",
    "PyMuPDF": "pymupdf",
    "RDKit": "rdkit",
    "python-docx": "python-docx",
    "python-pptx": "python-pptx",
    "openpyxl": "openpyxl",
    "ReportLab": "reportlab",
    "Pillow": "Pillow",
    "scikit-learn": "scikit-learn",
    "NumPy": "numpy",
    "Plotly": "plotly",
}


def package_versions() -> dict[str, str]:
    versions = {}
    for label, distribution in PACKAGES.items():
        try:
            versions[label] = importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:
            versions[label] = "NOT INSTALLED"
    return versions


def main() -> None:
    ocr = get_ocr_status("eng")
    report = {
        "application_version": APP_VERSION,
        "extraction_engine_version": ENGINE_VERSION,
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "packages": package_versions(),
        "supported_extensions": SUPPORTED_EXTENSIONS,
        "ocr": {
            "installed": ocr.get("installed", False),
            "available_for_english": ocr.get("available", False),
            "version": ocr.get("version"),
            "executable": ocr.get("executable"),
            "available_language_count": len(ocr.get("languages", [])),
            "available_languages_sample": [
                language for language in ("eng", "fra", "deu", "spa", "ara")
                if language in ocr.get("languages", [])
            ],
            "message": ocr.get("message"),
        },
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
