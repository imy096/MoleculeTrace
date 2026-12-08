
import unittest
from engine.extraction.procedure_extractor import extract_procedures


class AdaptiveExtractorTests(unittest.TestCase):
    def test_skips_contents_and_reconstructs_across_pages(self):
        pages = [
            {"page": 1, "text": (
                "Table of Contents\n"
                "3.1 General procedure for synthesis of products .... 4\n"
                "3.2 Preparation of compounds ........ 8\n"
                "4.1 Gram-scale synthesis ........ 20\n"
            )},
            {"page": 4, "text": (
                "3.1. General procedure A\n"
                "To a solution of the fictional substrate (1.0 mmol) in ethanol "
                "was added the fictional reagent (1.2 mmol). The mixture was "
                "stirred at 25 °C for 2 hours under nitrogen. "
            )},
            {"page": 5, "text": (
                "The mixture was purified by column chromatography to afford "
                "the fictional product in 72% yield. Reaction progress was "
                "monitored by TLC.\n"
            )},
            {"page": 6, "text": "NMR Spectra\n1H NMR ... 1990s ... DOI: 10.1000/00468c\n"},
        ]
        results = extract_procedures(pages)
        self.assertEqual(len(results), 1)
        item = results[0]
        self.assertEqual(item["source_page"], 4)
        self.assertEqual(item["source_pages"], [4, 5])
        self.assertIn("column chromatography", item["procedure_text"])
        detected = {f["field"] for f in item["field_status"] if f["status"] == "detected"}
        self.assertTrue({
            "temperature_or_heating", "duration", "yield", "quantities",
            "atmosphere", "solvent_or_reagent_mentions", "purification", "monitoring"
        }.issubset(detected))
        self.assertEqual(item["excluded_toc_pages"][0]["page"], 1)
        self.assertEqual(item["evidence"][0]["source_page"], 4)

    def test_guards_against_year_nmr_and_doi_false_positives(self):
        pages = [{"page": 2, "text": (
            "Analytical information\nThe article was published in the 1990s. "
            "1H NMR was recorded at 400 MHz. DOI 10.1000/00468c. "
            "This is not an experimental procedure."
        )}]
        self.assertEqual(extract_procedures(pages), [])

    def test_fallback_for_unheaded_procedure_paragraph(self):
        pages = [{"page": 7, "text": (
            "A solution of the fictional starting material (2.0 mmol) in "
            "ethanol was treated with the fictional reagent (3.0 mmol). "
            "The mixture was stirred for 3 hours at 40 °C, then filtered "
            "and purified by flash chromatography to afford the fictional "
            "product in 68% yield."
        )}]
        results = extract_procedures(pages)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["detection_method"], "contextual_paragraph_fallback")
        self.assertEqual(results[0]["source_page"], 7)

    def test_heading_variants(self):
        pages = [{"page": 3, "text": (
            "2.4 Preparation of compound 7a\n"
            "To a solution of the fictional compound (1.0 mmol) in THF "
            "was added a fictional reagent. The mixture was stirred for "
            "2 hours and purified by column chromatography to afford "
            "the fictional product in 80% yield."
        )}]
        results = extract_procedures(pages)
        self.assertEqual(len(results), 1)
        self.assertIn("Preparation of compound 7a", results[0]["heading"])

    def test_empty_and_invalid_inputs(self):
        self.assertEqual(extract_procedures([]), [])
        self.assertEqual(extract_procedures([{"page": 1, "text": ""}]), [])
        with self.assertRaises(TypeError):
            extract_procedures("not a page list")


if __name__ == "__main__":
    unittest.main(verbosity=2)
