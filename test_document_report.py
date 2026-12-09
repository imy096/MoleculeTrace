import csv
import io
import json
import unittest

import pymupdf

from engine.reports.document_report import build_document_csv, build_document_json, build_document_pdf

class DocumentReportTests(unittest.TestCase):
    def setUp(self):
        self.segments = [
            {"page": 1, "location": "PDF page 1", "text": "A source paragraph with Greek text: α and β.", "extraction_mode": "native_text", "warnings": []},
            {"page": 2, "location": "PDF page 2", "text": "Second source paragraph.", "extraction_mode": "ocr", "warnings": ["low_confidence_ocr"]},
        ]
        self.reviews = {"0": {"reviewed_text": "Corrected source paragraph.", "review_notes": "Checked against the original page.", "review_status": "Reviewed"}}
        self.summary = {"segments": 2, "characters_extracted": 65, "pages_with_anchors": 2, "ocr_segments": 1, "ingestion_warnings": [{"location": "PDF page 2", "warning": "low_confidence_ocr"}]}

    def test_json_preserves_hash_original_text_and_review(self):
        data = build_document_json(file_name="research.pdf", source_sha256="a"*64, summary=self.summary, segments=self.segments, reviews=self.reviews, application_version="1.0.0")
        payload = json.loads(data.decode("utf-8"))
        self.assertEqual(payload["source"]["sha256"], "a"*64)
        self.assertEqual(payload["segments"][0]["original_text"], self.segments[0]["text"])
        self.assertEqual(payload["segments"][0]["reviewed_text"], "Corrected source paragraph.")
        self.assertEqual(payload["segments"][0]["review_status"], "Reviewed")

    def test_csv_contains_source_locations_and_review(self):
        data = build_document_csv(file_name="research.pdf", source_sha256="b"*64, segments=self.segments, reviews=self.reviews)
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["source_location"], "PDF page 1")
        self.assertEqual(rows[0]["review_status"], "Reviewed")
        self.assertIn("Corrected source paragraph.", rows[0]["reviewed_text"])

    def test_pdf_is_readable_and_disclaims_scientific_validation(self):
        data = build_document_pdf(file_name="research.pdf", source_sha256="c"*64, summary=self.summary, segments=self.segments, reviews=self.reviews, application_version="1.0.0")
        self.assertTrue(data.startswith(b"%PDF-"))
        doc = pymupdf.open(stream=data, filetype="pdf")
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        self.assertIn("MoleculeTrace", text)
        self.assertIn("research.pdf", text)
        self.assertIn("Corrected source paragraph.", text)
        self.assertIn("Checked against the original page.", text)
        self.assertIn("does not validate scientific claims", text)

    def test_empty_document_produces_valid_pdf(self):
        data = build_document_pdf(file_name="empty.txt", source_sha256="d"*64, summary={}, segments=[], reviews={}, application_version="1.0.0")
        self.assertTrue(data.startswith(b"%PDF-"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
