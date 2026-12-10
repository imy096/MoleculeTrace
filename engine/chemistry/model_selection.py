"""Leakage-aware classifier selection and tuning for MoleculeTrace.

All algorithm selection and hyperparameter search occur inside the development
training partition. Calibration and held-out test partitions are never passed
to this module. The returned probability calibrator is fitted from out-of-fold
training predictions. The separate conformal-calibration partition remains
reserved for conformal thresholds.
"""
from __future__ import annotations

import inspect
from typing import Any

import numpy as np

from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC


AUTO_MODEL = "Auto (compare & tune all)"
CLASSIFIER_NAMES = (
    "Random Forest",
    "Extra Trees",
    "Logistic Regression",
    "Support Vector Machine",
    "HistGradientBoosting",
    "Gradient Boosting",
)


def _logistic_regularization_grid() -> dict[str, list[float]]:
    """Use the supported LogisticRegression regularization API across versions."""
    if "alpha" in inspect.signature(LogisticRegression).parameters:
        # scikit-learn maps alpha = 1 / C.
        return {"classifier__alpha": [10.0, 1.0, 0.1]}
    return {"classifier__C": [0.1, 1.0, 10.0]}


def _classifier_search_space(name: str, random_state: int):
    """Return a reproducible estimator and deliberately compact search grid."""
    if name == "Random Forest":
        return (
            RandomForestClassifier(
                max_features="sqrt",
                class_weight="balanced_subsample",
                random_state=random_state,
                n_jobs=-1,
            ),
            {"n_estimators": [200, 350], "min_samples_leaf": [1, 2]},
        )
    if name == "Extra Trees":
        return (
            ExtraTreesClassifier(
                max_features="sqrt",
                class_weight="balanced",
                random_state=random_state,
                n_jobs=-1,
            ),
            {"n_estimators": [200, 350], "min_samples_leaf": [1, 2]},
        )
    if name == "Logistic Regression":
        return (
            Pipeline([
                ("scale", StandardScaler()),
                ("classifier", LogisticRegression(
                    class_weight="balanced",
                    solver="liblinear",
                    max_iter=3000,
                    random_state=random_state,
                )),
            ]),
            _logistic_regularization_grid(),
        )
    if name == "Support Vector Machine":
        return (
            Pipeline([
                ("scale", StandardScaler()),
                ("classifier", SVC(
                    class_weight="balanced",
                    random_state=random_state,
                )),
            ]),
            {
                "classifier__C": [0.5, 1.0, 2.0],
                "classifier__gamma": ["scale"],
            },
        )
    if name == "HistGradientBoosting":
        return (
            HistGradientBoostingClassifier(
                class_weight="balanced",
                max_iter=200,
                early_stopping=False,
                random_state=random_state,
            ),
            {"learning_rate": [0.05, 0.1], "max_leaf_nodes": [15, 31]},
        )
    if name == "Gradient Boosting":
        return (
            GradientBoostingClassifier(
                n_estimators=150,
                random_state=random_state,
            ),
            {"learning_rate": [0.05, 0.1], "max_depth": [1, 2, 3]},
        )
    raise ValueError(
        f"Unknown model type {name!r}. Choose Auto or one of: {', '.join(CLASSIFIER_NAMES)}."
    )


def _build_cv_splits(
    y: np.ndarray,
    groups: np.ndarray | None,
    split_strategy: str,
    random_state: int,
):
    """Build CV folds with both classes in every train and validation fold."""
    y = np.asarray(y, dtype=np.int8)
    if len(y) < 12 or len(np.unique(y)) != 2:
        raise ValueError(
            "At least 12 training compounds and both endpoint classes are required "
            "for algorithm comparison and tuning."
        )

    class_counts = np.bincount(y, minlength=2)
    if int(class_counts.min()) < 3:
        raise ValueError(
            "At least three training compounds per endpoint class are required "
            "for three-fold algorithm comparison and tuning."
        )
    n_splits = 5 if int(class_counts.min()) >= 10 else 3

    if split_strategy in {"scaffold", "similarity_cluster", "study"}:
        if groups is None:
            raise ValueError("Grouped cross-validation requires scaffold, similarity-cluster or study group labels.")
        groups = np.asarray(groups, dtype=object)
        if len(groups) != len(y):
            raise ValueError("Scaffold group count does not match the training rows.")
        if len(set(groups)) < n_splits:
            raise ValueError(
                f"At least {n_splits} distinct training groups are required for {split_strategy} cross-validation. "
                "Add more chemically diverse data or choose random stratified evaluation explicitly."
            )
        for attempt in range(40):
            splitter = StratifiedGroupKFold(
                n_splits=n_splits,
                shuffle=True,
                random_state=random_state + attempt,
            )
            splits = list(splitter.split(np.zeros((len(y), 1)), y, groups))
            valid = all(
                len(np.unique(y[train])) == 2
                and len(np.unique(y[validation])) == 2
                and not (set(groups[train]) & set(groups[validation]))
                for train, validation in splits
            )
            if valid:
                cv_label = (
                    "StratifiedGroupKFold (Morgan similarity clusters, Tanimoto 0.60)"
                    if split_strategy == "similarity_cluster"
                    else "StratifiedGroupKFold (study-linked connected components)"
                    if split_strategy == "study"
                    else "StratifiedGroupKFold (Bemis–Murcko groups)"
                )
                return splits, cv_label, n_splits
        raise ValueError(
            "Could not create class-complete, group-disjoint cross-validation folds. "
            "The endpoint labels may be concentrated in too few chemical groups. Add data "
            "from more independent groups. Do not silently fall back to random CV."
        )

    if split_strategy != "random_stratified":
        raise ValueError("Split strategy must be scaffold, similarity_cluster, study or random_stratified.")
    splitter = StratifiedKFold(
        n_splits=n_splits,
        shuffle=True,
        random_state=random_state,
    )
    splits = list(splitter.split(np.zeros((len(y), 1)), y))
    return splits, "StratifiedKFold", n_splits


