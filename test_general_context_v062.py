import unittest
from engine.extraction.procedure_extractor import ENGINE_VERSION, FIELD_PATTERNS, extract_procedures


class GeneralMethodsContextTests(unittest.TestCase):
    def test_prior_general_information_is_linked_without_attributing_to_procedure(self):
        pages = [
            {"page": 3, "location": "PDF page 3", "text": (
                "1. General information\n\n"
                "All experiments were carried out in a glovebox under an argon atmosphere "
                "or using standard Schlenk techniques. n-Hexane was collected from a "
                "solvent purification system, degassed and stored over molecular sieves.\n"
            )},
            {"page": 4, "location": "PDF page 4", "text": (
                "2.1. Synthesis of complex 2a\n"
                "A suspension of substrate (0.1 mmol) in benzene (5 mL) was stirred "
                "at room temperature for 2 h. The mixture was filtered and purified "
                "by column chromatography to give product (70% yield).\n"
            )},
        ]
        procedures = extract_procedures(pages)
        self.assertEqual(len(procedures), 1)
        context = procedures[0]["related_document_context"]
        self.assertTrue(context)
        atmosphere = [x for x in context if x["field"] == "atmosphere"]
        self.assertTrue(atmosphere)
        self.assertEqual(atmosphere[0]["source_page"], 3)
        self.assertEqual(atmosphere[0]["context_scope"], "document_general_methods")
        self.assertIn("not confirmed", atmosphere[0]["attribution_warning"])
        # The document-level context is separate from the procedure's own evidence.
        self.assertFalse(any(x.get("source_page") == 3 for x in procedures[0]["evidence"]))

    def test_unrelated_previous_section_is_not_promoted_to_general_context(self):
        pages = [{"page": 1, "location": "PDF page 1", "text": (
            "1. Introduction\nSome argon atmosphere is discussed as background.\n"
            "2.1. Synthesis of complex 2a\nA mixture of substrate (0.1 mmol) in benzene (5 mL) was stirred for 2 h. The mixture was filtered, concentrated and dried to afford complex 2a (70% yield).\n"
        )}]
        procedures = extract_procedures(pages)
        self.assertTrue(procedures)
        self.assertEqual(procedures[0]["related_document_context"], [])

    def test_nmr_aliquot_monitoring_survives_wrapped_pdf_lines(self):
        text = "Analysis of an aliquot of the reaction mixture\nby 1H NMR spectroscopy confirmed conversion."
        matches = list(FIELD_PATTERNS["monitoring"].finditer(text))
        self.assertTrue(matches)
        self.assertIn("1H NMR", matches[0].group(0))

    def test_engine_version_bumped(self):
        self.assertEqual(ENGINE_VERSION, "0.6.5")


if __name__ == "__main__":
    unittest.main()
