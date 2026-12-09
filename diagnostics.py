from __future__ import annotations

import importlib.metadata
import platform
import sys

from engine.extraction.document_loader import get_ocr_status

REQUIRED_DISTRIBUTIONS = (
    "streamlit", "PyMuPDF", "python-docx", "python-pptx",
    "openpyxl", "reportlab", "Pillow",
)

def main() -> int:
    print("MoleculeTrace document workbench diagnostics")
    print(f"Python: {sys.version.split()[0]} ({platform.architecture()[0]})")
    failed = False
    for distribution in REQUIRED_DISTRIBUTIONS:
        try:
            print(f"[OK] {distribution}: {importlib.metadata.version(distribution)}")
        except importlib.metadata.PackageNotFoundError:
            print(f"[MISSING] {distribution}")
            failed = True
    try:
        status = get_ocr_status("eng")
        if status.get("available"):
            print(f"[OK] OCR: {status.get('version')}; languages: {', '.join(status.get('languages', []))}")
        else:
            print(f"[OPTIONAL] OCR unavailable: {status.get('message', 'Tesseract not ready')}")
    except Exception as exc:
        print(f"[OPTIONAL] OCR diagnostic failed: {type(exc).__name__}")
    if failed:
        print("Required packages are missing. Run INSTALL_MOLECULETRACE.cmd.")
        return 1
    print("Required application dependencies are available.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
