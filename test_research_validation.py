import unittest

from engine.chemistry.research_validation import audit_research_dataset


class ResearchDatasetAuditTests(unittest.TestCase):
    def test_binary_audit_detects_structure_aliases_conflicts_and_cross_study_overlap(self):
        rows = [
            {"smiles": "CCO", "label": "positive", "study": "S1", "assay": "Ames-A", "source": "DOI:1"},
            {"smiles": "OCC", "label": "negative", "study": "S2", "assay": "Ames-A", "source": "DOI:2"},
            {"smiles": "CCN", "label": "negative", "study": "S1", "assay": "Ames-A", "source": "DOI:1"},
        ]
        result = audit_research_dataset(
            rows, "smiles", "label", endpoint_type="binary",
            study_column="study", assay_column="assay", source_column="source",
        )
        counts = result["counts"]
        self.assertEqual(counts["input_rows"], 3)
        self.assertEqual(counts["valid_rows"], 3)
        self.assertEqual(counts["unique_compounds"], 2)
        self.assertEqual(counts["duplicate_structure_rows"], 1)
        self.assertEqual(counts["compounds_in_multiple_studies"], 1)
        self.assertEqual(counts["compounds_with_conflicting_binary_labels"], 1)
        self.assertEqual(counts["unique_studies"], 2)
        self.assertEqual(result["status"], "review_required")
        self.assertTrue(any("random splitting" in item for item in result["warnings"]))

    def test_continuous_audit_flags_non_numeric_values_and_mixed_units(self):
        rows = [
            {"smiles": "CCO", "value": "1.2", "study": "S1", "unit": "uM", "source": "DOI:1"},
            {"smiles": "CCN", "value": "2,4", "study": "S1", "unit": "mg/L", "source": "DOI:1"},
            {"smiles": "CCC", "value": "not reported", "study": "S2", "unit": "uM", "source": "DOI:2"},
        ]
        result = audit_research_dataset(
            rows, "smiles", "value", endpoint_type="continuous",
            study_column="study", unit_column="unit", source_column="source",
        )
        counts = result["counts"]
        self.assertEqual(counts["valid_rows"], 2)
        self.assertEqual(counts["invalid_numeric_endpoint"], 1)
        self.assertEqual(counts["unique_units"], 2)
        self.assertTrue(any("convert and document units" in item for item in result["warnings"]))

    def test_missing_and_invalid_structures_are_counted(self):
        rows = [
            {"smiles": "", "label": "1"},
            {"smiles": "not-a-smiles", "label": "0"},
            {"smiles": "CCO", "label": ""},
        ]
        result = audit_research_dataset(rows, "smiles", "label")
        self.assertEqual(result["counts"]["missing_smiles"], 1)
        self.assertEqual(result["counts"]["invalid_smiles"], 1)
        self.assertEqual(result["counts"]["missing_endpoint"], 1)
        self.assertEqual(result["counts"]["valid_rows"], 0)
        self.assertEqual(result["status"], "review_required")

    def test_selected_metadata_column_must_exist(self):
        with self.assertRaisesRegex(ValueError, "Selected audit column"):
            audit_research_dataset(
                [{"smiles": "CCO", "label": "1"}],
                "smiles", "label", study_column="publication_id",
            )

    def test_audit_never_certifies_scientific_validity(self):
        result = audit_research_dataset(
            [{"smiles": "CCO", "label": "positive", "study": "S1", "source": "DOI:1"}],
            "smiles", "label", study_column="study", source_column="source",
        )
        self.assertIn("does not establish", result["interpretation"])
        self.assertNotEqual(result["status"], "scientifically_validated")


if __name__ == "__main__":
    unittest.main()
