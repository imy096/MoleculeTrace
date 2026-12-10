import csv
import io
import unittest

from engine.reports.pdf_report import build_evidence_csv, build_pdf_report


SAMPLE_PROCEDURES = [{
    "procedure_id": "PROC-TEST123",
    "heading": "General synthesis procedure",
    "detection_method": "heading_contextual",
    "review_status": "pending_human_review",
    "candidate_signal_score": 73,
    "score_semantics": "Heuristic candidate-ranking signal only. It is not a probability or accuracy score.",
    "source_pages": [7],
    "source_locations": ["PDF page 7"],
    "procedure_text": "A mixture was stirred at 80 °C for 2 h. The product was purified by column chromatography.",
    "characterization_text": "The product gave 65% yield and was analyzed by HRMS.",
    "field_status": [
        {"field": "temperature_or_heating", "label": "Temperature / heating condition", "status": "detected", "evidence_count": 1},
        {"field": "duration", "label": "Duration mentions", "status": "detected", "evidence_count": 1},
        {"field": "pressure", "label": "Pressure", "status": "not_detected", "evidence_count": 0},
    ],
    "characterization_field_status": [
        {"field": "temperature_or_heating", "label": "Temperature / heating condition", "status": "detected", "evidence_count": 1},
        {"field": "duration", "label": "Duration mentions", "status": "detected", "evidence_count": 1},
        {"field": "characterization", "label": "Analytical characterization", "status": "detected", "evidence_count": 1},
    ],
    "chemical_entities": [{
        "mention": "VCHO", "canonical_name": "4-vinylcyclohexene oxide",
        "contextual_role": "substrate/reactant (contextual)", "source_page": 7,
        "source_location": "PDF page 7", "evidence_quote": "VCHO was added.",
    }],
    "evidence": [{
        "field": "temperature_or_heating", "matched_text": "80 °C",
        "source_page": 7, "source_location": "PDF page 7",
        "source_section": "procedure", "quote": "The mixture was stirred at 80 °C for 2 h.",
    }],
    "related_document_context": [{
        "field": "solvent_mentions", "matched_text": "toluene",
        "source_page": 6, "source_location": "PDF page 6",
        "source_section": "general_methods_context",
        "quote": "General methods: toluene was used as solvent.",
    }],
    "warnings": [],
}]


