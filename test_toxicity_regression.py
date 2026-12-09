import unittest

import numpy as np

from engine.chemistry.toxicity_regression import (
    REGRESSION_MODEL_NAMES,
    _cv_splits,
    _make_three_way_split,
    evaluate_external_regression_dataset,
    predict_regression,
    prepare_regression_dataset,
    train_regression_model,
)
from engine.chemistry.toxicity import morgan_similarity_cluster_groups

SMILES = [
    "CCO", "CCCO", "CCCCO", "CC(C)O", "CCN", "CCCN", "CCCCN",
    "CC(=O)O", "CCC(=O)O", "CCCC(=O)O", "c1ccccc1", "Cc1ccccc1",
    "Oc1ccccc1", "Nc1ccccc1", "Clc1ccccc1", "Brc1ccccc1", "CC(=O)N",
    "CCC(=O)N", "CCOC", "CCCOC", "CCS", "CCCS", "CC#N", "CCC#N",
    "C1CCCCC1", "C1CCCC1", "C1CCOCC1", "c1ccncc1", "c1ccoc1",
    "c1ccsc1", "CC(=O)OCC", "CC(C)C", "CC(C)CC", "CCCCCC",
    "CC(C)CO", "CC(C)CN", "CC(C)C(=O)O", "CC(C)C(=O)N",
    "O=C1CCCCC1", "O=C1CCOCC1", "NCCO", "NCCN", "OCCO", "OCCCO",
    "COC", "COCC", "CCCl", "CCBr", "CCF", "C=CC", "C#CC",
]


def make_rows(smiles_values=None):
    values = smiles_values if smiles_values is not None else SMILES[:30]
    return [
        {"smiles": smiles, "measurement": f"{1.0 + index * 0.17:.4f}"}
        for index, smiles in enumerate(values)
    ]


