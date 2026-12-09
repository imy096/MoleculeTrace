import unittest

from engine.chemistry.educational_molecule_lab import (
    EDUCATIONAL_MOLECULES,
    analyze_educational_molecule,
    approved_molecule_for_identifier,
    draw_educational_molecule,
    generate_3d_coordinates,
    validate_identifier,
)


class EducationalMoleculeLabTests(unittest.TestCase):
    def test_curated_library_contains_expected_educational_examples(self):
        self.assertGreaterEqual(len(EDUCATIONAL_MOLECULES), 7)
        self.assertIn("Water", EDUCATIONAL_MOLECULES)
        self.assertIn("Glucose", EDUCATIONAL_MOLECULES)

    def test_smiles_and_inchi_validation_for_approved_example(self):
        smiles_result = validate_identifier("O", "SMILES")
        self.assertTrue(smiles_result["valid"])
        self.assertTrue(smiles_result["approved_for_learning_lab"])
        self.assertEqual(smiles_result["approved_name"], "Water")
        inchi_result = validate_identifier(smiles_result["inchi"], "INCHI")
        self.assertTrue(inchi_result["valid"])
        self.assertEqual(inchi_result["approved_name"], "Water")

    def test_valid_but_non_curated_structure_is_not_analysed(self):
        result = validate_identifier("c1ccccc1", "SMILES")
        self.assertTrue(result["valid"])
        self.assertFalse(result["approved_for_learning_lab"])
        self.assertIsNone(approved_molecule_for_identifier("c1ccccc1"))
        with self.assertRaisesRegex(ValueError, "curated educational library"):
            analyze_educational_molecule("Not in the library")

    def test_invalid_smiles_and_inchi_are_rejected(self):
        self.assertFalse(validate_identifier("not-a-smiles", "SMILES")["valid"])
        self.assertFalse(validate_identifier("not-an-inchi", "INCHI")["valid"])

    def test_descriptors_and_functional_groups_are_calculated(self):
        glycine = analyze_educational_molecule("Glycine")
        self.assertEqual(glycine["formula"], "C2H5NO2")
        self.assertGreater(glycine["descriptors"]["molecular_weight_g_mol"], 70)
        groups = {item["group"] for item in glycine["functional_groups"]}
        self.assertIn("Carboxylic acid", groups)
        self.assertIn("Primary amine", groups)
        glucose = analyze_educational_molecule("Glucose")
        self.assertEqual(glucose["formula"], "C6H12O6")
        self.assertIn("Alcohol / hydroxyl", {item["group"] for item in glucose["functional_groups"]})

    def test_atom_bond_and_2d_outputs_are_available(self):
        result = analyze_educational_molecule("Lactic acid")
        self.assertGreater(len(result["atoms"]), 0)
        self.assertGreater(len(result["bonds"]), 0)
        image = draw_educational_molecule("Lactic acid")
        self.assertEqual(image.size, (560, 380))

    def test_3d_coordinates_have_valid_atom_and_bond_geometry(self):
        result = generate_3d_coordinates("Water")
        self.assertEqual(result["atom_count"], 3)
        self.assertEqual(len(result["coordinates"]), result["atom_count"])
        self.assertEqual(result["bond_count"], 2)
        self.assertGreater(result["bonds"][0]["distance_angstrom"], 0.5)
        self.assertLess(result["bonds"][0]["distance_angstrom"], 1.5)

    def test_3d_coordinates_are_generated_for_all_curated_examples(self):
        for name in EDUCATIONAL_MOLECULES:
            with self.subTest(molecule=name):
                result = generate_3d_coordinates(name)
                self.assertGreater(result["atom_count"], 0)
                self.assertEqual(len(result["bonds"]), result["bond_count"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
