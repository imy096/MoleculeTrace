import json
from pathlib import Path
import unittest
from engine.extraction.procedure_extractor import extract_procedures


class SulfinamideDocumentFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture_path = Path(__file__).parent / "tests" / "fixtures" / "sulfinamide_rc2_segments.json"
        cls.fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        cls.procedures = extract_procedures(cls.fixture["segments"])

    def test_one_experimental_section_is_found_on_page_four(self):
        self.assertEqual(len(self.procedures), 1)
        self.assertEqual(self.procedures[0]["heading"], "Experimental")
        self.assertEqual(self.procedures[0]["source_page"], 4)
        self.assertEqual(self.procedures[0]["source_pages"], [4])

    def test_quantity_links_and_source_pages(self):
        structured = self.procedures[0]["structured_experiment"]
        components = {x["mention"]: x for x in structured["reagents_and_components"]}
        self.assertEqual(len(components["potassium trifluoro(organo)borates"]["quantities"]), 2)
        self.assertEqual(len(components["N-thionylaniline"]["quantities"]), 2)
        self.assertEqual(len(components["Mes-Acr+"]["quantities"]), 2)
        self.assertEqual(components["1,2-dichloroethane"]["quantities"][0]["value"], "2")
        for component in components.values():
            self.assertEqual(component["source_page"], 4)
            for amount in component["quantities"]:
                self.assertEqual(amount["source_page"], 4)

    def test_light_atmosphere_purification_and_workup_are_structured(self):
        structured = self.procedures[0]["structured_experiment"]
        self.assertEqual(structured["light_conditions"]["power_w"], "12")
        self.assertEqual(structured["light_conditions"]["source_page"], 4)
        self.assertEqual([x["event"] for x in structured["reaction_sequence"]], [
            "initial_atmosphere", "vessel_sealed", "gas_exchange"
        ])
        self.assertEqual(structured["reaction_sequence"][-1]["source_page"], 4)
        self.assertEqual(structured["purification"][0]["ratio"], ["5", "1"])
        self.assertTrue(any("concentrated under vacuum" in x["operation"] for x in structured["workup_operations"]))


if __name__ == "__main__":
    unittest.main()
