import csv
import io
import json
from pathlib import Path
import unittest
import pymupdf
from engine.extraction.procedure_extractor import extract_procedures
from engine.reports.pdf_report import build_evidence_csv, build_pdf_report


class StructuredExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture_path = Path(__file__).parent / "tests" / "fixtures" / "sulfinamide_rc2_segments.json"
        cls.fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        cls.procedures = extract_procedures(cls.fixture["segments"])

    def test_csv_contains_linked_reagent_amounts_and_structured_conditions(self):
        payload = build_evidence_csv(self.procedures).decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(payload)))
        typed = {row["record_type"] for row in rows}
        self.assertIn("structured_reagent_quantity", typed)
        self.assertIn("structured_light_condition", typed)
        self.assertIn("structured_purification", typed)
        quantity_rows = [row for row in rows if row["record_type"] == "structured_reagent_quantity"]
        self.assertTrue(any(row["matched_text"] == "0.2 mmol" and "potassium trifluoro" in row["canonical_name"] for row in quantity_rows))
        self.assertIn("evidence_quote_truncated", rows[0])

    def test_pdf_report_contains_structured_section_and_source_details(self):
        payload = build_pdf_report(
            file_name="sulfinamide_test.pdf",
            prototype_version="0.8.3",
            extraction_engine_version="0.6.5",
            document_summary={"characters_extracted": 20461, "segments": 5, "pdf_pages": 5, "ocr_segments": 0, "two_column_pages": 3},
            candidate_procedures=self.procedures,
        )
        document = pymupdf.open(stream=payload, filetype="pdf")
        text = "\n".join(page.get_text() for page in document)
        self.assertIn("Structured experimental information", text)
        self.assertIn("0.2 mmol", text)
        self.assertIn("white LED tube", text)
        self.assertIn("petrol ether/EtOAc", text)
        self.assertIn("PDF page 4", text)
        self.assertIn("Source excerpt: The mixture was then irradiated", text)
        self.assertIn("Not detected in candidate text", text)


if __name__ == "__main__":
    unittest.main()
