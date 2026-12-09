import unittest

from engine.chemistry.molecule_intelligence import (
    analyze_molecule_records,
    cluster_molecules,
    extract_molecules_from_segments,
    molecule_records_csv,
    pairwise_similarity,
    parse_structure,
    scaffold_summary,
)


class MolecularIntelligenceTests(unittest.TestCase):
    def test_extracts_labelled_smiles_and_inchi_with_source_locations(self):
        result = extract_molecules_from_segments([
            {"page": 2, "location": "PDF page 2", "text": "SMILES: CCO and InChI=1S/C2H6O/c1-2-3/h3H,2H2,1H3"},
            {"page": 3, "location": "PDF page 3", "text": "Canonical SMILES = OCC"},
        ])
        self.assertEqual(result["valid_occurrences"], 3)
        self.assertEqual(result["unique_molecules"], 1)
        self.assertEqual(result["records"][0]["source_occurrences"], 3)
        self.assertEqual(result["records"][0]["source_locations"], ["PDF page 2", "PDF page 3"])

    def test_invalid_labelled_structure_is_retained_for_review(self):
        result = extract_molecules_from_segments([
            {"page": 1, "text": "SMILES: definitely_not_a_smiles"}
        ])
        self.assertEqual(result["unique_molecules"], 0)
        self.assertEqual(len(result["invalid_candidates"]), 1)

    def test_structure_parser_accepts_smiles_and_inchi(self):
        mol, canonical, fmt = parse_structure("CCO")
        self.assertIsNotNone(mol)
        self.assertEqual(canonical, "CCO")
        self.assertEqual(fmt, "SMILES")
        inchi = "InChI=1S/C2H6O/c1-2-3/h3H,2H2,1H3"
        mol, canonical, fmt = parse_structure(inchi)
        self.assertIsNotNone(mol)
        self.assertEqual(canonical, "CCO")
        self.assertEqual(fmt, "InChI")

    def test_analysis_similarity_clustering_and_scaffold_grouping(self):
        records = [
            {"molecule_id": "A", "canonical_smiles": "CCO"},
            {"molecule_id": "B", "canonical_smiles": "CCCO"},
            {"molecule_id": "C", "canonical_smiles": "c1ccccc1"},
        ]
        analysed = analyze_molecule_records(records)
        self.assertEqual(analysed[0]["formula"], "C2H6O")
        self.assertIn("Alcohol", analysed[0]["functional_groups"])
        pairs = pairwise_similarity(analysed)
        self.assertEqual(len(pairs), 3)
        self.assertGreater(pairs[0]["similarity"], 0.0)
        clusters = cluster_molecules(analysed, similarity_cutoff=0.3)
        self.assertEqual(sum(item["size"] for item in clusters), 3)
        scaffolds = scaffold_summary(analysed)
        self.assertEqual(sum(item["count"] for item in scaffolds), 3)
        csv_bytes = molecule_records_csv(analysed)
        self.assertIn(b"canonical_smiles", csv_bytes)

    def test_similarity_and_clustering_reject_excessive_input(self):
        records = [{"canonical_smiles": "CCO"}] * 251
        with self.assertRaisesRegex(ValueError, "limited to 250"):
            pairwise_similarity(records)
        with self.assertRaisesRegex(ValueError, "limited to 250"):
            cluster_molecules(records)


if __name__ == "__main__":
    unittest.main(verbosity=2)
