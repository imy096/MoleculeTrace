"""Optional end-to-end smoke tests for the external Tesseract OCR engine."""
from __future__ import annotations

import io
import os
import unittest

from PIL import Image, ImageDraw, ImageFont

from engine.extraction.document_loader import get_ocr_status, load_document


class TesseractIntegrationTests(unittest.TestCase):
    def test_tesseract_recognizes_a_generated_image_when_english_data_is_available(self):
        status = get_ocr_status("eng")
        if not status.get("available"):
            message = status.get("message") or "English Tesseract data is not installed."
            if os.environ.get("MTRACE_REQUIRE_TESSERACT") == "1":
                self.fail(message)
            self.skipTest(message)

        image = Image.new("RGB", (1800, 360), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=64)
        draw.text(
            (80, 115),
            "MOLECULETRACE OCR CHECK 12345",
            fill="black",
            font=font,
        )
        payload = io.BytesIO()
        image.save(payload, format="PNG")

        segments = load_document(
            payload.getvalue(),
            "moleculetrace_ocr_smoke.png",
            ocr_fallback=True,
            ocr_languages="eng",
            ocr_dpi=300,
        )

        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["extraction_mode"], "image_ocr")
        self.assertIn("MOLECULETRACE", segments[0]["text"].upper())
        self.assertEqual(segments[0]["ocr_languages"], "eng")


if __name__ == "__main__":
    unittest.main(verbosity=2)
