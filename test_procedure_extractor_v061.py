import unittest

from engine.extraction.procedure_extractor import ENGINE_VERSION, FIELD_PATTERNS, extract_procedures


class MoleculeTraceV061BoundaryRegressionTests(unittest.TestCase):
    def test_decimal_equivalents_do_not_terminate_procedure_25(self):
        text = """2.5. Synthesis of complex 4a
A purple suspension of substrate (150 mg, 0.114 mmol, 1.00 equiv.) in benzene (5.0 mL) was
treated with a stock solution of reagent (0.52 mL, 0.285 mmol,
2.50 equiv.) at room temperature and stirred for 14 h. The reaction mixture was
worked-up by removing the solvent under reduced pressure. Drying the residue
gave complex 4a as a yellow powder (119 mg, 62% yield).
Compound 4a is an air-sensitive yellow powder. It can be stored under argon
atmosphere at −30 °C for several months. A sample solution does not decompose
even after 5 hours at 65 °C.
2.6. Synthesis of compound 5
A mixture of substrate and reagent was stirred at room temperature for 2 hours.
"""
        results = extract_procedures([{
            "page": 8, "location": "PDF page 8", "text": text
        }])
        item = next(x for x in results if "2.5" in x["heading"])
        self.assertIn("2.50 equiv.)", item["procedure_text"])
        self.assertIn("stirred for 14 h", item["procedure_text"])
        self.assertIn("62% yield", item["procedure_text"])
        self.assertTrue(item["characterization_text"].startswith("Compound 4a is"))
        self.assertNotIn("65 °C", item["procedure_text"])
        status = {x["field"]: x for x in item["field_status"]}
        self.assertEqual(status["temperature_or_heating"]["status"], "detected")
        char_status = {x["field"]: x for x in item["characterization_field_status"]}
        self.assertEqual(char_status["temperature_or_heating"]["status"], "detected")
        self.assertEqual(char_status["duration"]["status"], "detected")

    def test_wrapped_compound_number_and_decimal_equivalent_do_not_cut_procedure_27(self):
        text = """2.7. Synthesis of compound 6
A mixture of solids 4a (100 mg, 0.06 mmol, 1.00 equiv.) and IMe4 (16 mg, 0.126 mmol,
2.1 equiv.) was treated with THF (3.0 mL) at room temperature and stirred for 5 minutes.
An aliquot was analysed by 1H NMR spectroscopy, which revealed complete
consumption of complex 4a and selective formation of compound
6. The reaction mixture was worked-up by evaporating the solvent to dryness
under reduced pressure, followed by washing with precooled THF/n-pentane.
Drying the residue gave compound 6 as beige powder (90 mg, 78% yield).
Compound 6 is an extremely air-sensitive, amorphous solid. It can be stored
under argon at −30 °C for several weeks. A solid sample exposed to sunlight
for 2 hours does not show decomposition.
1H NMR (500 MHz, THF-d8): δ 7.49 (d, 2H).
3. UV/Vis Spectroscopic Studies
Absorption spectra were recorded.
"""
        results = extract_procedures([{
            "page": 10, "location": "PDF page 10", "text": text
        }])
        item = next(x for x in results if "2.7" in x["heading"])
        self.assertIn("2.1 equiv.)", item["procedure_text"])
        self.assertIn("The reaction mixture was worked-up", item["procedure_text"])
        self.assertIn("78% yield", item["procedure_text"])
        self.assertNotIn("UV/Vis Spectroscopic Studies", item["procedure_text"])
        self.assertTrue(item["characterization_text"].startswith("Compound 6 is"))
        self.assertNotIn("2 hours", item["procedure_text"])
        status = {x["field"]: x for x in item["field_status"]}
        self.assertEqual(status["duration"]["evidence_count"], 1)
        char_status = {x["field"]: x for x in item["characterization_field_status"]}
        self.assertEqual(char_status["duration"]["status"], "detected")


    def test_common_solvents_in_complex_synthesis_are_detected(self):
        text = "The product was washed with benzene, n-pentane and 1,4-dioxane."
        matches = [
            match.group(0).lower()
            for match in FIELD_PATTERNS["solvent_mentions"].finditer(text)
        ]
        self.assertIn("benzene", matches)
        self.assertIn("n-pentane", matches)
        self.assertIn("1,4-dioxane", matches)

    def test_engine_version_is_061(self):
        self.assertEqual(ENGINE_VERSION, "0.6.5")


if __name__ == "__main__":
    unittest.main(verbosity=2)
