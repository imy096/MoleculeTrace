import unittest
from engine.extraction.procedure_extractor import extract_procedures


class MoleculeTraceV051BoundaryTests(unittest.TestCase):
    def test_inline_characterization_sentence_is_split_without_linebreak(self):
        text = (
            "General synthesis procedure. The reaction was carried out in a 25 mL "
            "high-pressure reactor. VCHO (20 mmol), HBO2 (0.25 mmol), and TBAB "
            "(0.6 mmol) were added at room temperature. The reactor was purged "
            "with argon and carbon dioxide, pressurized to 14 bar, and heated "
            "at 140 °C for 5 hours. The product was cooled to room temperature "
            "and purified by silica gel column chromatography. The structure "
            "of the product was determined by 1H NMR, 13C NMR, IR and MS "
            "spectroscopy. The cyclic carbonate 2a is a known compound, and "
            "the characterization data is consistent with a previous report. "
            "5-Vinyl compound (2a). 93% yield, colorless oil, 1H NMR data."
        )
        result = extract_procedures([{"page": 8, "location": "PDF page 8", "text": text}])
        self.assertEqual(len(result), 1)
        item = result[0]
        self.assertIn("The product was cooled", item["procedure_text"])
        self.assertNotIn("The structure of the product was determined by", item["procedure_text"])
        normalized_characterization = " ".join(item["characterization_text"].split())
        normalized_procedure = " ".join(item["procedure_text"].split())
        self.assertIn("The structure of the product was determined by", normalized_characterization)
        self.assertNotIn("The structure of the product was determined by", normalized_procedure)
        self.assertIn("93% yield", item["characterization_text"])
        self.assertNotIn("93% yield", item["procedure_text"])
        char_evidence = [e for e in item["evidence"] if e["field"] == "characterization"]
        self.assertTrue(char_evidence)
        self.assertTrue(all(e["source_section"] == "product_characterization" for e in char_evidence))


    def test_characterization_boundary_survives_pdf_line_wrapping(self):
        text = (
            "General synthesis procedure. A substrate and reagent were mixed, "
            "heated at 140 °C for 5 hours and purified by column chromatography. "
            "The structure of the\nproduct was determined by 1H NMR, 13C NMR, "
            "IR and MS spectroscopy. The compound was isolated in 93% yield."
        )
        result = extract_procedures([{"page": 8, "text": text}])
        self.assertEqual(len(result), 1)
        item = result[0]
        normalized_characterization = " ".join(item["characterization_text"].split())
        normalized_procedure = " ".join(item["procedure_text"].split())
        self.assertIn("The structure of the product was determined by", normalized_characterization)
        self.assertNotIn("The structure of the product was determined by", normalized_procedure)
        self.assertIn("93% yield", item["characterization_text"])

    def test_room_temperature_after_cooling_is_workup_temperature(self):
        text = (
            "General synthesis procedure. A mixture was stirred at room temperature "
            "and heated at 140 °C for 5 hours. The reaction was cooled to room temperature "
            "and filtered to obtain the product."
        )
        result = extract_procedures([{"page": 2, "text": text}])
        self.assertEqual(len(result), 1)
        evidence = result[0]["evidence"]
        reaction_temps = [e["matched_text"] for e in evidence if e["field"] == "temperature_or_heating"]
        workup_temps = [e["matched_text"] for e in evidence if e["field"] == "workup_temperature"]
        workup_ops = [e["matched_text"] for e in evidence if e["field"] == "workup"]
        self.assertEqual(reaction_temps, ["room temperature", "140 °C"])
        self.assertEqual(workup_temps, ["room temperature"])
        self.assertIn("cooled to", workup_ops)

    def test_oil_bath_is_equipment_evidence(self):
        text = (
            "General synthesis procedure. A mixture of substrate and reagent was "
            "heated in an oil bath at 140 °C for 5 hours, then purified by column chromatography."
        )
        result = extract_procedures([{"page": 4, "text": text}])
        self.assertEqual(len(result), 1)
        equipment = [e["matched_text"].lower() for e in result[0]["evidence"] if e["field"] == "equipment"]
        self.assertIn("oil bath", equipment)


if __name__ == "__main__":
    unittest.main(verbosity=2)
