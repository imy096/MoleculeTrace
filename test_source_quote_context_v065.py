import unittest
from engine.extraction.procedure_extractor import (
    ENGINE_VERSION,
    _source_quote_excerpt,
    extract_procedures,
)


class SourceQuoteContextV065Tests(unittest.TestCase):
    def setUp(self):
        self.text = (
            "Experimental\n"
            "A test tube equipped with a magnetic stirrer was charged with "
            "potassium trifluoro(organo)borates 1 (0.2 mmol, 1 equiv.) and "
            "N-thionylaniline (0.2 mmol, 1 equiv.) followed by the addition "
            "of Mes-Acr+ (0.002 mmol, 0.01 equiv.) and 1,2-dichloroethane "
            "(2 mL) in air; the tube was sealed and three vacuum/argon "
            "cycles were run. The mixture was then irradiated by using a "
            "12 W white LED tube and stirred at room temperature for "
            "12 hours. Upon completion of the reaction, the reaction "
            "mixture was concentrated under vacuum and the residue was "
            "purified by column chromatography (petrol ether/EtOAc = "
            "5 : 1) to give the desired products 3–43."
        )
        self.procedure = extract_procedures([{
            "page": 4, "location": "PDF page 4", "text": self.text
        }])[0]
        self.structured = self.procedure["structured_experiment"]

    def test_engine_version_is_065(self):
        self.assertEqual(ENGINE_VERSION, "0.6.5")

    def test_light_quote_preserves_complete_sentence(self):
        quote = self.structured["light_conditions"]["source_quote"]
        self.assertIn("The mixture was then irradiated", quote)
        self.assertIn("for 12 hours.", quote)
        self.assertFalse(self.structured["light_conditions"]["source_quote_truncated"])

    def test_gas_handling_quotes_keep_full_operational_sequence(self):
        for event in self.structured["reaction_sequence"]:
            quote = event["source_quote"]
            self.assertIn("in air", quote)
            self.assertIn("the tube was sealed", quote)
            self.assertIn("three vacuum/argon cycles were run", quote)
            self.assertFalse(event["source_quote_truncated"])

    def test_purification_quote_preserves_ratio_and_sentence_end(self):
        item = self.structured["purification"][0]
        self.assertIn("petrol ether/EtOAc = 5 : 1", item["source_quote"])
        self.assertIn("desired products 3–43.", item["source_quote"])

    def test_workup_quote_preserves_full_sentence(self):
        quote = self.structured["workup_operations"][0]["source_quote"]
        self.assertIn("concentrated under vacuum", quote)
        self.assertIn("purified by column chromatography", quote)
        self.assertIn("desired products 3–43.", quote)

    def test_long_excerpt_is_explicitly_marked_as_truncated(self):
        text = "A very long sentence " + ("containing source words " * 80) + " ends here."
        start = text.index("source words")
        quote, truncated = _source_quote_excerpt(text, start, start + len("source words"), max_chars=180)
        self.assertTrue(truncated)
        self.assertTrue(quote.endswith("…"))
        self.assertLessEqual(len(quote), 182)


if __name__ == "__main__":
    unittest.main()