class QuantitativeRegressionTests(unittest.TestCase):
    def test_numeric_curation_replicates_and_log10(self):
        rows = make_rows()
        rows.extend([
            {"smiles": "OCC", "measurement": "1.4"},
            {"smiles": "not-a-smiles", "measurement": "2.0"},
            {"smiles": "CCN", "measurement": "not reported"},
            {"smiles": "CCCl", "measurement": "-1"},
        ])
        prepared = prepare_regression_dataset(
            rows, "smiles", "measurement", target_transform="log10"
        )
        self.assertEqual(len(prepared["records"]), 30)
        self.assertEqual(prepared["target_transform"], "log10")
        self.assertEqual(prepared["counts"]["replicate_rows_collapsed"], 1)
        self.assertGreaterEqual(prepared["counts"]["invalid_smiles"], 1)
        self.assertGreaterEqual(prepared["counts"]["invalid_numeric_values"], 1)
        self.assertGreaterEqual(prepared["counts"]["nonpositive_values_for_log10"], 1)
        replicate = next(row for row in prepared["records"] if row["canonical_smiles"] == "CCO")
        self.assertEqual(replicate["replicate_count"], 2)
        self.assertTrue(np.isfinite(replicate["target"]))
        self.assertAlmostEqual(replicate["target"], np.log10(replicate["raw_target"]), places=12)

    def test_auto_compares_six_regressors_and_predicts_with_interval(self):
        prepared = prepare_regression_dataset(make_rows(), "smiles", "measurement")
        bundle = train_regression_model(
            prepared,
            endpoint_name="Synthetic software-test endpoint",
            endpoint_definition="Synthetic values used only to test software paths.",
            units="arbitrary test units",
            data_source="Unit-test fixture; not experimental evidence.",
            split_strategy="random",
            model_type="Auto (compare & tune all)",
            test_size=0.2,
            calibration_size=0.15,
            conformal_alpha=0.2,
            random_state=20261209,
        )
        self.assertEqual(
            {row["model"] for row in bundle["model_selection"]["candidate_results"]},
            set(REGRESSION_MODEL_NAMES),
        )
        self.assertIn("mae", bundle["metrics"])
        self.assertIn("rmse", bundle["metrics"])
        self.assertIn("r2", bundle["metrics"])
        self.assertIn("spearman_r", bundle["metrics"])
        self.assertIn("mae", bundle["baseline_metrics"])
        result = predict_regression(bundle, "CCO")
        self.assertTrue(result["valid"])
        self.assertEqual(result["units"], "arbitrary test units")
        self.assertTrue(np.isfinite(result["predicted_value"]))
        self.assertIn("nearest_training_similarity", result)
        self.assertIn("training_similarity_reference_p05", result)
        self.assertIn("applicability_domain_screen", result)
        self.assertIsNotNone(bundle["applicability_domain"]["p05"])
        self.assertIn("warning", result)

    def test_similarity_cluster_regression_trains_with_grouped_cv(self):
        prepared = prepare_regression_dataset(make_rows(SMILES), "smiles", "measurement")
        bundle = train_regression_model(
            prepared,
            endpoint_name="Synthetic software-test cluster endpoint",
            endpoint_definition="Synthetic values used only to test software paths.",
            units="arbitrary test units",
            data_source="Unit-test fixture; not experimental evidence.",
            split_strategy="similarity_cluster",
            model_type="Elastic Net",
            test_size=0.2,
            calibration_size=0.15,
            conformal_alpha=0.2,
            random_state=41,
        )
        self.assertIn("Morgan radius-2 Butina clusters", bundle["split_grouping_method"])
        self.assertIn("Morgan similarity clusters", bundle["model_selection"]["cv_strategy"])
        self.assertFalse(set(bundle["train_split_groups"]) & set(bundle["calibration_split_groups"]))
        self.assertFalse(set(bundle["train_split_groups"]) & set(bundle["test_split_groups"]))
        self.assertFalse(set(bundle["calibration_split_groups"]) & set(bundle["test_split_groups"]))

    def test_log10_metrics_are_also_reported_in_original_units(self):
        prepared = prepare_regression_dataset(
            make_rows(), "smiles", "measurement", target_transform="log10"
        )
        bundle = train_regression_model(
            prepared,
            endpoint_name="Synthetic software-test log endpoint",
            endpoint_definition="Synthetic values used only to test software paths.",
            units="arbitrary test units",
            data_source="Unit-test fixture; not experimental evidence.",
            split_strategy="random",
            model_type="Elastic Net",
            test_size=0.2,
            calibration_size=0.15,
            conformal_alpha=0.2,
            random_state=29,
        )
        self.assertEqual(bundle["metric_scale"], "log10-transformed measurement")
        self.assertIn("mae", bundle["metrics"])
        self.assertIn("mae", bundle["metrics_original_scale"])
        self.assertEqual(bundle["metrics"]["n"], bundle["metrics_original_scale"]["n"])
        self.assertIn("mean_interval_width_original_scale", bundle["conformal_interval"])
        self.assertTrue(all(row["observed_value"] > 0 for row in bundle["test_predictions"]))
        self.assertTrue(all(row["predicted_value"] > 0 for row in bundle["test_predictions"]))

    def test_similarity_cluster_groups_are_deterministic_and_disjoint(self):
        from rdkit import Chem

        molecules = [Chem.MolFromSmiles(value) for value in ("CCO", "OCC", "c1ccccc1", "c1ccccc1")]
        groups = morgan_similarity_cluster_groups(molecules, similarity_threshold=0.60)
        self.assertEqual(groups[0], groups[1])
        self.assertEqual(groups[2], groups[3])
        self.assertNotEqual(groups[0], groups[2])
        y = np.linspace(0.1, 3.0, 30)
        synthetic_groups = np.asarray([f"group-{i // 2}" for i in range(len(y))], dtype=object)
        train, calibration, test = _make_three_way_split(
            y, synthetic_groups, "similarity_cluster", 0.2, 0.2, 31
        )
        train_groups = set(synthetic_groups[train])
        calibration_groups = set(synthetic_groups[calibration])
        test_groups = set(synthetic_groups[test])
        self.assertFalse(train_groups & calibration_groups)
        self.assertFalse(train_groups & test_groups)
        self.assertFalse(calibration_groups & test_groups)
        train_cv, cv_name, folds = _cv_splits(
            y[train], synthetic_groups[train], "similarity_cluster", random_state=31
        )
        self.assertIn("Morgan similarity clusters", cv_name)
        self.assertEqual(folds, 3)
        for cv_train, cv_valid in train_cv:
            self.assertFalse(
                set(synthetic_groups[train][cv_train])
                & set(synthetic_groups[train][cv_valid])
            )

    def test_invalid_structure_and_invalid_units_are_rejected(self):
        prepared = prepare_regression_dataset(make_rows(), "smiles", "measurement")
        bundle = train_regression_model(
            prepared,
            endpoint_name="Test endpoint",
            units="unit",
            split_strategy="random",
            model_type="Elastic Net",
            test_size=0.2,
            calibration_size=0.15,
            conformal_alpha=0.2,
        )
        result = predict_regression(bundle, "invalid-smiles")
        self.assertFalse(result["valid"])
        with self.assertRaisesRegex(ValueError, "Specify the measurement units"):
            train_regression_model(
                prepared, endpoint_name="Test endpoint", units=" ",
                split_strategy="random", model_type="Elastic Net"
            )

    def test_external_validation_excludes_development_overlap(self):
        prepared = prepare_regression_dataset(make_rows(SMILES[:30]), "smiles", "measurement")
        bundle = train_regression_model(
            prepared,
            endpoint_name="Test endpoint",
            units="test units",
            split_strategy="random",
            model_type="Elastic Net",
            test_size=0.2,
            calibration_size=0.15,
            conformal_alpha=0.2,
            random_state=17,
        )
        external_rows = make_rows(SMILES[30:35])
        external_rows.append({"smiles": "OCC", "measurement": "3.0"})
        result = evaluate_external_regression_dataset(
            bundle,
            external_rows,
            "smiles",
            "measurement",
            data_source="Independent synthetic software-test fixture.",
        )
        self.assertEqual(result["counts"]["external_unique_compounds"], 5)
        self.assertEqual(result["counts"]["overlap_excluded"], 1)
        self.assertEqual(result["metrics"]["n"], 5)
        self.assertEqual(result["target_transform"], "none")
        self.assertIn("study-", result["interpretation_note"])
        self.assertIn("metrics_original_scale", result)
        self.assertIn("nearest_training_similarity_summary", result)
        self.assertIn("external_compounds_sharing_development_scaffold", result["counts"])


if __name__ == "__main__":
    unittest.main()
