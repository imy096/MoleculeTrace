import unittest

from engine.extraction.procedure_extractor import ENGINE_VERSION, extract_procedures


ARTICLE_TITLE_AND_PROCEDURES = [
    {
        "page": 1,
        "location": "PDF page 1",
        "text": """Synthesis of Phenolic Compounds by Trapping Arynes with a Hydroxy Surrogate
Rajdip Karmakar, Sourav Ghorai, Yuanzhi Xia and Daesung Lee
Department of Chemistry, University of Illinois at Chicago
Supporting Information
Abstract
This research describes a synthetic approach and summarizes reported products.
Keywords: aryne; phenol; silver trifluoroacetate
1. Introduction
Earlier publications reported reactions at 100 °C for 2 hours and products in 75% yield.
2. Results and Discussion
A substrate was treated with a reagent, stirred and afforded a product. The reaction was heated and purified.
3. Experimental Section
3.1 General Information
Reactions were carried out in oven-dried glassware. Toluene was distilled under nitrogen.
""",
    },
    {
        "page": 7,
        "location": "PDF page 7",
        "text": """3.2.1. General Procedure for the Mono-Functionalization (GPM)
In a glove box, a mixture of a substrate (0.1 mmol, 1.0 equiv.) and a nucleophile (0.15 mmol, 1.5 equiv.) in dry toluene (3 mL) was taken into a Schlenk tube. The reaction mixture was stirred at 90 °C for 5 h, unless otherwise noted. After completion, the reaction mixture was transferred to a round-bottom flask, concentrated and loaded on silica gel column for chromatographic purification, using ethyl acetate-hexane mixture as the eluent.

3.2.2. General Procedure for the Bis-Functionalization (GPB)
In a glove box, a mixture of a substrate (0.1 mmol, 1.0 equiv.) and a nucleophile (0.15 mmol, 1.5 equiv.) and an electrophile (0.2 mmol, 2.0 equiv.) in dry toluene (3 mL) was taken into a Schlenk tube. The reaction mixture was stirred at 90 °C for 5 h, unless otherwise noted. After completion, the reaction mixture was transferred to a round-bottom flask, concentrated and subjected to column chromatography, using ethyl acetate-hexane mixture as the eluent, to get pure products.
""",
    },
    {
        "page": 8,
        "location": "PDF page 8",
        "text": """3.2.3. Characterization Data of the Products
 o-4a: This compound was prepared using GPM as an inseparable mixture of isomers in 75% overall yield after column chromatographic purification. 1H NMR (CDCl3, 500 MHz): δ 6.58 (s, 1H); 13C NMR (CDCl3, 125 MHz): δ 153.1; HRMS data were recorded.
Acknowledgments
""",
    },
]


class MoleculeTraceV052BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.results = extract_procedures(ARTICLE_TITLE_AND_PROCEDURES)

    def test_engine_version_is_updated(self):
        self.assertEqual(ENGINE_VERSION, "0.6.5")

    def test_article_title_is_not_a_procedure_candidate(self):
        headings = [item["heading"] for item in self.results]
        self.assertFalse(any("Synthesis of Phenolic Compounds" in h for h in headings))

    def test_two_numbered_general_procedures_are_detected(self):
        headings = [item["heading"] for item in self.results]
        self.assertEqual(len(self.results), 2)
        self.assertTrue(any("Mono-Functionalization" in h for h in headings))
        self.assertTrue(any("Bis-Functionalization" in h for h in headings))

    def test_characterization_section_does_not_extend_gpb(self):
        gpb = next(item for item in self.results if "Bis-Functionalization" in item["heading"])
        self.assertEqual(gpb["source_pages"], [7])
        self.assertNotIn("Characterization Data of the Products", gpb["procedure_text"])
        self.assertNotIn("CDCl3", gpb["procedure_text"])

    def test_chromatographic_purification_phrase_is_detected(self):
        gpm = next(item for item in self.results if "Mono-Functionalization" in item["heading"])
        purification = [
            item for item in gpm["evidence"]
            if item["field"] == "purification"
        ]
        self.assertTrue(any("chromatographic purification" in item["matched_text"].lower() for item in purification))

    def test_procedure_evidence_keeps_original_page_location(self):
        for procedure in self.results:
            self.assertEqual(procedure["source_page"], 7)
            self.assertTrue(all(e["source_page"] == 7 for e in procedure["evidence"]))
            self.assertTrue(all(e["source_location"] == "PDF page 7" for e in procedure["evidence"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
