import unittest
import fitz
from engine.reports.pdf_report import build_pdf_report


class PDFUnicodeReportTests(unittest.TestCase):
    def test_greek_and_scientific_symbols_survive_pdf_generation(self):
        pdf = build_pdf_report(
            file_name="unicode-test.pdf",
            prototype_version="0.8.1-rc2",
            extraction_engine_version="0.6.3",
            document_summary={"characters_extracted": 10, "segments": 1, "pdf_pages": 1},
            candidate_procedures=[{
                "procedure_id": "PROC-TEST", "heading": "Synthesis test",
                "source_locations": ["PDF page 1"], "source_pages": [1],
                "procedure_text": "1H NMR: δ 7.49 ppm; temperature −30 °C; μL and α/β.",
                "evidence": [], "field_status": [], "characterization_field_status": [],
                "review_status": "pending_human_review", "candidate_signal_score": 50,
            }],
        )
        doc = fitz.open(stream=pdf, filetype="pdf")
        text = "\n".join(page.get_text() for page in doc)
        self.assertIn("δ", text)
        self.assertIn("−30 °C", text)
        self.assertIn("μL", text)


if __name__ == "__main__":
    unittest.main()
