import io
import unittest
from unittest.mock import patch

from engine.extraction.document_loader import load_document, SUPPORTED_EXTENSIONS


class MoleculeTraceV05DocumentLoaderTests(unittest.TestCase):
    def test_supported_extensions_are_explicit(self):
        for extension in ["pdf", "docx", "txt", "md", "html", "xml", "rtf", "csv", "tsv", "xlsx", "pptx", "json", "odt", "ods", "odp", "zip"]:
            self.assertIn(extension, SUPPORTED_EXTENSIONS)

    def test_pdf_native_text_page_and_source_location(self):
        import pymupdf
        document = pymupdf.open()
        page = document.new_page()
        page.insert_text((72, 72), "General synthesis procedure. The mixture was heated at 80 °C.")
        pdf_bytes = document.tobytes()
        document.close()
        segments = load_document(pdf_bytes, "paper.pdf", ocr_fallback=False)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["page"], 1)
        self.assertEqual(segments[0]["location"], "PDF page 1")
        self.assertIn("General synthesis procedure", segments[0]["text"])
        self.assertEqual(segments[0]["extraction_mode"], "native_text")

    def test_text_and_markdown(self):
        for extension in ["txt", "md"]:
            segments = load_document(
                b"General synthesis procedure\n\nA mixture was stirred for 2 hours.",
                "paper." + extension,
            )
            self.assertEqual(len(segments), 2)
            self.assertIn("paragraph 1", segments[0]["location"])

    def test_html_skips_script_and_extracts_visible_text(self):
        segments = load_document(
            b"<html><body><h1>Experimental</h1><p>General synthesis procedure.</p>"
            b"<script>do_not_extract_this</script></body></html>",
            "paper.html",
        )
        combined = " ".join(x["text"] for x in segments)
        self.assertIn("Experimental", combined)
        self.assertIn("General synthesis procedure", combined)
        self.assertNotIn("do_not_extract_this", combined)

    def test_xml_avoids_nested_duplicate_text(self):
        segments = load_document(
            b"<root><section><title>Experimental</title><p>General synthesis procedure.</p>"
            b"</section></root>",
            "paper.xml",
        )
        self.assertEqual(len(segments), 1)
        self.assertIn("Experimental", segments[0]["text"])
        self.assertIn("General synthesis procedure", segments[0]["text"])

    def test_rtf_controls_are_removed(self):
        segments = load_document(
            br"{\rtf1\ansi General synthesis procedure.\par A mixture was stirred for 2 hours.}",
            "paper.rtf",
        )
        combined = " ".join(x["text"] for x in segments)
        self.assertIn("General synthesis procedure", combined)
        self.assertIn("2 hours", combined)
        self.assertNotIn(r"\rtf1", combined)
        self.assertNotIn(r"\par", combined)

    def test_json_segment_export_can_be_reimported(self):
        import json
        payload = {
            "prototype_version": "0.3",
            "segments": [
                {"page": 8, "text": "General synthesis procedure. The mixture was heated at 140 °C."}
            ],
        }
        segments = load_document(
            json.dumps(payload).encode("utf-8"),
            "previous_moleculetrace_export.json",
        )
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["page"], 8)
        self.assertIn("General synthesis procedure", segments[0]["text"])

    def test_csv_rows_keep_locations(self):
        segments = load_document(
            b"Compound,Amount\nVCHO,20 mmol\n",
            "data.csv",
        )
        self.assertEqual(len(segments), 2)
        self.assertIn("CSV row 2", segments[1]["location"])
        self.assertIn("20 mmol", segments[1]["text"])

    def test_docx_paragraphs_and_tables(self):
        from docx import Document
        doc = Document()
        doc.add_paragraph("General synthesis procedure")
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "VCHO"
        table.cell(0, 1).text = "20 mmol"
        buffer = io.BytesIO()
        doc.save(buffer)
        segments = load_document(buffer.getvalue(), "paper.docx")
        self.assertTrue(any("General synthesis procedure" in x["text"] for x in segments))
        self.assertTrue(any("20 mmol" in x["text"] for x in segments))
        self.assertTrue(any("DOCX table" in x["location"] for x in segments))

    def test_pptx_slide_text(self):
        from pptx import Presentation
        from pptx.util import Inches
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        shape = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1))
        shape.text = "Experimental synthesis procedure"
        buffer = io.BytesIO()
        presentation.save(buffer)
        segments = load_document(buffer.getvalue(), "paper.pptx")
        self.assertEqual(len(segments), 1)
        self.assertIn("Experimental synthesis procedure", segments[0]["text"])
        self.assertIn("slide 1", segments[0]["location"])

    def test_xlsx_rows(self):
        from openpyxl import Workbook
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Reaction Data"
        sheet.append(["Compound", "Amount"])
        sheet.append(["VCHO", "20 mmol"])
        buffer = io.BytesIO()
        workbook.save(buffer)
        segments = load_document(buffer.getvalue(), "data.xlsx")
        self.assertEqual(len(segments), 2)
        self.assertIn("20 mmol", segments[1]["text"])
        self.assertIn("Reaction Data", segments[1]["location"])


    def test_tsv_rows_keep_locations(self):
        segments = load_document(
            b"Compound\tAmount\n2a\t20 mmol\n",
            "data.tsv",
        )
        self.assertEqual(len(segments), 2)
        self.assertIn("TSV row 2", segments[1]["location"])
        self.assertIn("20 mmol", segments[1]["text"])

    def test_ocr_status_reports_missing_tesseract(self):
        from engine.extraction.document_loader import get_ocr_status
        with patch("engine.extraction.document_loader._find_tesseract_executable", return_value=None):
            status = get_ocr_status("eng")
        self.assertFalse(status["installed"])
        self.assertFalse(status["available"])
        self.assertEqual(status["missing_languages"], ["eng"])
        self.assertIn("not found", status["message"].lower())

    def test_ocr_status_checks_requested_language_data(self):
        from subprocess import CompletedProcess
        from engine.extraction.document_loader import get_ocr_status

        results = [
            CompletedProcess(["tesseract", "--version"], 0, "tesseract 5.5.0\n", ""),
            CompletedProcess(["tesseract", "--list-langs"], 0, "List of available languages in tessdata folder (2):\neng\nfra\n", ""),
        ]
        with (
            patch("engine.extraction.document_loader._find_tesseract_executable", return_value="tesseract"),
            patch("engine.extraction.document_loader.subprocess.run", side_effect=results),
        ):
            status = get_ocr_status("eng+fra")

        self.assertTrue(status["installed"])
        self.assertTrue(status["available"])
        self.assertEqual(status["languages"], ["eng", "fra"])
        self.assertEqual(status["missing_languages"], [])

    def test_image_only_pdf_reports_ocr_unavailable_without_repeated_execution_errors(self):
        import base64
        import pymupdf
        from engine.extraction.document_loader import load_pdf_pages

        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jVioAAAAASUVORK5CYII="
        )
        document = pymupdf.open()
        page = document.new_page()
        page.insert_image(page.rect, stream=png)
        pdf_bytes = document.tobytes()
        document.close()

        unavailable = {
            "installed": False,
            "available": False,
            "message": "Tesseract OCR was not found.",
        }
        with patch("engine.extraction.document_loader.get_ocr_status", return_value=unavailable):
            segments = load_pdf_pages(pdf_bytes, ocr_fallback=True)

        self.assertEqual(len(segments), 1)
        self.assertTrue(any("ocr_unavailable" in item for item in segments[0]["warnings"]))
        self.assertFalse(any("ocr_execution_failed" in item for item in segments[0]["warnings"]))

    def test_image_only_pdf_uses_tesseract_when_available(self):
        import pymupdf
        from engine.extraction.document_loader import get_ocr_status, load_pdf_pages

        if not get_ocr_status("eng").get("available"):
            self.skipTest("Tesseract with English language data is not installed.")

        source = pymupdf.open()
        source_page = source.new_page(width=612, height=792)
        source_page.insert_text((60, 300), "SCANNED SYNTHESIS PROCEDURE", fontsize=30)
        image_bytes = source_page.get_pixmap(dpi=250).tobytes("png")
        source.close()

        scanned = pymupdf.open()
        scanned_page = scanned.new_page(width=612, height=792)
        scanned_page.insert_image(scanned_page.rect, stream=image_bytes)
        pdf_bytes = scanned.tobytes()
        scanned.close()

        segments = load_pdf_pages(pdf_bytes, ocr_fallback=True, ocr_languages="eng", ocr_dpi=300)
        self.assertEqual(segments[0]["extraction_mode"], "ocr")
        self.assertIn("SCANNED SYNTHESIS PROCEDURE", segments[0]["text"].upper())
        self.assertFalse(segments[0]["warnings"])

    def test_unsupported_format_returns_clear_error(self):
        with self.assertRaisesRegex(ValueError, "Unsupported file type"):
            load_document(b"data", "paper.doc")


if __name__ == "__main__":
    unittest.main(verbosity=2)
