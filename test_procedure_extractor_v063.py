import unittest

from engine.extraction.procedure_extractor import extract_procedures


class ExperimentalHeadingAndContextTests(unittest.TestCase):
    def setUp(self):
        self.text = """Results and discussion

The photocatalyst was quenched in a mechanistic experiment. NMR experiments were
performed after adding water and D2O. These are not experimental synthesis steps.

Conclusions

The study describes a photocatalytic approach.

Experimental

A test tube equipped with a magnetic stirrer was charged with potassium
trifluoro(organo)borates 1 (0.2 mmol, 1 equiv.) and N-thionylaniline
(0.2 mmol, 1 equiv.) followed by the addition of Mes-Acr+ (0.002 mmol,
0.01 equiv.) and 1,2-dichloroethane (2 mL) in air; the tube was sealed
and three vacuum/argon cycles were run. The mixture was then irradiated
by using a 12 W white LED tube and stirred at room temperature for
12 hours. Upon completion, the reaction mixture was concentrated under
vacuum and the residue was purified by column chromatography
(petrol ether/EtOAc = 5:1) to give the desired product.

Conﬂicts of interest

There are no conflicts to declare.
"""

    def test_plain_experimental_heading_is_detected_and_bounded(self):
        procedures = extract_procedures([
            {"page": 4, "location": "PDF page 4", "text": self.text}
        ])
        self.assertEqual(len(procedures), 1)
        procedure = procedures[0]
        self.assertEqual(procedure["heading"], "Experimental")
        self.assertEqual(procedure["source_page"], 4)
        self.assertIn("A test tube equipped", procedure["procedure_text"])
        self.assertNotIn("Conclusions", procedure["procedure_text"])
        self.assertNotIn("Conﬂicts of interest", procedure["procedure_text"])
        self.assertNotIn("There are no conflicts", procedure["procedure_text"])
        self.assertNotIn("NMR experiments", procedure["procedure_text"])

    def test_experimental_fields_and_chemical_mentions_are_recovered(self):
        procedure = extract_procedures([
            {"page": 4, "location": "PDF page 4", "text": self.text}
        ])[0]
        evidence = procedure["evidence"]
        fields = {item["field"] for item in evidence}
        matched = {(item["field"], item["matched_text"]) for item in evidence}

        self.assertIn("temperature_or_heating", fields)
        self.assertIn("duration", fields)
        self.assertIn("light_conditions", fields)
        self.assertIn("quantities", fields)
        self.assertIn("atmosphere", fields)
        self.assertIn("gas_handling", fields)
        self.assertIn("solvent_mentions", fields)
        self.assertIn("purification", fields)
        self.assertIn("equipment", fields)
        self.assertIn("workup", fields)
        self.assertIn(("atmosphere", "in air"), matched)
        self.assertIn(("gas_handling", "three vacuum/argon cycles"), matched)
        self.assertIn(("light_conditions", "12 W"), matched)
        self.assertIn(("temperature_or_heating", "room temperature"), matched)
        self.assertIn(("duration", "12 hours"), matched)
        self.assertIn(("solvent_mentions", "petrol ether"), matched)
        self.assertIn(("solvent_mentions", "EtOAc"), matched)

        roles = {item["canonical_name"]: item["contextual_role"] for item in procedure["chemical_entities"]}
        mentions = {item["mention"] for item in procedure["chemical_entities"]}
        self.assertIn("potassium trifluoro(organo)borates", mentions)
        self.assertTrue(any("potassium trifluoro(organo)borates" in name for name in roles))
        self.assertTrue(any("N-thionylaniline" in name for name in roles))
        self.assertTrue(any("Mes-Acr+" in name for name in roles))
        mes_role = next(role for name, role in roles.items() if "Mes-Acr+" in name)
        self.assertIn("photocatalyst", mes_role)

    def test_vacuum_workup_is_not_misclassified_as_reaction_atmosphere(self):
        procedure = extract_procedures([
            {"page": 4, "location": "PDF page 4", "text": self.text}
        ])[0]
        atmosphere_values = [
            item["matched_text"] for item in procedure["evidence"]
            if item["field"] == "atmosphere"
        ]
        self.assertEqual(atmosphere_values, ["in air"])
        self.assertNotIn("under vacuum", atmosphere_values)

    def test_unicode_ligature_in_stop_heading_is_normalized(self):
        procedure = extract_procedures([
            {"page": 4, "location": "PDF page 4", "text": self.text}
        ])[0]
        self.assertNotIn("Conﬂicts", procedure["procedure_text"])
        self.assertNotIn("There are no conflicts", procedure["procedure_text"])


if __name__ == "__main__":
    unittest.main()
