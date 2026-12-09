import unittest
from engine.extraction.procedure_extractor import ENGINE_VERSION, extract_procedures


class StructuredExperimentalExtractionV064Tests(unittest.TestCase):
    def setUp(self):
        self.text = """Experimental
A test tube equipped with a magnetic stirrer was charged with potassium trifluoro(organo)borates 1 (0.2 mmol, 1 equiv.) and N-thionylaniline (0.2 mmol, 1 equiv.) followed by the addition of Mes-Acr+ (0.002 mmol, 0.01 equiv.) and 1,2-dichloroethane (2 mL) in air; the tube was sealed and three vacuum/argon cycles were run. The mixture was then irradiated by using a 12 W white LED tube and stirred at room temperature for 12 hours. Upon completion of the reaction, the reaction mixture was concentrated under vacuum and the residue was purified by column chromatography (petrol ether/EtOAc = 5 : 1) to give the desired products 3–43.
Conflicts of interest
There are no conflicts to declare."""
        self.procedure = extract_procedures([
            {"page": 4, "location": "PDF page 4", "text": self.text}
        ])[0]

    def test_engine_version(self):
        self.assertEqual(ENGINE_VERSION, "0.6.5")

    def test_quantity_association_is_conservative_and_correct(self):
        data = self.procedure["structured_experiment"]
        by_name = {item["mention"]: item for item in data["reagents_and_components"]}
        self.assertEqual(
            [(x["value"], x["unit"], x["kind"]) for x in by_name["potassium trifluoro(organo)borates"]["quantities"]],
            [("0.2", "mmol", "amount_or_mass"), ("1", "equiv", "equivalents")],
        )
        self.assertEqual(
            [(x["value"], x["unit"]) for x in by_name["N-thionylaniline"]["quantities"]],
            [("0.2", "mmol"), ("1", "equiv")],
        )
        self.assertEqual(
            [(x["value"], x["unit"]) for x in by_name["Mes-Acr+"]["quantities"]],
            [("0.002", "mmol"), ("0.01", "equiv")],
        )
        self.assertEqual(
            [(x["value"], x["unit"], x["kind"]) for x in by_name["1,2-dichloroethane"]["quantities"]],
            [("2", "mL", "volume")],
        )

    def test_light_condition_is_combined(self):
        light = self.procedure["structured_experiment"]["light_conditions"]
        self.assertEqual(light["power_w"], "12")
        self.assertEqual(light["source"].lower(), "white led tube")
        self.assertIn("irradiated", light["source_quote"].lower())

    def test_atmosphere_and_gas_exchange_are_ordered_not_collapsed(self):
        sequence = self.procedure["structured_experiment"]["reaction_sequence"]
        events = [x["event"] for x in sequence]
        self.assertEqual(events, ["initial_atmosphere", "vessel_sealed", "gas_exchange"])
        self.assertEqual(sequence[0]["matched_text"].lower(), "in air")
        self.assertIn("three vacuum/argon cycles", sequence[2]["matched_text"].lower())

    def test_purification_eluent_and_ratio_are_parsed(self):
        item = self.procedure["structured_experiment"]["purification"][0]
        self.assertEqual(item["method"].lower(), "column chromatography")
        self.assertEqual(item["eluent_components"], ["petrol ether", "EtOAc"])
        self.assertEqual(item["ratio"], ["5", "1"])

    def test_workup_preserves_vacuum_concentration(self):
        workup = self.procedure["structured_experiment"]["workup_operations"]
        self.assertTrue(any("concentrated under vacuum" in x["operation"].lower() for x in workup))

    def test_source_locations_are_retained(self):
        data = self.procedure["structured_experiment"]
        for item in data["reagents_and_components"]:
            self.assertEqual(item["source_page"], 4)
            self.assertEqual(item["source_location"], "PDF page 4")


if __name__ == "__main__":
    unittest.main()
