"""Endpoint-specific quantitative QSAR regression for MoleculeTrace.

Researchers supply experimental measurements for one harmonized endpoint and
assay context. This module never ships labels or a universal toxicity model.
It compares models using development-training-only cross-validation, reserves
separate calibration and test partitions, and reports uncertainty and chemical
similarity limitations alongside every prediction.
"""
from __future__ import annotations

import csv
import io
import math
from collections import defaultdict
from typing import Any

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem.Scaffolds import MurckoScaffold
from rdkit.Chem.rdFingerprintGenerator import GetMorganGenerator
from scipy.stats import spearmanr
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import (
    ExtraTreesRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import ElasticNet
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, GroupKFold, KFold, GroupShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from engine.chemistry.toxicity import morgan_similarity_cluster_groups
from sklearn.svm import SVR

from engine.chemistry.toxicity import featurize_molecules

REGRESSION_AUTO_MODEL = "Auto (compare & tune all)"
REGRESSION_MODEL_NAMES = (
    "Random Forest Regressor",
    "Extra Trees Regressor",
    "Gradient Boosting Regressor",
    "HistGradientBoosting Regressor",
    "Support Vector Regression",
    "Elastic Net",
)
_MORGAN = GetMorganGenerator(radius=2, fpSize=2048)
FEATURE_COUNT = 2058


def _parse_number(value: Any) -> float | None:
    text = str(value if value is not None else "").strip().replace(",", ".")
    if not text:
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _scaffold_key(molecule, canonical: str) -> str:
    scaffold = MurckoScaffold.GetScaffoldForMol(molecule)
    if scaffold is None or scaffold.GetNumAtoms() == 0:
        return f"ACYCLIC::{canonical}"
    return Chem.MolToSmiles(scaffold, canonical=True, isomericSmiles=True)


def prepare_regression_dataset(
    rows: list[dict[str, Any]],
    smiles_column: str,
    value_column: str,
    *,
    target_transform: str = "none",
    minimum_compounds: int = 24,
    minimum_scaffolds: int = 4,
) -> dict[str, Any]:
    """Curate one continuous endpoint. Same-structure replicates are summarized by median."""
    if not rows:
        raise ValueError("No regression dataset rows were supplied.")
    if smiles_column == value_column:
        raise ValueError("The SMILES and numeric endpoint columns must be different.")
    if target_transform not in {"none", "log10"}:
        raise ValueError("Target transform must be 'none' or 'log10'.")
    missing = {smiles_column, value_column} - set(rows[0])
    if missing:
        raise ValueError(f"Missing selected CSV column(s): {', '.join(sorted(missing))}")

    counts = defaultdict(int)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row_number, row in enumerate(rows, start=2):
        smiles = str(row.get(smiles_column, "") or "").strip()
        if not smiles:
            counts["missing_smiles"] += 1
            continue
        molecule = Chem.MolFromSmiles(smiles)
        if molecule is None:
            counts["invalid_smiles"] += 1
            continue
        raw_value = _parse_number(row.get(value_column))
        if raw_value is None:
            counts["invalid_numeric_values"] += 1
            continue
        if target_transform == "log10":
            if raw_value <= 0:
                counts["nonpositive_values_for_log10"] += 1
                continue
            value = math.log10(raw_value)
        else:
            value = raw_value
        canonical = Chem.MolToSmiles(molecule, canonical=True, isomericSmiles=True)
        grouped[canonical].append({
            "row_number": row_number,
            "original_smiles": smiles,
            "canonical_smiles": canonical,
            "molecule": molecule,
            "target": float(value),
            "raw_target": float(raw_value),
            "scaffold": _scaffold_key(molecule, canonical),
        })

    records = []
    for canonical, replicates in grouped.items():
        values = np.asarray([item["target"] for item in replicates], dtype=float)
        raw_values = np.asarray([item["raw_target"] for item in replicates], dtype=float)
        first = replicates[0]
        raw_median = float(np.median(raw_values))
        model_median = math.log10(raw_median) if target_transform == "log10" else raw_median
        records.append({
            **first,
            "target": float(model_median),
            "raw_target": raw_median,
            "replicate_count": int(len(values)),
            "replicate_min": float(np.min(raw_values)),
            "replicate_max": float(np.max(raw_values)),
            "replicate_sd": float(np.std(raw_values, ddof=1)) if len(raw_values) > 1 else 0.0,
            "replicate_sd_model_scale": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0,
        })
        counts["replicate_rows_collapsed"] += max(0, len(replicates) - 1)

    records.sort(key=lambda item: item["row_number"])
    counts["input_rows"] = len(rows)
    counts["valid_unique_compounds"] = len(records)
    counts["unique_scaffolds"] = len({item["scaffold"] for item in records})
    counts["replicate_compounds"] = sum(item["replicate_count"] > 1 for item in records)
    if len(records) < int(minimum_compounds):
        raise ValueError(
            f"Only {len(records)} valid unique compounds remain. At least {int(minimum_compounds)} are required."
        )
    if len({item["scaffold"] for item in records}) < int(minimum_scaffolds):
        raise ValueError(
            f"At least {int(minimum_scaffolds)} distinct scaffold groups are required."
        )
    return {
        "records": records,
        "counts": dict(counts),
        "smiles_column": smiles_column,
        "value_column": value_column,
        "target_transform": target_transform,
    }


def _make_three_way_split(
    y: np.ndarray,
    groups: np.ndarray,
    strategy: str,
    test_size: float,
    calibration_size: float,
    seed: int,
):
    if not 0.05 <= test_size <= 0.4 or not 0.05 <= calibration_size <= 0.3:
        raise ValueError("Test and calibration fractions must each be between 0.05 and 0.40/0.30.")
    if test_size + calibration_size >= 0.6:
        raise ValueError("The combined test and calibration fractions must be below 0.60.")
    indices = np.arange(len(y))
    if strategy == "random":
        train_cal, test = train_test_split(indices, test_size=test_size, random_state=seed)
        relative_cal = calibration_size / (1.0 - test_size)
        train, calibration = train_test_split(
            train_cal, test_size=relative_cal, random_state=seed + 1
        )
        return train, calibration, test
    if strategy not in {"scaffold", "similarity_cluster"}:
        raise ValueError("Split strategy must be 'scaffold', 'similarity_cluster' or 'random'.")
    if len(set(groups)) < 4:
        group_name = "Morgan similarity clusters" if strategy == "similarity_cluster" else "Bemis–Murcko scaffold groups"
        raise ValueError(f"At least four distinct {group_name} are required for a three-way split.")

    relative_cal = calibration_size / (1.0 - test_size)
    candidates = []
    outer = GroupShuffleSplit(n_splits=80, test_size=test_size, random_state=seed)
    for train_cal, test in outer.split(indices, y, groups):
        inner = GroupShuffleSplit(n_splits=80, test_size=relative_cal, random_state=seed + 1)
        for train_rel, calibration_rel in inner.split(
            train_cal, y[train_cal], groups[train_cal]
        ):
            train = train_cal[train_rel]
            calibration = train_cal[calibration_rel]
            train_groups = set(groups[train])
            calibration_groups = set(groups[calibration])
            test_groups = set(groups[test])
            if train_groups & calibration_groups or train_groups & test_groups or calibration_groups & test_groups:
                continue
            if len(train) < 15 or len(calibration) < 5 or len(test) < 5:
                continue
            score = (
                abs(len(test) / len(y) - test_size)
                + abs(len(calibration) / len(y) - calibration_size)
            )
            candidates.append((score, train, calibration, test))
    if not candidates:
        raise ValueError(
            "Could not create disjoint grouped training/calibration/test partitions. "
            "Add more compounds across independent chemical groups or explicitly choose random evaluation."
        )
    _, train, calibration, test = min(candidates, key=lambda item: item[0])
    return train, calibration, test


def _regressor_search_space(name: str, seed: int):
    if name == "Random Forest Regressor":
        return RandomForestRegressor(random_state=seed, n_jobs=-1), {
            "n_estimators": [200, 350], "min_samples_leaf": [1, 2], "max_features": ["sqrt", 0.5]
        }
    if name == "Extra Trees Regressor":
        return ExtraTreesRegressor(random_state=seed, n_jobs=-1), {
            "n_estimators": [200, 350], "min_samples_leaf": [1, 2], "max_features": ["sqrt", 0.5]
        }
    if name == "Gradient Boosting Regressor":
        return GradientBoostingRegressor(random_state=seed), {
            "n_estimators": [100, 200], "learning_rate": [0.03, 0.1], "max_depth": [1, 2]
        }
    if name == "HistGradientBoosting Regressor":
        return HistGradientBoostingRegressor(random_state=seed, early_stopping=False), {
            "max_iter": [100, 200], "learning_rate": [0.03, 0.1], "l2_regularization": [0.0, 0.1]
        }
    if name == "Support Vector Regression":
        return Pipeline([("scale", StandardScaler()), ("regressor", SVR(kernel="rbf"))]), {
            "regressor__C": [1.0, 10.0], "regressor__epsilon": [0.1, 0.2], "regressor__gamma": ["scale"]
        }
    if name == "Elastic Net":
        return Pipeline([("scale", StandardScaler()), ("regressor", ElasticNet(max_iter=10000, random_state=seed))]), {
            "regressor__alpha": [0.01, 0.1, 1.0], "regressor__l1_ratio": [0.1, 0.5, 0.9]
        }
    raise ValueError(f"Unsupported regression model: {name}")


def _training_similarity_reference(fingerprints, *, random_state: int = 42) -> dict[str, Any]:
    """Describe leave-one-out nearest-neighbour support within the training set.

    The fifth percentile is a dataset-specific screening reference, not a
    validated applicability-domain boundary or a guarantee of prediction quality.
    """
    if len(fingerprints) < 2:
        return {"n": 0, "p05": None, "median": None, "method": "insufficient training structures"}
    indices = np.arange(len(fingerprints))
    if len(indices) > 2000:
        rng = np.random.default_rng(random_state)
        indices = np.sort(rng.choice(indices, size=2000, replace=False))
    nearest = []
    for index in indices:
        candidates = fingerprints[:int(index)] + fingerprints[int(index) + 1:]
        similarities = DataStructs.BulkTanimotoSimilarity(fingerprints[int(index)], candidates)
        if similarities:
            nearest.append(float(max(similarities)))
    if not nearest:
        return {"n": 0, "p05": None, "median": None, "method": "no leave-one-out neighbours"}
    return {
        "n": int(len(nearest)),
        "p05": float(np.quantile(nearest, 0.05)),
        "median": float(np.median(nearest)),
        "method": "leave-one-out nearest Morgan radius-2 Tanimoto similarity within the training partition",
        "interpretation": "Dataset-specific screening reference only. Not a validated applicability-domain boundary.",
    }


def _inverse_target_transform(values, target_transform: str) -> np.ndarray:
    """Return model predictions in original measurement units without silent clipping."""
    array = np.asarray(values, dtype=float)
    if target_transform == "none":
        return array
    if target_transform != "log10":
        raise ValueError("Unsupported regression target transform.")
    maximum_log10 = math.log10(np.finfo(np.float64).max)
    if np.any(array > maximum_log10):
        raise ValueError("A predicted value exceeds the numeric range of the original measurement scale.")
    with np.errstate(over="raise", invalid="raise", under="ignore"):
        return np.power(10.0, array)


def _regression_metrics(y_true: np.ndarray, predicted: np.ndarray) -> dict[str, Any]:
    y_true = np.asarray(y_true, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    rmse = float(np.sqrt(mean_squared_error(y_true, predicted)))
    rho = (
        spearmanr(y_true, predicted).statistic
        if len(y_true) >= 3 and len(np.unique(y_true)) > 1 and len(np.unique(predicted)) > 1
        else None
    )
    return {
        "n": int(len(y_true)),
        "mae": float(mean_absolute_error(y_true, predicted)),
        "rmse": rmse,
        "r2": float(r2_score(y_true, predicted)) if len(y_true) >= 2 else None,
        "spearman_r": float(rho) if rho is not None and math.isfinite(float(rho)) else None,
        "median_absolute_error": float(np.median(np.abs(y_true - predicted))),
    }


def _conformal_residual_quantile(y_true: np.ndarray, predicted: np.ndarray, alpha: float):
    residuals = np.sort(np.abs(np.asarray(y_true, dtype=float) - np.asarray(predicted, dtype=float)))
    if not 0.01 <= alpha <= 0.5:
        raise ValueError("Conformal alpha must be between 0.01 and 0.50.")
    rank = int(math.ceil((len(residuals) + 1) * (1.0 - alpha)))
    return None if rank > len(residuals) else float(residuals[rank - 1])


def _cv_splits(y: np.ndarray, groups: np.ndarray, strategy: str, random_state: int = 42):
    n_splits = 5 if len(y) >= 40 else 3
    if strategy in {"scaffold", "similarity_cluster"}:
        if len(set(groups)) < n_splits:
            raise ValueError(f"At least {n_splits} training chemical groups are required for grouped regression CV.")
        splitter = GroupKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
        splits = list(splitter.split(np.zeros((len(y), 1)), y, groups))
        cv_name = (
            "GroupKFold (Morgan similarity clusters, Tanimoto 0.60)"
            if strategy == "similarity_cluster"
            else "GroupKFold (Bemis–Murcko groups)"
        )
    elif strategy == "random":
        splitter = KFold(n_splits=n_splits, shuffle=True, random_state=random_state)
        splits = list(splitter.split(np.zeros((len(y), 1)), y))
        cv_name = "KFold"
    else:
        raise ValueError("Regression CV strategy must be scaffold, similarity_cluster or random.")
    if any(len(train) < 5 or len(valid) < 2 for train, valid in splits):
        raise ValueError("Insufficient rows for regression cross-validation.")
    return splits, cv_name, n_splits


def train_regression_model(
    prepared: dict[str, Any],
    *,
    endpoint_name: str,
    units: str,
    endpoint_definition: str = "",
    data_source: str = "",
    split_strategy: str = "scaffold",
    model_type: str = REGRESSION_AUTO_MODEL,
    test_size: float = 0.2,
    calibration_size: float = 0.15,
    conformal_alpha: float = 0.1,
    random_state: int = 42,
) -> dict[str, Any]:
    """Compare and tune endpoint regressors using only the development training partition."""
    if model_type != REGRESSION_AUTO_MODEL and model_type not in REGRESSION_MODEL_NAMES:
        raise ValueError("Choose Auto or one of the supported regression algorithms.")
    if not str(units).strip():
        raise ValueError("Specify the measurement units. Values are never unit-converted automatically.")
    records = prepared["records"]
    y = np.asarray([item["target"] for item in records], dtype=float)
    scaffold_groups = np.asarray([item["scaffold"] for item in records], dtype=object)
    if split_strategy == "similarity_cluster":
        split_groups = np.asarray(
            morgan_similarity_cluster_groups(item["molecule"] for item in records),
            dtype=object,
        )
    elif split_strategy in {"scaffold", "random"}:
        split_groups = scaffold_groups
    else:
        raise ValueError("Regression split strategy must be scaffold, similarity_cluster or random.")
    X = featurize_molecules(item["molecule"] for item in records)
    train_idx, calibration_idx, test_idx = _make_three_way_split(
        y, split_groups, split_strategy, float(test_size), float(calibration_size), int(random_state)
    )
    X_train, y_train, groups_train = X[train_idx], y[train_idx], split_groups[train_idx]
    cv, cv_name, folds = _cv_splits(y_train, groups_train, split_strategy, int(random_state))
    candidates = REGRESSION_MODEL_NAMES if model_type == REGRESSION_AUTO_MODEL else (model_type,)
    rows, fitted = [], {}
    failures = []
    scoring = {"mae": "neg_mean_absolute_error", "rmse": "neg_root_mean_squared_error", "r2": "r2"}
    for name in candidates:
        estimator, grid = _regressor_search_space(name, random_state)
        search = GridSearchCV(
            estimator, grid, scoring=scoring, refit="mae", cv=cv,
            n_jobs=1, error_score="raise", return_train_score=False
        )
        try:
            search.fit(X_train, y_train)
        except Exception as exc:
            failures.append({"model": name, "reason": f"{type(exc).__name__}: {exc}"[:400]})
            continue
        index = int(search.best_index_)
        rows.append({
            "model": name,
            "cv_mae_mean": float(-search.cv_results_["mean_test_mae"][index]),
            "cv_mae_std": float(search.cv_results_["std_test_mae"][index]),
            "cv_rmse_mean": float(-search.cv_results_["mean_test_rmse"][index]),
            "cv_r2_mean": float(search.cv_results_["mean_test_r2"][index]),
            "best_params": dict(search.best_params_),
        })
        fitted[name] = search
    if not rows:
        details = " | ".join(f"{item['model']}: {item['reason']}" for item in failures)
        raise RuntimeError(f"No regression algorithm completed cross-validated tuning. {details}")
    rows.sort(key=lambda item: (item["cv_mae_mean"], -item["cv_r2_mean"]))
    selected = rows[0]
    estimator = fitted[selected["model"]].best_estimator_
    calibration_prediction = estimator.predict(X[calibration_idx])
    q = _conformal_residual_quantile(y[calibration_idx], calibration_prediction, float(conformal_alpha))
    test_prediction = np.asarray(estimator.predict(X[test_idx]), dtype=float)
    target_transform = prepared.get("target_transform", "none")
    test_observed_original = np.asarray([records[i]["raw_target"] for i in test_idx], dtype=float)
    test_predicted_original = _inverse_target_transform(test_prediction, target_transform)
    metrics = _regression_metrics(y[test_idx], test_prediction)
    metrics_original_scale = _regression_metrics(test_observed_original, test_predicted_original)
    baseline = DummyRegressor(strategy="median").fit(X_train, y_train)
    baseline_prediction = np.asarray(baseline.predict(X[test_idx]), dtype=float)
    baseline_metrics = _regression_metrics(y[test_idx], baseline_prediction)
    baseline_metrics_original_scale = _regression_metrics(
        test_observed_original,
        _inverse_target_transform(baseline_prediction, target_transform),
    )
    interval_metrics = {
        "target_alpha": float(conformal_alpha),
        "residual_quantile": q,
        "residual_quantile_model_scale": q,
        "empirical_coverage": None,
        "mean_interval_width": None,
        "mean_interval_width_model_scale": None,
        "mean_interval_width_original_scale": None,
        "n": int(len(test_idx)),
    }
    raw_interval_bounds = [None] * len(test_idx)
    if q is not None:
        model_lower = test_prediction - q
        model_upper = test_prediction + q
        raw_lower = _inverse_target_transform(model_lower, target_transform)
        raw_upper = _inverse_target_transform(model_upper, target_transform)
        interval_metrics["empirical_coverage"] = float(np.mean(
            (y[test_idx] >= model_lower) & (y[test_idx] <= model_upper)
        ))
        interval_metrics["mean_interval_width"] = float(2 * q)
        interval_metrics["mean_interval_width_model_scale"] = float(2 * q)
        interval_metrics["mean_interval_width_original_scale"] = float(np.mean(raw_upper - raw_lower))
        raw_interval_bounds = [
            {"lower": float(lower), "upper": float(upper)}
            for lower, upper in zip(raw_lower, raw_upper)
        ]

    training_fingerprints = [_MORGAN.GetFingerprint(records[i]["molecule"]) for i in train_idx]
    applicability_domain = _training_similarity_reference(training_fingerprints, random_state=random_state)
    training_smiles = [records[i]["canonical_smiles"] for i in train_idx]
    training_targets = [float(y[i]) for i in train_idx]
    training_scaffolds = [str(scaffold_groups[i]) for i in train_idx]
    split_grouping_method = (
        "Morgan radius-2 Butina clusters at Tanimoto threshold 0.60"
        if split_strategy == "similarity_cluster"
        else "Bemis–Murcko scaffold groups"
        if split_strategy == "scaffold"
        else "Random compound split"
    )
    return {
        "model": estimator,
        "model_type": selected["model"],
        "requested_model_type": model_type,
        "model_parameters": dict(selected["best_params"]),
        "model_selection": {
            "selection_metric": "mean cross-validated MAE",
            "cv_strategy": cv_name,
            "cv_folds": int(folds),
            "cv_training_rows": int(len(train_idx)),
            "candidate_results": rows,
            "failed_candidates": failures,
            "interpretation_note": (
                "Cross-validation is used for model selection, so the selected CV score is not an unbiased "
                "final performance estimate. Use the untouched test partition and independent external data."
            ),
        },
        "endpoint_name": str(endpoint_name).strip() or "Unspecified endpoint",
        "endpoint_definition": str(endpoint_definition).strip(),
        "units": str(units).strip(),
        "data_source": str(data_source).strip(),
        "target_transform": prepared.get("target_transform", "none"),
        "metric_scale": "log10-transformed measurement" if prepared.get("target_transform") == "log10" else "original measurement scale",
        "smiles_column": prepared.get("smiles_column"),
        "value_column": prepared.get("value_column"),
        "split_strategy": split_strategy,
        "split_grouping_method": split_grouping_method,
        "split_group_count": int(len(set(split_groups))) if split_strategy in {"scaffold", "similarity_cluster"} else None,
        "random_state": int(random_state),
        "conformal_alpha": float(conformal_alpha),
        "test_size_requested": float(test_size),
        "calibration_size_requested": float(calibration_size),
        "conformal_interval": interval_metrics,
        "metrics": metrics,
        "metrics_original_scale": metrics_original_scale,
        "baseline_metrics": baseline_metrics,
        "baseline_metrics_original_scale": baseline_metrics_original_scale,
        "dataset_counts": prepared["counts"],
        "train_size": int(len(train_idx)),
        "calibration_size": int(len(calibration_idx)),
        "test_size": int(len(test_idx)),
        "train_smiles": training_smiles,
        "train_targets": training_targets,
        "train_scaffolds": training_scaffolds,
        "train_split_groups": [str(split_groups[i]) for i in train_idx],
        "calibration_split_groups": [str(split_groups[i]) for i in calibration_idx],
        "test_split_groups": [str(split_groups[i]) for i in test_idx],
        "train_fingerprints": training_fingerprints,
        "applicability_domain": applicability_domain,
        "development_smiles": [item["canonical_smiles"] for item in records],
        "development_scaffolds": [str(item["scaffold"]) for item in records],
        "test_predictions": [
            {
                "smiles": records[i]["canonical_smiles"],
                "observed_model_scale": float(y[i]),
                "predicted_model_scale": float(pred),
                "observed_value": float(records[i]["raw_target"]),
                "predicted_value": float(raw_pred),
                "interval_lower": interval_bounds["lower"] if interval_bounds else None,
                "interval_upper": interval_bounds["upper"] if interval_bounds else None,
                "scaffold": str(scaffold_groups[i]),
                "split_group": str(split_groups[i]),
            }
            for i, pred, raw_pred, interval_bounds in zip(
                test_idx, test_prediction, test_predicted_original, raw_interval_bounds
            )
        ],
        "warning": (
            "Predictions are endpoint- and assay-specific research estimates. They are not a safety determination. "
            "Check units, assay harmonization, chemical standardization, independent validation and applicability domain."
        ),
    }


def predict_regression(model_bundle: dict[str, Any], smiles: str, similarity_threshold: float = 0.5):
    molecule = Chem.MolFromSmiles(str(smiles or "").strip())
    if molecule is None:
        return {"valid": False, "input_smiles": smiles, "error": "Invalid SMILES."}
    canonical = Chem.MolToSmiles(molecule, canonical=True, isomericSmiles=True)
    features = featurize_molecules([molecule])
    prediction = float(model_bundle["model"].predict(features)[0])
    fps = model_bundle.get("train_fingerprints", [])
    similarities = DataStructs.BulkTanimotoSimilarity(_MORGAN.GetFingerprint(molecule), fps)
    if similarities:
        index = int(np.argmax(similarities))
        nearest_similarity = float(similarities[index])
        nearest_smiles = model_bundle["train_smiles"][index]
    else:
        nearest_similarity, nearest_smiles = None, None
    threshold = float(similarity_threshold)
    if not 0 <= threshold <= 1:
        raise ValueError("Similarity threshold must be between 0 and 1.")
    q = model_bundle.get("conformal_interval", {}).get("residual_quantile")
    domain_reference = model_bundle.get("applicability_domain", {})
    domain_p05 = domain_reference.get("p05")
    interval = (
        {"lower": prediction - float(q), "upper": prediction + float(q)}
        if q is not None else None
    )
    target_transform = model_bundle.get("target_transform", "none")
    raw_prediction = float(_inverse_target_transform([prediction], target_transform)[0])
    raw_interval = (
        {
            "lower": float(_inverse_target_transform([interval["lower"]], target_transform)[0]),
            "upper": float(_inverse_target_transform([interval["upper"]], target_transform)[0]),
        }
        if interval else None
    )
    return {
        "valid": True,
        "input_smiles": smiles,
        "canonical_smiles": canonical,
        "predicted_value": float(raw_prediction),
        "predicted_value_model_scale": prediction,
        "units": model_bundle["units"],
        "interval": raw_interval,
        "interval_model_scale": interval,
        "interval_alpha": model_bundle.get("conformal_alpha"),
        "nearest_training_similarity": nearest_similarity,
        "nearest_training_smiles": nearest_smiles,
        "training_similarity_reference_p05": domain_p05,
        "applicability_domain_screen": (
            "Below the training-set leave-one-out 5th-percentile similarity reference. Extrapolation caution"
            if nearest_similarity is not None and domain_p05 is not None and nearest_similarity < domain_p05
            else "At or above the training-set similarity reference. This is not a guarantee of validity"
            if nearest_similarity is not None and domain_p05 is not None
            else "Applicability-domain reference unavailable"
        ),
        "similarity_screen": (
            "Within the user-selected similarity screen"
            if nearest_similarity is not None and nearest_similarity >= threshold
            else "Low similarity to available training compounds. Extrapolation risk is elevated"
        ),
        "warning": model_bundle.get("warning"),
    }


def evaluate_external_regression_dataset(
    model_bundle: dict[str, Any],
    rows: list[dict[str, Any]],
    smiles_column: str,
    value_column: str,
    *,
    data_source: str = "",
) -> dict[str, Any]:
    """Evaluate on external compounds, excluding exact structures used in development."""
    prepared = prepare_regression_dataset(
        rows, smiles_column, value_column,
        target_transform=model_bundle.get("target_transform", "none"),
        minimum_compounds=5,
        minimum_scaffolds=2,
    )
    development = set(model_bundle.get("development_smiles", []))
    records = [r for r in prepared["records"] if r["canonical_smiles"] not in development]
    if len(records) < 5:
        raise ValueError("At least five non-overlapping external compounds are required.")
    X = featurize_molecules(r["molecule"] for r in records)
    y = np.asarray([r["target"] for r in records], dtype=float)
    predicted = np.asarray(model_bundle["model"].predict(X), dtype=float)
    target_transform = model_bundle.get("target_transform", "none")
    predicted_original = _inverse_target_transform(predicted, target_transform)
    observed_original = np.asarray([r["raw_target"] for r in records], dtype=float)
    development_scaffolds = set(model_bundle.get("development_scaffolds", []))
    external_scaffold_overlap = sum(r["scaffold"] in development_scaffolds for r in records)
    training_fingerprints = model_bundle.get("train_fingerprints", [])
    nearest_similarities = []
    for record in records:
        similarities = DataStructs.BulkTanimotoSimilarity(
            _MORGAN.GetFingerprint(record["molecule"]), training_fingerprints
        )
        if similarities:
            nearest_similarities.append(float(max(similarities)))
    similarity_summary = {
        "n": len(nearest_similarities),
        "mean": float(np.mean(nearest_similarities)) if nearest_similarities else None,
        "median": float(np.median(nearest_similarities)) if nearest_similarities else None,
        "p90": float(np.quantile(nearest_similarities, 0.90)) if nearest_similarities else None,
        "maximum": float(np.max(nearest_similarities)) if nearest_similarities else None,
        "fraction_at_least_0_7": float(np.mean(np.asarray(nearest_similarities) >= 0.7)) if nearest_similarities else None,
        "fraction_at_least_0_8": float(np.mean(np.asarray(nearest_similarities) >= 0.8)) if nearest_similarities else None,
    }
    return {
        "endpoint_name": model_bundle.get("endpoint_name"),
        "units": model_bundle.get("units"),
        "target_transform": target_transform,
        "metric_scale": "log10-transformed measurement" if target_transform == "log10" else "original measurement scale",
        "data_source": str(data_source).strip(),
        "counts": {
            "input_rows": len(rows),
            "external_unique_compounds": len(records),
            "overlap_excluded": len(prepared["records"]) - len(records),
            "external_compounds_sharing_development_scaffold": int(external_scaffold_overlap),
        },
        "metrics": _regression_metrics(y, predicted),
        "metrics_original_scale": _regression_metrics(observed_original, predicted_original),
        "nearest_training_similarity_summary": similarity_summary,
        "results": [
            {
                "smiles": r["canonical_smiles"],
                "observed_value": float(r["raw_target"]),
                "predicted_value": float(pred_original),
                "observed_model_scale": float(actual),
                "predicted_model_scale": float(pred),
                "scaffold": str(r["scaffold"]),
                "nearest_training_similarity": float(max(
                    DataStructs.BulkTanimotoSimilarity(
                        _MORGAN.GetFingerprint(r["molecule"]), training_fingerprints
                    )
                )) if training_fingerprints else None,
            }
            for r, actual, pred, pred_original in zip(records, y, predicted, predicted_original)
        ],
        "interpretation_note": (
            "Exact canonical structures used during development were excluded. The report separately counts "
            "external compounds sharing a development Bemis–Murcko scaffold and summarizes nearest-training "
            "Morgan similarity. This does not prove study-, assay- or source-level independence. Verify provenance "
            "and endpoint harmonization."
        ),
    }


def regression_dataset_csv(prepared: dict[str, Any]) -> bytes:
    """Export the curated numeric endpoint dataset in original measurement units."""
    output = io.StringIO(newline="")
    fields = ["source_row", "original_smiles", "canonical_smiles", "raw_target", "model_scale_target", "scaffold", "replicate_count", "replicate_min", "replicate_max", "replicate_sd"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for record in prepared.get("records", []):
        row = dict(record)
        row["source_row"] = record.get("row_number")
        row["model_scale_target"] = record.get("target")
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


def regression_prediction_csv(results: list[dict[str, Any]]) -> bytes:
    fields = [
        "input_smiles", "canonical_smiles", "predicted_value", "units",
        "interval_lower", "interval_upper", "nearest_training_similarity",
        "training_similarity_reference_p05", "applicability_domain_screen",
        "similarity_screen", "warning",
    ]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for item in results:
        row = dict(item)
        interval = row.pop("interval", None) or {}
        row["interval_lower"] = interval.get("lower")
        row["interval_upper"] = interval.get("upper")
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")
