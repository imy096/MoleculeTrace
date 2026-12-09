import unittest

from engine.extraction.procedure_extractor import extract_procedures


class MoleculeTraceProcedureSmokeTests(unittest.TestCase):
    def test_representative_synthesis_procedure_extracts_expected_fields(self):
        sample_pages = [{
            "page": 4,
            "location": "PDF page 4",
            "text": """
3.2. General procedure A

To a solution of the starting material (1.0 mmol) in ethanol was added
the reagent (1.2 mmol). The mixture was stirred at 25 °C for 2 hours
under nitrogen. The crude product was purified by column chromatography
to afford the product in 72% yield. Reaction progress was monitored by TLC.
""",
        }]

        procedures = extract_procedures(sample_pages)
        self.assertEqual(len(procedures), 1)
        procedure = procedures[0]
        detected_fields = {
            item["field"] for item in procedure["field_status"]
            if item["status"] == "detected"
        }
        required = {
            "temperature_or_heating", "duration", "yield", "quantities",
            "atmosphere", "solvent_or_reagent_mentions", "purification", "monitoring",
        }
        self.assertFalse(required - detected_fields)
        self.assertTrue(procedure["evidence"])
        self.assertEqual(procedure["source_page"], 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