def select_classifier(
    requested_model: str,
    X: np.ndarray,
    y: np.ndarray,
    *,
    groups: np.ndarray | None,
    split_strategy: str,
    random_state: int = 42,
):
    """Compare/tune classifiers and calibrate the selected model without test leakage.

    Returns (calibrated_model, uncalibrated_best_estimator, selection_report).
    Auto mode tunes every supported family. A named mode tunes only that family.
    """
    X = np.asarray(X, dtype=np.float32)
    y = np.asarray(y, dtype=np.int8)
    if X.ndim != 2 or len(X) != len(y):
        raise ValueError("Feature matrix and endpoint labels have incompatible shapes.")
    if not np.isfinite(X).all():
        raise ValueError("The feature matrix contains non-finite values.")

    cv_splits, cv_strategy, n_splits = _build_cv_splits(
        y, groups, split_strategy, random_state
    )
    candidate_names = CLASSIFIER_NAMES if requested_model == AUTO_MODEL else (requested_model,)
    candidate_results: list[dict[str, Any]] = []
    fitted_searches: dict[str, GridSearchCV] = {}
    failures: list[dict[str, str]] = []

    scoring = {
        "roc_auc": "roc_auc",
        "balanced_accuracy": "balanced_accuracy",
        "average_precision": "average_precision",
    }

    for name in candidate_names:
        estimator, parameter_grid = _classifier_search_space(name, random_state)
        search = GridSearchCV(
            estimator=estimator,
            param_grid=parameter_grid,
            scoring=scoring,
            refit="roc_auc",
            cv=cv_splits,
            n_jobs=1,
            error_score="raise",
            return_train_score=False,
        )
        try:
            search.fit(X, y)
        except Exception as exc:
            failures.append({"model": name, "reason": f"{type(exc).__name__}: {exc}"[:500]})
            continue

        best_index = int(search.best_index_)
        candidate_results.append({
            "model": name,
            "cv_roc_auc_mean": float(search.cv_results_["mean_test_roc_auc"][best_index]),
            "cv_roc_auc_std": float(search.cv_results_["std_test_roc_auc"][best_index]),
            "cv_balanced_accuracy_mean": float(
                search.cv_results_["mean_test_balanced_accuracy"][best_index]
            ),
            "cv_average_precision_mean": float(
                search.cv_results_["mean_test_average_precision"][best_index]
            ),
            "best_params": dict(search.best_params_),
        })
        fitted_searches[name] = search

    if not candidate_results:
        details = " | ".join(f"{item['model']}: {item['reason']}" for item in failures)
        raise RuntimeError(f"No classifier completed cross-validated tuning. {details}")

    candidate_results.sort(
        key=lambda item: (
            item["cv_roc_auc_mean"],
            item["cv_balanced_accuracy_mean"],
            -item["cv_roc_auc_std"],
        ),
        reverse=True,
    )
    selected = candidate_results[0]
    selected_search = fitted_searches[selected["model"]]
    best_estimator = selected_search.best_estimator_

    calibrated_model = CalibratedClassifierCV(
        estimator=best_estimator,
        method="sigmoid",
        cv=cv_splits,
        ensemble=False,
    )
    calibrated_model.fit(X, y)

    report = {
        "requested_model": requested_model,
        "selected_model": selected["model"],
        "selection_metric": "mean cross-validated ROC-AUC",
        "cv_strategy": cv_strategy,
        "cv_folds": int(n_splits),
        "cv_training_rows": int(len(y)),
        "candidate_results": candidate_results,
        "failed_candidates": failures,
        "best_params": dict(selected["best_params"]),
        "probability_calibration": (
            "Sigmoid calibration from out-of-fold predictions within the development "
            "training partition. The separate conformal-calibration and held-out test "
            "partitions are not used for model selection or probability calibration."
        ),
        "interpretation_note": (
            "Cross-validation scores are used for algorithm and hyperparameter selection. "
            "They are not unbiased final performance estimates because the best candidate "
            "is selected using these folds. Use the untouched held-out test set and an "
            "independent external dataset for performance assessment."
        ),
    }
    return calibrated_model, best_estimator, report
