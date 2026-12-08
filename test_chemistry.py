import unittest

from engine.chemistry.molecular_tools import analyze_smiles, draw_molecule, draw_molecule_highlighted


class MoleculeTraceChemistryTests(unittest.TestCase):
    def test_ethanol_smiles_returns_expected_formula(self):
        result = analyze_smiles("CCO")
        self.assertTrue(result["valid"])
        self.assertEqual(result["formula"], "C2H6O")
        self.assertEqual(result["canonical_smiles"], "CCO")

    def test_invalid_smiles_is_reported(self):
        result = analyze_smiles("not-a-smiles")
        self.assertFalse(result["valid"])
        self.assertIn("Invalid SMILES", result["error"])

    def test_molecule_drawing_returns_image(self):
        image = draw_molecule("CCO")
        self.assertIsNotNone(image)
        self.assertEqual(image.size, (500, 350))

    def test_extended_drug_discovery_descriptors(self):
        result = analyze_smiles("CCO")
        self.assertEqual(result["rotatable_bonds"], 0)
        self.assertEqual(result["ring_count"], 0)
        self.assertEqual(result["aromatic_ring_count"], 0)
        self.assertEqual(result["formal_charge"], 0)
        self.assertGreaterEqual(result["qed"], 0.0)
        self.assertLessEqual(result["qed"], 1.0)

    def test_molecule_drawing_highlights_valid_atoms(self):
        image = draw_molecule_highlighted("CCO", [0, 1])
        self.assertIsNotNone(image)
        self.assertEqual(image.size, (600, 420))
        self.assertIsNone(draw_molecule_highlighted("invalid-smiles", [0]))

    def test_invalid_smiles_does_not_draw(self):
        self.assertIsNone(draw_molecule("not-a-smiles"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
