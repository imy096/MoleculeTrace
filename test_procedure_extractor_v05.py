import unittest

from engine.extraction.procedure_extractor import extract_procedures


ARTICLE_STYLE_PROCEDURE = """Experimental Section

General synthesis procedure. The reaction was carried out in a 25 mL high-pressure reactor.
VCHO (20 mmol), HBO2 (0.25 mmol), and TBAB (0.6 mmol) were added to the reactor at
room temperature. The reactor was purged with argon gas three times, followed by two
purges with carbon dioxide. Then, the reactor was pressurized to 14 bar and heated in
an oil bath at 140 °C for 5 hours. After completion, the reactor was cooled to room
temperature followed by gradual release of the pressure. The cyclic carbonate product
was separated and purified by silica gel column chromatography. The structure of the
product was determined by 1H NMR, 13C NMR, IR and MS spectroscopy.
The cyclic carbonate 2a is a known compound, and the characterization data is
consistent with a previous report.
5-Vinylhexahydrobenzo[d][1,3]dioxol-2-one (2a).37 The ratio of two diastereoisomers
is approximately 1:1, 93% yield, colorless oil, 1H NMR (500 MHz, CDCl3) and
13C NMR (101 MHz, CDCl3).
Acknowledgements
The authors acknowledge support.
"""


class MoleculeTraceV05ProcedureTests(unittest.TestCase):
    def setUp(self):
        self.results = extract_procedures([{
            "page": 8,
            "location": "PDF page 8",
            "text": ARTICLE_STYLE_PROCEDURE,
            "extraction_mode": "native_text",
        }])
        self.assertEqual(len(self.results), 1)
        self.item = self.results[0]

    def detected_fields(self):
        return {
            item["field"] for item in self.item["field_status"]
            if item["status"] == "detected"
        }

    def test_inline_general_synthesis_heading_is_recognized(self):
        self.assertEqual(self.item["heading"], "General synthesis procedure")
        self.assertEqual(self.item["detection_method"], "heading_contextual")
        self.assertEqual(self.item["source_pages"], [8])

    def test_pressure_and_gas_purging_are_extracted(self):
        evidence = self.item["evidence"]
        pressure = [x for x in evidence if x["field"] == "pressure"]
        self.assertTrue(any("14 bar" in x["matched_text"] for x in pressure))
        gas = [x["matched_text"].lower() for x in evidence if x["field"] == "gas_handling"]
        self.assertTrue(any("argon" in x for x in gas))
        self.assertTrue(any("carbon dioxide" in x for x in gas))
        self.assertIn("atmosphere", self.detected_fields())

    def test_known_chemical_aliases_are_recognized(self):
        entities = {
            x["canonical_name"] for x in self.item["chemical_entities"]
        }
        self.assertIn("4-vinylcyclohexene oxide", entities)
        self.assertIn("metaboric acid", entities)
        self.assertIn("tetrabutylammonium bromide", entities)
        self.assertIn("carbon dioxide", entities)

    def test_temperature_duration_and_pressure_are_not_confused_with_nmr(self):
        evidence = self.item["evidence"]
        durations = [x["matched_text"] for x in evidence if x["field"] == "duration"]
        temperatures = [x["matched_text"] for x in evidence if x["field"] == "temperature_or_heating"]
        self.assertEqual(durations, ["5 hours"])
        self.assertNotIn("1H", durations)
        self.assertNotIn("13C", temperatures)
        self.assertNotIn("cooled to", temperatures)
        self.assertIn("140 °C", temperatures)

    def test_equipment_volume_is_not_counted_as_reagent_quantity(self):
        evidence = self.item["evidence"]
        quantities = [x["matched_text"] for x in evidence if x["field"] == "quantities"]
        self.assertNotIn("25 mL", quantities)
        self.assertIn("20 mmol", quantities)
        self.assertIn("0.25 mmol", quantities)
        self.assertIn("0.6 mmol", quantities)
        self.assertIn("equipment", self.detected_fields())

    def test_characterization_and_product_yield_are_separated(self):
        self.assertNotIn("93% yield", self.item["procedure_text"])
        self.assertIn("93% yield", self.item["characterization_text"])
        yield_evidence = [x for x in self.item["evidence"] if x["field"] == "yield"]
        self.assertTrue(any(x["source_section"] == "product_characterization" for x in yield_evidence))
        self.assertIn("characterization", self.detected_fields())

    def test_evidence_preserves_source_location_and_quote(self):
        for item in self.item["evidence"]:
            self.assertEqual(item["source_page"], 8)
            self.assertEqual(item["source_location"], "PDF page 8")
            self.assertTrue(item["quote"])

    def test_general_methods_are_linked_but_not_misattributed_to_procedure(self):
        text = """Experimental Section
General. Column chromatography was performed on silica gel using
petroleum ether/ethyl acetate as eluent. NMR spectra were recorded in CDCl3.

General synthesis procedure. VCHO (20 mmol), HBO2 (0.25 mmol) and TBAB
(0.6 mmol) were added to a reactor. The reactor was purged with argon gas,
pressurized to 14 bar and heated at 140 °C for 5 hours. The product was
purified by silica gel column chromatography.
Acknowledgements
"""
        item = extract_procedures([{
            "page": 8, "location": "PDF page 8", "text": text
        }])[0]
        status = {f["field"]: f["status"] for f in item["field_status"]}
        self.assertEqual(status["solvent_mentions"], "not_detected")
        related = item["related_document_context"]
        related_terms = {x["matched_text"].lower() for x in related}
        self.assertIn("petroleum ether", related_terms)
        self.assertIn("ethyl acetate", related_terms)
        self.assertTrue(all(x["source_section"] == "general_methods_context" for x in related))

    def test_candidate_score_is_explicitly_heuristic_not_accuracy(self):
        self.assertIn("not a probability", self.item["score_semantics"])
        self.assertEqual(self.item["quality_score"], self.item["candidate_signal_score"])

    def test_no_candidate_from_literature_review_conditions_only(self):
        pages = [{
            "page": 2,
            "text": (
                "Introduction. Earlier studies used 100 °C and 20 bar for 2 hours. "
                "Other researchers reported 96% yield. 1H NMR was used for analysis. "
                "This article discusses those publications but provides no procedure here."
            ),
        }]
        self.assertEqual(extract_procedures(pages), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