class MoleculeTracePDFReportTests(unittest.TestCase):
    def test_pdf_is_generated_and_has_pdf_signature(self):
        result = build_pdf_report(
            file_name="research paper.pdf",
            prototype_version="0.6.0",
            extraction_engine_version="0.5.2",
            document_summary={
                "characters_extracted": 1200,
                "segments": 7,
                "pdf_pages": 7,
                "ocr_segments": 0,
                "extraction_modes": {"native_text": 7},
                "ingestion_warnings": [],
            },
            candidate_procedures=SAMPLE_PROCEDURES,
        )
        self.assertTrue(result.startswith(b"%PDF-"))
        self.assertGreater(len(result), 3000)

    def test_pdf_text_keeps_source_quotes_and_scientific_symbols(self):
        import pymupdf
        result = build_pdf_report(
            file_name="research.pdf",
            prototype_version="0.6.0",
            extraction_engine_version="0.5.2",
            document_summary={"characters_extracted": 1200, "segments": 7, "pdf_pages": 7, "ocr_segments": 0},
            candidate_procedures=SAMPLE_PROCEDURES,
        )
        document = pymupdf.open(stream=result, filetype="pdf")
        extracted = "\n".join(page.get_text() for page in document)
        self.assertIn("80 °C", extracted)
        self.assertIn("The mixture was stirred at 80 °C for 2 h.", extracted)
        self.assertIn("not a probability", extracted)
        self.assertIn("not assigned to this procedure", extracted)
        self.assertIn("Product characterization coverage", extracted)
        self.assertIn("Duration mentions", extracted)
        document.close()

    def test_pdf_includes_source_linked_toxicology_evidence_and_fingerprint(self):
        import pymupdf

        digest = "b" * 64
        result = build_pdf_report(
            file_name="research.pdf",
            prototype_version="0.11.0",
            extraction_engine_version="0.9.0",
            document_summary={"characters_extracted": 100, "segments": 1},
            candidate_procedures=[],
            toxicity_evidence=[{
                "evidence_type": "endpoint_mention",
                "endpoint": "IC50",
                "candidate_value_and_unit": "1.2 mg/L",
                "candidate_compounds": ["Example compound A"],
                "value_association": "same_sentence_candidate_only",
                "compound_association": "same_sentence_candidate_only",
                "quote": "Example compound A was mentioned in an endpoint sentence.",
                "source_location": "PDF page 4",
                "source_page": 4,
            }],
            input_artifact_sha256=digest,
        )
        document = pymupdf.open(stream=result, filetype="pdf")
        extracted = "\n".join(page.get_text() for page in document)
        document.close()
        self.assertIn("Toxicology literature evidence candidates", extracted)
        self.assertIn("Example compound A", extracted)
        self.assertIn("1.2 mg/L", extracted)
        self.assertIn("PDF page 4", extracted)
        self.assertIn("Candidate-only extraction", extracted)
        self.assertIn(digest, extracted)

    def test_summary_mode_and_optional_sections_generate_pdf(self):
        result = build_pdf_report(
            file_name="research.pdf",
            prototype_version="0.6.0",
            extraction_engine_version="0.5.2",
            document_summary={},
            candidate_procedures=SAMPLE_PROCEDURES,
            report_mode="Summary",
            include_evidence=False,
            include_characterization=False,
            include_related_context=False,
            include_chemical_mentions=False,
            include_full_text=False,
        )
        self.assertTrue(result.startswith(b"%PDF-"))

    def test_reviewed_text_is_exported_without_discarding_original_extraction(self):
        reviewed = [dict(SAMPLE_PROCEDURES[0])]
        reviewed[0]["reviewed_procedure_text"] = "Human-corrected procedure text."
        reviewed[0]["reviewed_characterization_text"] = "Human-corrected characterization."
        reviewed[0]["review_notes"] = "Checked against the source page."
        reviewed[0]["review_status"] = "verified_against_source"
        result = build_pdf_report(
            file_name="research.pdf",
            prototype_version="0.8.0",
            extraction_engine_version="0.6.1",
            document_summary={},
            candidate_procedures=reviewed,
        )
        import pymupdf
        document = pymupdf.open(stream=result, filetype="pdf")
        extracted = "\\n".join(page.get_text() for page in document)
        document.close()
        self.assertIn("Human-corrected procedure text.", extracted)
        self.assertIn("Original machine-extracted procedure text (preserved)", extracted)
        self.assertIn("A mixture was stirred at 80 °C for 2 h.", extracted)
        self.assertIn("Human-corrected characterization.", extracted)
        self.assertIn("Checked against the source page.", extracted)
        self.assertIn("verified against source", extracted.lower())

    def test_empty_candidate_list_is_supported(self):
        result = build_pdf_report(
            file_name="review.pdf",
            prototype_version="0.6.0",
            extraction_engine_version="0.5.2",
            document_summary={"characters_extracted": 10, "segments": 1},
            candidate_procedures=[],
        )
        self.assertTrue(result.startswith(b"%PDF-"))

    def test_csv_contains_source_linked_evidence_and_context_type(self):
        result = build_evidence_csv(SAMPLE_PROCEDURES)
        self.assertTrue(result.startswith(b"\xef\xbb\xbf"))
        rows = list(csv.DictReader(io.StringIO(result.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["record_type"], "procedure_evidence")
        self.assertEqual(rows[0]["source_location"], "PDF page 7")
        self.assertEqual(rows[0]["review_status"], "pending_human_review")
        self.assertEqual(rows[1]["record_type"], "related_document_context_not_attributed")


    def test_pdf_summary_includes_two_column_reading_order_diagnostics(self):
        import fitz

        pdf = build_pdf_report(
            file_name="layout-test.pdf",
            prototype_version="0.8.1-rc2",
            extraction_engine_version="0.6.3",
            document_summary={
                "characters_extracted": 120,
                "segments": 2,
                "pdf_pages": 2,
                "ocr_segments": 0,
                "two_column_pages": 1,
                "reading_order_methods": {"two_column_left_to_right": 1, "native_coordinate_order": 1},
                "extraction_modes": {"native_text": 2},
            },
            candidate_procedures=[],
        )
        doc = fitz.open(stream=pdf, filetype="pdf")
        report_text = "\\n".join(page.get_text() for page in doc)
        self.assertIn("Two-column pages reconstructed", report_text)
        self.assertIn("two_column_left_to_right", report_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
