import io
import subprocess
import unittest
from unittest.mock import patch

from PIL import Image

from engine.extraction.document_loader import SUPPORTED_EXTENSIONS, load_document


class DocumentLoaderV062Tests(unittest.TestCase):
    def test_standalone_scientific_image_uses_source_labelled_ocr(self):
        image = Image.new("RGB", (320, 120), "white")
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        completed = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="SYNTHESIS PROCEDURE 70% YIELD".encode(), stderr=b""
        )
        with patch("engine.extraction.document_loader.get_ocr_status", return_value={
            "available": True, "executable": "tesseract"
        }), patch("engine.extraction.document_loader.subprocess.run", return_value=completed):
            segments = load_document(buf.getvalue(), "figure.png")
        self.assertEqual(len(segments), 1)
        self.assertIn("SYNTHESIS PROCEDURE", segments[0]["text"])
        self.assertEqual(segments[0]["location"], "Image figure.png")
        self.assertEqual(segments[0]["extraction_mode"], "image_ocr")

    def test_image_formats_are_advertised_as_supported(self):
        for ext in ("png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"):
            self.assertIn(ext, SUPPORTED_EXTENSIONS)

    def test_docx_headers_and_footers_are_retained_as_separate_segments(self):
        from docx import Document
        doc = Document()
        doc.add_paragraph("Main experimental procedure text.")
        doc.sections[0].header.paragraphs[0].text = "General methods: argon atmosphere"
        doc.sections[0].footer.paragraphs[0].text = "Supporting information footer"
        buf = io.BytesIO()
        doc.save(buf)
        segments = load_document(buf.getvalue(), "methods.docx")
        locations = [s["location"] for s in segments]
        self.assertTrue(any("header" in x for x in locations))
        self.assertTrue(any("footer" in x for x in locations))

    def test_pptx_speaker_notes_are_retained(self):
        from pptx import Presentation
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.notes_slide.notes_text_frame.text = "Experimental details: stirred for 4 hours."
        buf = io.BytesIO()
        prs.save(buf)
        segments = load_document(buf.getvalue(), "methods.pptx")
        notes = [s for s in segments if s["extraction_mode"] == "pptx_speaker_notes"]
        self.assertTrue(notes)
        self.assertIn("4 hours", notes[0]["text"])


if __name__ == "__main__":
    unittest.main()
