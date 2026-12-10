import unittest

import numpy as np

from engine.chemistry.model_selection import (
    AUTO_MODEL,
    CLASSIFIER_NAMES,
    _build_cv_splits,
    _classifier_search_space,
    select_classifier,
)


class ClassifierSelectionTests(unittest.TestCase):
    @staticmethod
    def fixture():
        rng = np.random.default_rng(20261209)
        X = rng.normal(size=(18, 12)).astype(np.float32)
        y = np.asarray([0, 1] * 9, dtype=np.int8)
        groups = np.asarray([f"scaffold_{index:02d}" for index in range(len(y))], dtype=object)
        return X, y, groups

    def test_scaffold_cv_keeps_groups_disjoint_and_classes_present(self):
        _, y, groups = self.fixture()
        splits, strategy, folds = _build_cv_splits(
            y, groups, "scaffold", random_state=17
        )
        self.assertIn("StratifiedGroupKFold", strategy)
        self.assertEqual(folds, 3)
        self.assertEqual(len(splits), 3)
        for train, validation in splits:
            self.assertEqual(len(set(y[train])), 2)
            self.assertEqual(len(set(y[validation])), 2)
            self.assertFalse(set(groups[train]) & set(groups[validation]))

    def test_study_grouped_cv_keeps_publication_components_disjoint(self):
        _, y, groups = self.fixture()
        groups = np.asarray([f"study_component_{index // 2}" for index in range(len(y))], dtype=object)
        splits, strategy, folds = _build_cv_splits(y, groups, "study", random_state=27)
        self.assertIn("study-linked connected components", strategy)
        self.assertEqual(folds, 3)
        for train, validation in splits:
            self.assertEqual(len(set(y[train])), 2)
            self.assertEqual(len(set(y[validation])), 2)
            self.assertFalse(set(groups[train]) & set(groups[validation]))

    def test_similarity_cluster_cv_keeps_groups_disjoint_and_classes_present(self):
        _, y, groups = self.fixture()
        splits, strategy, folds = _build_cv_splits(
            y, groups, "similarity_cluster", random_state=37
        )
        self.assertIn("Morgan similarity clusters", strategy)
        self.assertEqual(folds, 3)
        for train, validation in splits:
            self.assertEqual(len(set(y[train])), 2)
            self.assertEqual(len(set(y[validation])), 2)
            self.assertFalse(set(groups[train]) & set(groups[validation]))

    def test_auto_compares_all_six_families_and_returns_calibrated_model(self):
        X, y, groups = self.fixture()
        model, base_estimator, report = select_classifier(
            AUTO_MODEL,
            X,
            y,
            groups=groups,
            split_strategy="scaffold",
            random_state=17,
        )
        self.assertEqual(
            {row["model"] for row in report["candidate_results"]},
            set(CLASSIFIER_NAMES),
        )
        self.assertEqual(report["selected_model"], report["candidate_results"][0]["model"])
        self.assertEqual(report["cv_folds"], 3)
        self.assertEqual(report["cv_training_rows"], len(y))
        self.assertEqual(report["selection_metric"], "mean cross-validated ROC-AUC")
        self.assertIn("out-of-fold", report["probability_calibration"])
        probabilities = model.predict_proba(X[:3])
        self.assertEqual(probabilities.shape, (3, 2))
        self.assertTrue(np.isfinite(probabilities).all())
        self.assertTrue(hasattr(base_estimator, "fit"))
        for row in report["candidate_results"]:
            self.assertTrue(0.0 <= row["cv_roc_auc_mean"] <= 1.0)
            self.assertGreaterEqual(row["cv_roc_auc_std"], 0.0)
            self.assertIn("best_params", row)

    def test_logistic_search_grid_uses_a_supported_estimator_parameter(self):
        estimator, grid = _classifier_search_space("Logistic Regression", 23)
        parameter_name = next(iter(grid))
        self.assertIn(parameter_name, estimator.get_params(deep=True))
        self.assertIn(parameter_name, {"classifier__C", "classifier__alpha"})
        self.assertEqual(len(grid[parameter_name]), 3)

    def test_manual_selection_tunes_only_requested_family(self):
        X, y, groups = self.fixture()
        model, _, report = select_classifier(
            "Logistic Regression",
            X,
            y,
            groups=groups,
            split_strategy="scaffold",
            random_state=23,
        )
        self.assertEqual(report["selected_model"], "Logistic Regression")
        self.assertEqual([row["model"] for row in report["candidate_results"]], ["Logistic Regression"])
        self.assertEqual(model.predict_proba(X[:2]).shape, (2, 2))

    def test_scaffold_mode_does_not_silently_fall_back_when_groups_are_insufficient(self):
        _, y, _ = self.fixture()
        groups = np.asarray(["one_scaffold"] * len(y), dtype=object)
        with self.assertRaisesRegex(ValueError, "distinct training groups"):
            _build_cv_splits(y, groups, "scaffold", random_state=11)


if __name__ == "__main__":
    unittest.main()
