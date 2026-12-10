"""Evidence-aware molecular toxicity research utilities for MoleculeTrace.

This module trains endpoint-specific binary QSAR classifiers only from user-supplied,
labelled experimental data. It does not ship with invented labels or a universal
toxicity model. Predictions are research hypotheses, not safety determinations.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
from collections import Counter, defaultdict
from typing import Any, Iterable

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem import Descriptors, Lipinski, rdMolDescriptors
from rdkit.Chem.Scaffolds import MurckoScaffold
from rdkit.Chem.rdFingerprintGenerator import GetMorganGenerator
from rdkit.ML.Cluster import Butina

from engine.extraction.procedure_extractor import CHEMICAL_ALIASES, CHEMICAL_ALIAS_RE

try:
    from engine.chemistry.model_selection import select_classifier
    from sklearn.dummy import DummyClassifier
    from sklearn.metrics import (
        accuracy_score,
        average_precision_score,
        balanced_accuracy_score,
        brier_score_loss,
        confusion_matrix,
        f1_score,
        matthews_corrcoef,
        precision_score,
        recall_score,
        roc_auc_score,
    )
    from sklearn.model_selection import GroupShuffleSplit, train_test_split
except ImportError as exc:  # pragma: no cover - exercised in dependency checks
    raise ImportError(
        "Toxicity modelling requires scikit-learn. Run INSTALL_MOLECULETRACE.cmd "
        "again or install the pinned dependencies from requirements.txt."
    ) from exc


FINGERPRINT_RADIUS = 2
FINGERPRINT_SIZE = 2048
DESCRIPTOR_NAMES = [
    "MolWt", "MolLogP", "TPSA", "HBD", "HBA", "RotatableBonds",
    "RingCount", "AromaticRings", "HeavyAtoms", "FractionCSP3",
]
FEATURE_NAMES = [f"morgan_{i:04d}" for i in range(FINGERPRINT_SIZE)] + DESCRIPTOR_NAMES
_MORGAN = GetMorganGenerator(radius=FINGERPRINT_RADIUS, fpSize=FINGERPRINT_SIZE)

# These are endpoint terms, not a universal definition of toxicity.
_ENDPOINT_RE = re.compile(
    r"\b(IC\s*50|IC50|EC\s*50|EC50|LC\s*50|LC50|LD\s*50|LD50|"
    r"CC\s*50|CC50|GI\s*50|GI50|IC\s*90|IC90|EC\s*90|EC90|"
    r"IC\s*20|IC20|EC\s*10|EC10|EC\s*20|EC20|LC\s*10|LC10|LC\s*20|LC20|"
    r"NOAEL|LOAEL|BMDL?\s*\d*|TD\s*50|TD50|MTD)\b",
    re.IGNORECASE,
)
_KEYWORD_RE = re.compile(
    r"\b(cytotoxicity|cytotoxic|cell\s+viability|hemolysis|haemolysis|"
    r"genotoxicity|genotoxic|mutagenicity|mutagenic|hepatotoxicity|"
    r"hepatotoxic|neurotoxicity|neurotoxic|nephrotoxicity|nephrotoxic|"
    r"immunotoxicity|immunotoxic|reproductive\s+toxicity|developmental\s+toxicity|"
    r"endocrine\s+disruption|carcinogenicity|carcinogenic|teratogenicity|"
    r"acute\s+toxicity|aquatic\s+toxicity|ecotoxicity)\b",
    re.IGNORECASE,
)
_VALUE_UNIT_RE = re.compile(
    r"(?P<operator><=|>=|<|>|≈|~|=)?\s*"
    r"(?P<value>\d+(?:[.,]\d+)?(?:\s*[×x]\s*10\s*[-−]?\s*\d+)?)\s*"
    r"(?P<unit>µg/kg/day|μg/kg/day|ug/kg/day|mg/kg/day|mg/kg|µg/kg|μg/kg|ug/kg|"
    r"ng/mL|µg/mL|μg/mL|ug/mL|µg/L|μg/L|ug/L|mg/L|g/L|mg/m3|µg/m3|μg/m3|"
    r"pM|nM|µM|μM|uM|mM|M|ppm|ppb|%)?",
    re.IGNORECASE,
)


def _csv_reader(data: bytes):
    try:
        decoded = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("The CSV must be UTF-8 encoded (UTF-8 with BOM is supported).") from exc
    sample = decoded[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(decoded), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("The CSV has no header row.")
    headers = [str(h).strip() for h in reader.fieldnames]
    if any(not h for h in headers) or len(set(headers)) != len(headers):
        raise ValueError("CSV column names must be non-empty and unique.")
    return reader, headers


def csv_headers(data: bytes) -> list[str]:
    """Read only the header row, useful for wide descriptor-rich CSV files."""
    _, headers = _csv_reader(data)
    return headers


def parse_csv_bytes(
    data: bytes,
    *,
    allow_empty: bool = False,
    selected_columns: set[str] | None = None,
) -> tuple[list[str], list[dict[str, str]]]:
    """Read a UTF-8 CSV and optionally retain only selected columns in memory."""
    reader, headers = _csv_reader(data)
    if selected_columns is not None:
        unknown = set(selected_columns) - set(headers)
        if unknown:
            raise ValueError(f"Unknown selected CSV column(s): {', '.join(sorted(unknown))}")
        retained_columns = [name for name in headers if name in selected_columns]
    else:
        retained_columns = headers
    rows = []
    for row in reader:
        if row and any(str(row.get(column, "") or "").strip() for column in retained_columns):
            rows.append({
                column: str(row.get(column, "") or "").strip()
                for column in retained_columns
            })
    if not rows and not allow_empty:
        raise ValueError("The CSV contains a header but no data rows.")
    return headers, rows


def _canonicalize(smiles: str):
    molecule = Chem.MolFromSmiles(str(smiles or "").strip())
    if molecule is None:
        return None, None
    canonical = Chem.MolToSmiles(molecule, canonical=True, isomericSmiles=True)
    return molecule, canonical


def _scaffold_key(molecule, canonical_smiles: str) -> str:
    scaffold = MurckoScaffold.GetScaffoldForMol(molecule)
    if scaffold is None or scaffold.GetNumAtoms() == 0:
        # Acyclic molecules must not all collapse into one empty scaffold group.
        return f"ACYCLIC::{canonical_smiles}"
    return Chem.MolToSmiles(scaffold, canonical=True, isomericSmiles=True)


def prepare_binary_dataset(
    rows: list[dict[str, Any]],
    smiles_column: str,
    label_column: str,
    positive_label: str,
    negative_label: str,
    *,
    study_column: str | None = None,
) -> dict[str, Any]:
    """Validate, standardize and deduplicate a user-labelled binary endpoint dataset.

    Conflicting labels for the same canonical structure are excluded rather than
    arbitrarily resolved. Same-label duplicates are collapsed to one record.
    """
    if not rows:
        raise ValueError("No dataset rows were supplied.")
    if not positive_label or not negative_label or positive_label == negative_label:
        raise ValueError("Choose two distinct, non-empty positive and negative labels.")
    if smiles_column == label_column:
        raise ValueError("The SMILES column and endpoint-label column must be different.")
    selected_columns = {smiles_column, label_column}
    if study_column:
        selected_columns.add(study_column)
    missing = selected_columns - set(rows[0])
    if missing:
        raise ValueError(f"Missing selected CSV column(s): {', '.join(sorted(missing))}")

    counts = Counter()
    parsed: list[dict[str, Any]] = []
    for row_number, row in enumerate(rows, start=2):
        smiles = str(row.get(smiles_column, "") or "").strip()
        raw_label = str(row.get(label_column, "") or "").strip()
        if not smiles:
            counts["missing_smiles"] += 1
            continue
        molecule, canonical = _canonicalize(smiles)
        if molecule is None:
            counts["invalid_smiles"] += 1
            continue
        if raw_label.casefold() == str(positive_label).strip().casefold():
            label = 1
        elif raw_label.casefold() == str(negative_label).strip().casefold():
            label = 0
        else:
            counts["unmapped_labels"] += 1
            continue
        if study_column and not str(row.get(study_column, "") or "").strip():
            counts["rows_missing_study_id"] += 1
        parsed.append({
            "row_number": row_number,
            "original_smiles": smiles,
            "canonical_smiles": canonical,
            "molecule": molecule,
            "label": label,
            "raw_label": raw_label,
            "study_id": str(row.get(study_column, "") or "").strip() if study_column else "",
            "scaffold": _scaffold_key(molecule, canonical),
        })

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in parsed:
        grouped[record["canonical_smiles"]].append(record)

    clean = []
    for canonical, duplicates in grouped.items():
        labels = {item["label"] for item in duplicates}
        if len(labels) > 1:
            counts["conflicting_duplicate_rows"] += len(duplicates)
            continue
        record = dict(duplicates[0])
        record["study_ids"] = sorted({item["study_id"] for item in duplicates if item.get("study_id")})
        clean.append(record)
        counts["duplicate_same_label_rows"] += max(0, len(duplicates) - 1)

    clean.sort(key=lambda item: item["row_number"])
    counts["input_rows"] = len(rows)
    counts["valid_unique_compounds"] = len(clean)
    counts["positive_compounds"] = sum(item["label"] == 1 for item in clean)
    counts["negative_compounds"] = sum(item["label"] == 0 for item in clean)
    counts["unique_scaffolds"] = len({item["scaffold"] for item in clean})
    counts["unique_studies"] = len({study_id for item in clean for study_id in item.get("study_ids", [])})
    counts["compounds_without_study_id"] = sum(not item.get("study_ids") for item in clean) if study_column else 0
    counts["acyclic_compounds_with_individual_scaffold_keys"] = sum(
        str(item["scaffold"]).startswith("ACYCLIC::") for item in clean
    )
    if len(clean) < 8:
        raise ValueError(
            f"Only {len(clean)} valid unique compounds remain. At least 8 are required "
            "for a development run; larger, endpoint-consistent datasets are strongly preferred."
        )
    if counts["positive_compounds"] < 4 or counts["negative_compounds"] < 4:
        raise ValueError(
            "At least four unique compounds are required in each class to create a "
            "stratified train/test split. Add more experimentally labelled compounds."
        )
    return {
        "records": clean,
        "counts": dict(counts),
        "positive_label": str(positive_label).strip(),
        "negative_label": str(negative_label).strip(),
        "smiles_column": smiles_column,
        "label_column": label_column,
        "study_column": study_column,
    }


def _morgan_array(molecule) -> np.ndarray:
    fp = _MORGAN.GetFingerprint(molecule)
    arr = np.zeros((FINGERPRINT_SIZE,), dtype=np.uint8)
    DataStructs.ConvertToNumpyArray(fp, arr)
    return arr


def _descriptor_values(molecule) -> list[float]:
    values = [
        Descriptors.MolWt(molecule),
        Descriptors.MolLogP(molecule),
        rdMolDescriptors.CalcTPSA(molecule),
        rdMolDescriptors.CalcNumHBD(molecule),
        rdMolDescriptors.CalcNumHBA(molecule),
        Lipinski.NumRotatableBonds(molecule),
        rdMolDescriptors.CalcNumRings(molecule),
        rdMolDescriptors.CalcNumAromaticRings(molecule),
        molecule.GetNumHeavyAtoms(),
        rdMolDescriptors.CalcFractionCSP3(molecule),
    ]
    return [float(v) for v in values]


def featurize_molecules(molecules: Iterable[Any]) -> np.ndarray:
    """Create Morgan radius-2 fingerprints plus interpretable RDKit descriptors."""
    rows = []
    for molecule in molecules:
        if molecule is None:
            raise ValueError("Cannot featurize an invalid molecular structure.")
        row = np.concatenate([
            _morgan_array(molecule).astype(np.float32),
            np.asarray(_descriptor_values(molecule), dtype=np.float32),
        ])
        if not np.isfinite(row).all():
            raise ValueError("A non-finite molecular descriptor was generated.")
        rows.append(row)
    if not rows:
        return np.empty((0, len(FEATURE_NAMES)), dtype=np.float32)
    return np.vstack(rows)


def morgan_similarity_cluster_groups(
    molecules: Iterable[Any],
    *,
    similarity_threshold: float = 0.60,
    max_compounds: int = 2000,
) -> list[str]:
    """Create deterministic Butina groups from Morgan radius-2 Tanimoto distances.

    This is an optional analogue-aware split aid, not a chemical equivalence
    definition. Butina uses leader-centred clusters; inspect cross-partition
    similarities and retain endpoint-specific scientific judgement.
    """
    molecule_list = list(molecules)
    if not molecule_list:
        raise ValueError("No molecular structures were supplied for similarity clustering.")
    if not 0.0 < float(similarity_threshold) <= 1.0:
        raise ValueError("Morgan similarity threshold must be greater than 0 and at most 1.")
    if len(molecule_list) > int(max_compounds):
        raise ValueError(
            f"Morgan similarity clustering is limited to {int(max_compounds)} unique compounds "
            "because pairwise fingerprint distances require quadratic memory. Use scaffold "
            "evaluation or a smaller curated subset."
        )
    fingerprints = []
    for molecule in molecule_list:
        if molecule is None:
            raise ValueError("Similarity clustering cannot include an invalid molecular structure.")
        fingerprints.append(_MORGAN.GetFingerprint(molecule))
    if len(fingerprints) == 1:
        return ["MORGAN_CLUSTER_00000"]

    distances = []
    for index in range(1, len(fingerprints)):
        similarities = DataStructs.BulkTanimotoSimilarity(
            fingerprints[index], fingerprints[:index]
        )
        distances.extend(1.0 - float(value) for value in similarities)
    clusters = Butina.ClusterData(
        distances,
        len(fingerprints),
        1.0 - float(similarity_threshold),
        isDistData=True,
        reordering=False,
    )
    labels = [""] * len(fingerprints)
    for cluster_index, cluster in enumerate(clusters):
        group = f"MORGAN_CLUSTER_{cluster_index:05d}"
        for molecule_index in cluster:
            labels[int(molecule_index)] = group
    if any(not label for label in labels):
        raise RuntimeError("Morgan similarity clustering did not assign every compound to a group.")
    return labels


def _study_group_keys(records: list[dict[str, Any]]) -> np.ndarray:
    """Build conservative connected components from shared study IDs."""
    parent = list(range(len(records)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    first_by_study: dict[str, int] = {}
    for index, record in enumerate(records):
        study_ids = record.get("study_ids") or (
            [record["study_id"]] if record.get("study_id") else []
        )
        if not study_ids:
            raise ValueError(
                "Study-level splitting requires a non-empty study/publication identifier "
                "for every retained compound. Select a complete study-ID column or use "
                "scaffold/similarity-cluster evaluation."
            )
        for study_id in study_ids:
            normalized = str(study_id).strip()
            if not normalized:
                continue
            if normalized in first_by_study:
                union(index, first_by_study[normalized])
            else:
                first_by_study[normalized] = index

    compact: dict[int, str] = {}
    return np.asarray(
        [compact.setdefault(find(index), f"study_component_{len(compact) + 1:04d}") for index in range(len(records))],
        dtype=object,
    )


def _make_three_way_split(
    y: np.ndarray,
    groups: np.ndarray,
    strategy: str,
    test_size: float,
    calibration_size: float,
    seed: int,
):
    """Create disjoint train/calibration/test partitions.

    For scaffold mode, groups are kept intact across all three partitions.
    The requested fractions are approximate because scaffold groups have unequal sizes.
    """
    indices = np.arange(len(y))
    if not 0 < test_size < 0.5 or not 0 < calibration_size < 0.4 or test_size + calibration_size >= 0.8:
        raise ValueError("Choose valid test and calibration fractions whose sum is below 0.8.")

    if strategy == "random_stratified":
        try:
            train_cal_idx, test_idx = train_test_split(
                indices, test_size=test_size, random_state=seed, stratify=y
            )
            relative_calibration_size = calibration_size / (1.0 - test_size)
            train_idx, calibration_idx = train_test_split(
                train_cal_idx,
                test_size=relative_calibration_size,
                random_state=seed + 1,
                stratify=y[train_cal_idx],
            )
        except ValueError as exc:
            raise ValueError(
                "The dataset is too small or too imbalanced for separate train, calibration and test partitions. "
                "Add more labelled compounds in both classes."
            ) from exc
        return train_idx, calibration_idx, test_idx

    if strategy not in {"scaffold", "similarity_cluster", "study"}:
        raise ValueError("Split strategy must be 'scaffold', 'similarity_cluster', 'study' or 'random_stratified'.")

    if len(set(groups)) < 4:
        group_name = ("Morgan similarity clusters" if strategy == "similarity_cluster" else "study-linked components" if strategy == "study" else "Bemis–Murcko scaffold groups")
        raise ValueError(
            f"At least four distinct {group_name} are needed for a three-way grouped split."
        )

    relative_calibration_size = calibration_size / (1.0 - test_size)
    outer_splitter = GroupShuffleSplit(n_splits=50, test_size=test_size, random_state=seed)
    candidates = []
    for train_cal_idx, test_idx in outer_splitter.split(indices, y, groups):
        if len(set(y[train_cal_idx])) < 2 or len(set(y[test_idx])) < 2:
            continue
        inner_splitter = GroupShuffleSplit(
            n_splits=50,
            test_size=relative_calibration_size,
            random_state=seed + 1,
        )
        train_cal_groups = groups[train_cal_idx]
        for train_rel, calibration_rel in inner_splitter.split(
            train_cal_idx, y[train_cal_idx], train_cal_groups
        ):
            train_idx = train_cal_idx[train_rel]
            calibration_idx = train_cal_idx[calibration_rel]
            if (
                len(set(y[train_idx])) < 2
                or len(set(y[calibration_idx])) < 2
                or len(set(y[test_idx])) < 2
            ):
                continue
            train_groups = set(groups[train_idx])
            calibration_groups = set(groups[calibration_idx])
            test_groups = set(groups[test_idx])
            if train_groups & calibration_groups or train_groups & test_groups or calibration_groups & test_groups:
                continue
            test_prevalence = float(np.mean(y[test_idx]))
            calibration_prevalence = float(np.mean(y[calibration_idx]))
            full_prevalence = float(np.mean(y))
            score = (
                abs(len(test_idx) / len(y) - test_size)
                + abs(len(calibration_idx) / len(y) - calibration_size)
                + 0.25 * abs(test_prevalence - full_prevalence)
                + 0.25 * abs(calibration_prevalence - full_prevalence)
            )
            candidates.append((score, train_idx, calibration_idx, test_idx))

    if not candidates:
        raise ValueError(
            "A valid three-way grouped split could not retain both classes in train, calibration and test. "
            "This can happen when one class is concentrated in too few chemical groups. Add more diverse "
            "compounds or explicitly choose the random stratified split."
        )
    _, train_idx, calibration_idx, test_idx = min(candidates, key=lambda item: item[0])
    return train_idx, calibration_idx, test_idx


def _conformal_thresholds(
    model,
    X_calibration: np.ndarray,
    y_calibration: np.ndarray,
    alpha: float,
) -> dict[int, float]:
    """Class-conditional split-conformal thresholds with finite-sample correction."""
    probabilities = model.predict_proba(X_calibration)
    thresholds: dict[int, float] = {}
    model_classes = list(model.classes_)
    for class_label in (0, 1):
        class_index = model_classes.index(class_label)
        class_probabilities = probabilities[y_calibration == class_label, class_index]
        nonconformity = np.sort(1.0 - class_probabilities)
        n_calibration = len(nonconformity)
        if n_calibration == 0:
            raise ValueError(f"The calibration partition contains no examples for class {class_label}.")
        rank = int(math.ceil((n_calibration + 1) * (1.0 - alpha)))
        # The finite-sample correction gives q=1 when the requested quantile
        # lies beyond the available calibration sample; the resulting set may
        # be uninformative, but it is preferable to pretending precision.
        thresholds[class_label] = (
            1.0 if rank > n_calibration else float(nonconformity[rank - 1])
        )
    return thresholds


def _make_prediction_set(probabilities: np.ndarray, thresholds: dict[int, float], model_classes) -> list[int]:
    prediction_set = []
    for class_label in (0, 1):
        class_index = list(model_classes).index(class_label)
        nonconformity = 1.0 - float(probabilities[class_index])
        if nonconformity <= float(thresholds[class_label]):
            prediction_set.append(class_label)
    return prediction_set


def _conformal_test_metrics(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    thresholds: dict[int, float],
    model_classes,
) -> dict[str, Any]:
    sets = [
        _make_prediction_set(probability_row, thresholds, model_classes)
        for probability_row in probabilities
    ]
    covered = [int(label) in prediction_set for label, prediction_set in zip(y_true, sets)]
    sizes = np.asarray([len(prediction_set) for prediction_set in sets], dtype=float)
    classwise = {}
    for class_label in (0, 1):
        indices = np.where(y_true == class_label)[0]
        classwise[str(class_label)] = (
            float(np.mean([covered[i] for i in indices])) if len(indices) else None
        )
    return {
        "n": int(len(y_true)),
        "target_alpha": None,
        "empirical_coverage": float(np.mean(covered)) if covered else None,
        "class_conditional_coverage": classwise,
        "mean_prediction_set_size": float(np.mean(sizes)) if len(sizes) else None,
        "singleton_fraction": float(np.mean(sizes == 1)) if len(sizes) else None,
        "two_class_set_fraction": float(np.mean(sizes == 2)) if len(sizes) else None,
        "empty_set_fraction": float(np.mean(sizes == 0)) if len(sizes) else None,
        "prediction_sets": sets,
    }


def _classification_metrics(y_true: np.ndarray, probabilities: np.ndarray, threshold: float = 0.5):
    predictions = (probabilities >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
    metrics = {
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predictions)),
        "precision": float(precision_score(y_true, predictions, zero_division=0)),
        "recall_sensitivity": float(recall_score(y_true, predictions, zero_division=0)),
        "specificity": float(tn / (tn + fp)) if (tn + fp) else None,
        "f1": float(f1_score(y_true, predictions, zero_division=0)),
        "mcc": float(matthews_corrcoef(y_true, predictions)),
        "brier_score": float(brier_score_loss(y_true, probabilities)),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }
    metrics["roc_auc"] = (
        float(roc_auc_score(y_true, probabilities)) if len(set(y_true)) == 2 else None
    )
    metrics["average_precision"] = (
        float(average_precision_score(y_true, probabilities)) if len(set(y_true)) == 2 else None
    )
    return metrics


def train_toxicity_model(
    prepared: dict[str, Any],
    *,
    endpoint_name: str,
    endpoint_definition: str = "",
    data_source: str = "",
    split_strategy: str = "scaffold",
    model_type: str = "Random Forest",
    test_size: float = 0.25,
    calibration_size: float = 0.15,
    conformal_alpha: float = 0.10,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train, calibrate and test an endpoint-specific model from curated user data."""
    if not 0.01 <= float(conformal_alpha) <= 0.5:
        raise ValueError("Conformal alpha must be between 0.01 and 0.50.")
    records = prepared["records"]
    y = np.asarray([item["label"] for item in records], dtype=np.int8)
    scaffold_groups = np.asarray([item["scaffold"] for item in records], dtype=object)
    if split_strategy == "similarity_cluster":
        split_groups = np.asarray(
            morgan_similarity_cluster_groups(item["molecule"] for item in records),
            dtype=object,
        )
    elif split_strategy == "study":
        if not prepared.get("study_column"):
            raise ValueError("Select a study/publication identifier column to use study-level splitting.")
        if prepared.get("counts", {}).get("rows_missing_study_id", 0):
            raise ValueError("Study-level splitting requires a non-empty study ID on every retained source row. Fill missing study identifiers or choose another split.")
        split_groups = _study_group_keys(records)
    elif split_strategy in {"scaffold", "random_stratified"}:
        split_groups = scaffold_groups
    else:
        raise ValueError("Split strategy must be 'scaffold', 'similarity_cluster', 'study' or 'random_stratified'.")
    X = featurize_molecules(item["molecule"] for item in records)
    train_idx, calibration_idx, test_idx = _make_three_way_split(
        y, split_groups, split_strategy, test_size, calibration_size, random_state
    )

    requested_model_type = model_type
    model, base_estimator, model_selection = select_classifier(
        requested_model_type,
        X[train_idx],
        y[train_idx],
        groups=(split_groups[train_idx] if split_strategy in {"scaffold", "similarity_cluster", "study"} else None),
        split_strategy=split_strategy,
        random_state=random_state,
    )
    model_type = model_selection["selected_model"]
    positive_index = list(model.classes_).index(1)
    test_probability_matrix = model.predict_proba(X[test_idx])
    test_probabilities = test_probability_matrix[:, positive_index]
    metrics = _classification_metrics(y[test_idx], test_probabilities)

    conformal_thresholds = _conformal_thresholds(
        model, X[calibration_idx], y[calibration_idx], float(conformal_alpha)
    )
    conformal_metrics = _conformal_test_metrics(
        y[test_idx], test_probability_matrix, conformal_thresholds, model.classes_
    )
    conformal_metrics["target_alpha"] = float(conformal_alpha)

    baseline = DummyClassifier(strategy="prior")
    baseline.fit(X[train_idx], y[train_idx])
    baseline_probabilities = baseline.predict_proba(X[test_idx])[:, list(baseline.classes_).index(1)]
    baseline_metrics = _classification_metrics(y[test_idx], baseline_probabilities)

    # Model-agnostic permutation drops for a compact set of training-selected
    # candidate features. This is global test-set evidence, not causal attribution.
    importances = getattr(base_estimator, "feature_importances_", np.zeros(X.shape[1]))
    candidate_indices = np.argsort(importances)[::-1][: min(30, len(importances))]
    baseline_score = balanced_accuracy_score(y[test_idx], model.predict(X[test_idx]))
    rng = np.random.default_rng(random_state)
    permutation_rows = []
    for feature_index in candidate_indices:
        drops = []
        for _ in range(3):
            permuted = X[test_idx].copy()
            permuted[:, feature_index] = rng.permutation(permuted[:, feature_index])
            score = balanced_accuracy_score(y[test_idx], model.predict(permuted))
            drops.append(float(baseline_score - score))
        permutation_rows.append({
            "feature": FEATURE_NAMES[int(feature_index)],
            "mean_balanced_accuracy_drop": float(np.mean(drops)),
            "training_impurity_importance": float(importances[feature_index]),
        })
    permutation_rows.sort(key=lambda row: row["mean_balanced_accuracy_drop"], reverse=True)

    training_fps = [_MORGAN.GetFingerprint(records[i]["molecule"]) for i in train_idx]
    training_smiles = [records[i]["canonical_smiles"] for i in train_idx]
    training_labels = [int(y[i]) for i in train_idx]
    training_scaffolds = [str(scaffold_groups[i]) for i in train_idx]
    calibration_scaffolds = [str(scaffold_groups[i]) for i in calibration_idx]
    test_scaffolds = [str(scaffold_groups[i]) for i in test_idx]
    train_split_groups = [str(split_groups[i]) for i in train_idx]
    calibration_split_groups = [str(split_groups[i]) for i in calibration_idx]
    test_split_groups = [str(split_groups[i]) for i in test_idx]
    test_prediction_sets = conformal_metrics["prediction_sets"]

    return {
        "model": model,
        "base_estimator": base_estimator,
        "model_type": model_type,
        "requested_model_type": requested_model_type,
        "model_parameters": dict(model_selection["best_params"]),
        "model_selection": model_selection,
        "probability_calibration": model_selection["probability_calibration"],
        "endpoint_name": endpoint_name.strip() or "Unspecified endpoint",
        "endpoint_definition": endpoint_definition.strip(),
        "data_source": data_source.strip(),
        "positive_label": prepared.get("positive_label") or "Positive endpoint",
        "negative_label": prepared.get("negative_label") or "Negative endpoint",
        "smiles_column": prepared.get("smiles_column"),
        "label_column": prepared.get("label_column"),
        "split_strategy": split_strategy,
        "study_column": prepared.get("study_column"),
        "split_grouping_method": (
            "Morgan radius-2 Butina clusters at Tanimoto threshold 0.60"
            if split_strategy == "similarity_cluster"
            else "Bemis–Murcko scaffold groups"
            if split_strategy == "scaffold"
            else "study-linked connected components (shared study IDs and cross-study compounds)"
            if split_strategy == "study"
            else "Random stratified compound split"
        ),
        "split_group_count": int(len(set(split_groups))) if split_strategy in {"scaffold", "similarity_cluster", "study"} else None,
        "test_size_requested": float(test_size),
        "calibration_size_requested": float(calibration_size),
        "conformal_alpha": float(conformal_alpha),
        "conformal_thresholds": {str(key): float(value) for key, value in conformal_thresholds.items()},
        "conformal_metrics": conformal_metrics,
        "random_state": int(random_state),
        "metrics": metrics,
        "baseline_metrics": baseline_metrics,
        "feature_importance": permutation_rows[:15],
        "feature_method_note": (
            "Permutation drops were calculated on held-out test data for a compact feature set. "
            "For tree estimators, candidate features are ranked by training-set impurity importance; "
            "for non-tree estimators, the available feature slots are used. These are global model-"
            "behaviour summaries, not causal explanations."
        ),
        "dataset_counts": prepared["counts"],
        "train_size": int(len(train_idx)),
        "calibration_size": int(len(calibration_idx)),
        "test_size": int(len(test_idx)),
        "train_class_counts": {
            "negative": int(np.sum(y[train_idx] == 0)),
            "positive": int(np.sum(y[train_idx] == 1)),
        },
        "test_class_counts": {
            "negative": int(np.sum(y[test_idx] == 0)),
            "positive": int(np.sum(y[test_idx] == 1)),
        },
        "calibration_class_counts": {
            "negative": int(np.sum(y[calibration_idx] == 0)),
            "positive": int(np.sum(y[calibration_idx] == 1)),
        },
        "development_smiles": [item["canonical_smiles"] for item in records],
        "train_smiles": training_smiles,
        "train_labels": training_labels,
        "train_scaffolds": training_scaffolds,
        "calibration_scaffolds": calibration_scaffolds,
        "test_scaffolds": test_scaffolds,
        "train_split_groups": train_split_groups,
        "calibration_split_groups": calibration_split_groups,
        "test_split_groups": test_split_groups,
        "train_fingerprints": training_fps,
        "test_predictions": [
            {
                "smiles": records[i]["canonical_smiles"],
                "true_label": int(y[i]),
                "model_score": float(prob),
                "conformal_prediction_set": prediction_set,
                "scaffold": str(scaffold_groups[i]),
                "split_group": str(split_groups[i]),
            }
            for i, prob, prediction_set in zip(test_idx, test_probabilities, test_prediction_sets)
        ],
    }



def evaluate_external_dataset(
    model_bundle: dict[str, Any],
    rows: list[dict[str, Any]],
    smiles_column: str,
    label_column: str,
    positive_label: str,
    negative_label: str,
    *,
    data_source: str = "",
    classification_threshold: float = 0.5,
    similarity_threshold: float = 0.5,
) -> dict[str, Any]:
    """Evaluate a fitted endpoint model on an independent, researcher-supplied dataset.

    Exact canonical structures already present anywhere in the development dataset
    (training, calibration or internal test partitions) are excluded to prevent
    compound-level leakage. Same-label external duplicates are collapsed and
    conflicting duplicate labels are excluded.
    """
    if not rows:
        raise ValueError("The external validation CSV contains no data rows.")
    if smiles_column == label_column:
        raise ValueError("The SMILES column and endpoint-label column must be different.")
    if not positive_label or not negative_label or positive_label == negative_label:
        raise ValueError("Choose two distinct external positive and negative labels.")
    missing = {smiles_column, label_column} - set(rows[0])
    if missing:
        raise ValueError(f"Missing selected CSV column(s): {', '.join(sorted(missing))}")
    if not 0.0 <= float(classification_threshold) <= 1.0:
        raise ValueError("Classification threshold must be between 0 and 1.")
    if not 0.0 <= float(similarity_threshold) <= 1.0:
        raise ValueError("Similarity threshold must be between 0 and 1.")

    development_smiles = set(model_bundle.get("development_smiles") or [])
    if not development_smiles:
        development_smiles.update(model_bundle.get("train_smiles") or [])
        development_smiles.update(
            item.get("smiles") for item in model_bundle.get("test_predictions", [])
            if item.get("smiles")
        )

    counts = Counter()
    parsed: list[dict[str, Any]] = []
    for row_number, row in enumerate(rows, start=2):
        raw_smiles = str(row.get(smiles_column, "") or "").strip()
        raw_label = str(row.get(label_column, "") or "").strip()
        if not raw_smiles:
            counts["missing_smiles"] += 1
            continue
        molecule, canonical = _canonicalize(raw_smiles)
        if molecule is None:
            counts["invalid_smiles"] += 1
            continue
        if raw_label.casefold() == str(positive_label).strip().casefold():
            label = 1
        elif raw_label.casefold() == str(negative_label).strip().casefold():
            label = 0
        else:
            counts["unmapped_labels"] += 1
            continue
        if canonical in development_smiles:
            counts["overlap_with_development_compounds"] += 1
            continue
        parsed.append({
            "row_number": row_number,
            "original_smiles": raw_smiles,
            "canonical_smiles": canonical,
            "molecule": molecule,
            "label": label,
            "raw_label": raw_label,
        })

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in parsed:
        grouped[record["canonical_smiles"]].append(record)

    clean = []
    for canonical, duplicates in grouped.items():
        labels = {item["label"] for item in duplicates}
        if len(labels) > 1:
            counts["conflicting_duplicate_structures"] += len(duplicates)
            continue
        clean.append(duplicates[0])
        counts["duplicate_same_label_rows"] += max(0, len(duplicates) - 1)

    clean.sort(key=lambda item: item["row_number"])
    counts["input_rows"] = len(rows)
    counts["external_unique_compounds"] = len(clean)
    counts["positive_compounds"] = sum(item["label"] == 1 for item in clean)
    counts["negative_compounds"] = sum(item["label"] == 0 for item in clean)
    if len(clean) < 2 or counts["positive_compounds"] < 1 or counts["negative_compounds"] < 1:
        raise ValueError(
            "After removing invalid records, conflicting duplicates and compounds already used "
            "during model development, at least one positive and one negative external compound "
            "are required. A larger independent dataset is strongly recommended."
        )

    y_true = np.asarray([item["label"] for item in clean], dtype=np.int8)
    X = featurize_molecules(item["molecule"] for item in clean)
    model = model_bundle["model"]
    probability_matrix = model.predict_proba(X)
    positive_index = list(model.classes_).index(1)
    positive_scores = probability_matrix[:, positive_index]
    metrics = _classification_metrics(
        y_true, positive_scores, threshold=float(classification_threshold)
    )

    conformal_thresholds = {
        int(key): float(value)
        for key, value in model_bundle.get("conformal_thresholds", {}).items()
    }
    if conformal_thresholds:
        conformal_metrics = _conformal_test_metrics(
            y_true, probability_matrix, conformal_thresholds, model.classes_
        )
        conformal_metrics["target_alpha"] = model_bundle.get("conformal_alpha")
    else:
        conformal_metrics = {}

    training_fingerprints = model_bundle.get("train_fingerprints") or []
    training_smiles = model_bundle.get("train_smiles") or []
    training_labels = model_bundle.get("train_labels") or []
    result_rows = []
    nearest_similarities = []
    for index, item in enumerate(clean):
        query_fp = _MORGAN.GetFingerprint(item["molecule"])
        similarities = DataStructs.BulkTanimotoSimilarity(query_fp, training_fingerprints)
        if similarities:
            nearest_index = int(np.argmax(similarities))
            nearest_similarity = float(similarities[nearest_index])
            nearest_smiles = training_smiles[nearest_index]
            nearest_label = int(training_labels[nearest_index])
        else:
            nearest_similarity, nearest_smiles, nearest_label = None, None, None
        if nearest_similarity is not None:
            nearest_similarities.append(nearest_similarity)

        prediction_set = (
            _make_prediction_set(
                probability_matrix[index], conformal_thresholds, model.classes_
            ) if conformal_thresholds else []
        )
        result_rows.append({
            "external_row": item["row_number"],
            "original_smiles": item["original_smiles"],
            "canonical_smiles": item["canonical_smiles"],
            "observed_label": item["raw_label"],
            "true_binary_label": int(item["label"]),
            "positive_class_model_score": float(positive_scores[index]),
            "predicted_class": (
                str(positive_label).strip()
                if positive_scores[index] >= float(classification_threshold)
                else str(negative_label).strip()
            ),
            "classification_threshold": float(classification_threshold),
            "conformal_prediction_set": prediction_set,
            "conformal_prediction_set_labels": [
                str(positive_label).strip() if class_value == 1 else str(negative_label).strip()
                for class_value in prediction_set
            ],
            "nearest_training_similarity": nearest_similarity,
            "nearest_training_smiles": nearest_smiles,
            "nearest_training_label": nearest_label,
            "nearest_training_class": (
                model_bundle.get("positive_label", "Positive endpoint")
                if nearest_label == 1 else model_bundle.get("negative_label", "Negative endpoint")
            ) if nearest_label is not None else None,
            "similarity_screen": (
                "Above user-selected similarity threshold"
                if nearest_similarity is not None and nearest_similarity >= float(similarity_threshold)
                else "Below user-selected similarity threshold"
            ),
        })

    similarity_summary = {
        "n": len(nearest_similarities),
        "mean": float(np.mean(nearest_similarities)) if nearest_similarities else None,
        "median": float(np.median(nearest_similarities)) if nearest_similarities else None,
        "minimum": float(np.min(nearest_similarities)) if nearest_similarities else None,
        "maximum": float(np.max(nearest_similarities)) if nearest_similarities else None,
        "fraction_below_threshold": (
            float(np.mean(np.asarray(nearest_similarities) < float(similarity_threshold)))
            if nearest_similarities else None
        ),
        "threshold": float(similarity_threshold),
    }

    return {
        "endpoint_name": model_bundle.get("endpoint_name"),
        "endpoint_definition": model_bundle.get("endpoint_definition"),
        "data_source": str(data_source or "").strip(),
        "positive_label": str(positive_label).strip(),
        "negative_label": str(negative_label).strip(),
        "classification_threshold": float(classification_threshold),
        "split_strategy": model_bundle.get("split_strategy"),
        "split_grouping_method": model_bundle.get("split_grouping_method"),
        "split_group_count": model_bundle.get("split_group_count"),
        "counts": dict(counts),
        "metrics": metrics,
        "conformal_metrics": conformal_metrics,
        "similarity_summary": similarity_summary,
        "results": result_rows,
        "interpretation_note": (
            "This evaluation uses compounds not present by canonical SMILES in the model's "
            "development dataset. Similar scaffolds may still occur; inspect nearest-training "
            "similarities and the external dataset's provenance. Results are only as reliable "
            "as endpoint harmonization, assay comparability and the external labels."
        ),
    }

def predict_smiles(
    model_bundle: dict[str, Any],
    smiles: str,
    similarity_threshold: float = 0.5,
    classification_threshold: float = 0.5,
):
    """Predict one molecule and report nearest-training-compound support."""
    molecule, canonical = _canonicalize(smiles)
    if molecule is None:
        return {"valid": False, "input_smiles": smiles, "error": "Invalid SMILES."}
    model = model_bundle["model"]
    X = featurize_molecules([molecule])
    probability_row = model.predict_proba(X)[0]
    positive_index = list(model.classes_).index(1)
    score = float(probability_row[positive_index])
    conformal_thresholds = {
        int(key): float(value)
        for key, value in model_bundle.get("conformal_thresholds", {}).items()
    }
    conformal_prediction_set = _make_prediction_set(
        probability_row, conformal_thresholds, model.classes_
    ) if conformal_thresholds else []
    label_by_class = {
        0: model_bundle.get("negative_label", "Negative endpoint"),
        1: model_bundle.get("positive_label", "Positive endpoint"),
    }
    tree_scores = []
    base_estimator = model_bundle.get("base_estimator", model)
    if hasattr(base_estimator, "named_steps"):
        base_estimator = base_estimator.named_steps.get("classifier", base_estimator)
    for estimator in np.asarray(getattr(base_estimator, "estimators_", []), dtype=object).ravel():
        if not hasattr(estimator, "predict_proba") or not hasattr(estimator, "classes_"):
            continue
        classes = list(estimator.classes_)
        if 1 in classes:
            tree_scores.append(float(estimator.predict_proba(X)[0, classes.index(1)]))
    disagreement = float(np.std(tree_scores)) if tree_scores else None

    query_fp = _MORGAN.GetFingerprint(molecule)
    similarities = DataStructs.BulkTanimotoSimilarity(
        query_fp, model_bundle.get("train_fingerprints", [])
    )
    if similarities:
        nearest_index = int(np.argmax(similarities))
        nearest_similarity = float(similarities[nearest_index])
        nearest_smiles = model_bundle["train_smiles"][nearest_index]
        nearest_label = int(model_bundle["train_labels"][nearest_index])
    else:
        nearest_similarity, nearest_smiles, nearest_label = None, None, None

    threshold = float(similarity_threshold)
    class_threshold = float(classification_threshold)
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("Similarity threshold must be between 0 and 1.")
    if not 0.0 <= class_threshold <= 1.0:
        raise ValueError("Classification threshold must be between 0 and 1.")
    return {
        "valid": True,
        "input_smiles": smiles,
        "canonical_smiles": canonical,
        "model_score_positive_class": score,
        "probability_calibration": model_bundle.get("probability_calibration"),
        "predicted_class": (
            model_bundle.get("positive_label", "Positive endpoint")
            if score >= class_threshold else model_bundle.get("negative_label", "Negative endpoint")
        ),
        "classification_threshold_used": class_threshold,
        "conformal_alpha": model_bundle.get("conformal_alpha"),
        "conformal_prediction_set": conformal_prediction_set,
        "conformal_prediction_set_labels": [label_by_class[label] for label in conformal_prediction_set],
        "conformal_set_size": len(conformal_prediction_set),
        "conformal_thresholds": conformal_thresholds,
        "ensemble_tree_disagreement_sd": disagreement,
        "nearest_training_similarity": nearest_similarity,
        "nearest_training_smiles": nearest_smiles,
        "nearest_training_label": nearest_label,
        "nearest_training_class": (
            model_bundle.get("positive_label", "Positive endpoint")
            if nearest_label == 1 else model_bundle.get("negative_label", "Negative endpoint")
        ) if nearest_label is not None else None,
        "similarity_threshold_used": threshold,
        "similarity_screen": (
            "Similarity above user-selected threshold"
            if nearest_similarity is not None and nearest_similarity >= threshold
            else "Low similarity to available training compounds"
        ),
        "warning": (
            "The positive-class score is sigmoid-calibrated from out-of-fold training predictions, "
            "but it is not a probability of real-world harm or a safety determination. The "
            "class-conditional conformal set is calibrated on a separate subset and its "
            "coverage can deteriorate under distribution shift, especially across chemical "
            "scaffolds. Tree disagreement is not a calibrated uncertainty interval. Check "
            "the endpoint definition, assay quality, applicability domain and original evidence."
        ),
    }


def predict_batch(
    model_bundle: dict[str, Any],
    smiles_values: Iterable[str],
    similarity_threshold: float = 0.5,
    classification_threshold: float = 0.5,
):
    """Return one result per input SMILES without aborting the batch on invalid rows."""
    return [
        predict_smiles(
            model_bundle,
            value,
            similarity_threshold=similarity_threshold,
            classification_threshold=classification_threshold,
        )
        for value in smiles_values
    ]


def evaluate_smarts_alerts(smiles: str, alert_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Evaluate user-supplied, source-attributed SMARTS alerts against a molecule."""
    molecule, _ = _canonicalize(smiles)
    if molecule is None:
        raise ValueError("Cannot evaluate structural alerts: invalid SMILES.")
    results = []
    for row_number, row in enumerate(alert_rows, start=1):
        name = str(row.get("alert_name") or row.get("name") or f"Alert {row_number}").strip()
        smarts = str(row.get("smarts") or "").strip()
        if not smarts:
            continue
        pattern = Chem.MolFromSmarts(smarts)
        if pattern is None:
            results.append({
                "alert_name": name,
                "smarts": smarts,
                "status": "invalid SMARTS",
                "match_count": 0,
                "source": str(row.get("source") or ""),
                "notes": str(row.get("notes") or ""),
            })
            continue
        matches = molecule.GetSubstructMatches(pattern, uniquify=True)
        results.append({
            "alert_name": name,
            "smarts": smarts,
            "status": "matched" if matches else "not matched",
            "match_count": len(matches),
            "matched_atom_indices": [list(match) for match in matches],
            "source": str(row.get("source") or ""),
            "notes": str(row.get("notes") or ""),
        })
    return results


def parse_alert_csv(data: bytes) -> list[dict[str, str]]:
    headers, rows = parse_csv_bytes(data, allow_empty=True)
    required = {"alert_name", "smarts", "source"}
    if not required.issubset(set(headers)):
        raise ValueError("Alert CSV must contain: alert_name, smarts, source. Optional: notes.")
    for row_number, row in enumerate(rows, start=2):
        missing_values = [field for field in ("alert_name", "smarts", "source") if not str(row.get(field) or "").strip()]
        if missing_values:
            message = ", ".join(missing_values)
            raise ValueError("Structural alert row " + str(row_number) + " must include non-empty fields: " + message + ".")
    return rows


def toxicity_evidence_from_segments(
    segments: list[dict[str, Any]],
    *,
    input_artifact_name: str | None = None,
    input_artifact_sha256: str | None = None,
) -> list[dict[str, Any]]:
    """Extract candidate endpoint/keyword mentions with exact sentence provenance.

    This is a transparent regex-based evidence finder. It does not resolve compound
    identity, assay context, endpoint semantics or whether a reported value is toxic.
    """
    artifact_name = str(input_artifact_name or "").strip()
    artifact_sha256 = str(input_artifact_sha256 or "").strip().lower()
    if artifact_sha256 and not re.fullmatch(r"[0-9a-f]{64}", artifact_sha256):
        raise ValueError("Input artifact SHA-256 must be a 64-character hexadecimal digest.")
    evidence = []
    seen = set()
    alias_by_fold = {key.casefold(): value for key, value in CHEMICAL_ALIASES.items()}
    for segment_index, segment in enumerate(segments):
        text = str(segment.get("text") or "")
        if not text.strip():
            continue
        # Sentence boundaries are deliberately conservative; source line breaks are kept
        # as whitespace for matching but the original sentence substring is retained.
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])", text.replace("\r", "\n"))
        for sentence_index, sentence in enumerate(sentences):
            sentence = re.sub(r"\s+", " ", sentence).strip()
            if not sentence:
                continue
            endpoint_matches = list(_ENDPOINT_RE.finditer(sentence))
            keyword_matches = list(_KEYWORD_RE.finditer(sentence))
            if not endpoint_matches and not keyword_matches:
                continue
            compound_matches = list(CHEMICAL_ALIAS_RE.finditer(sentence))
            candidate_compounds = sorted({
                alias_by_fold.get(match.group(0).casefold(), match.group(0))
                for match in compound_matches
            })
            for match in endpoint_matches:
                # A nearby number/unit is reported only as a same-sentence candidate.
                tail = sentence[match.end(): match.end() + 100]
                head = sentence[max(0, match.start() - 45): match.start()]
                value_match = _VALUE_UNIT_RE.search(tail) or _VALUE_UNIT_RE.search(head)
                value_text = value_match.group(0).strip() if value_match else ""
                key = (segment_index, sentence_index, match.group(0).casefold(), sentence)
                if key in seen:
                    continue
                seen.add(key)
                location = segment.get("location")
                if not location and segment.get("page") is not None:
                    location = f"Page {segment.get('page')}"
                evidence.append({
                    "evidence_type": "endpoint_mention",
                    "endpoint": re.sub(r"\s+", "", match.group(0)).upper(),
                    "candidate_value_and_unit": value_text or None,
                    "value_association": "same_sentence_candidate_only" if value_text else "not_resolved",
                    "candidate_compounds": candidate_compounds,
                    "compound_association": "same_sentence_candidate_only" if candidate_compounds else "not_resolved",
                    "quote": sentence,
                    "input_artifact_name": artifact_name or str(segment.get("input_artifact_name") or ""),
                    "input_artifact_sha256": artifact_sha256 or str(segment.get("input_artifact_sha256") or ""),
                    "source_location": location or segment.get("member") or "Document location unavailable",
                    "source_page": segment.get("page"),
                    "segment_index": segment_index,
                    "sentence_index": sentence_index,
                })
            for match in keyword_matches:
                key = (segment_index, sentence_index, match.group(0).casefold(), sentence)
                if key in seen:
                    continue
                seen.add(key)
                location = segment.get("location")
                if not location and segment.get("page") is not None:
                    location = f"Page {segment.get('page')}"
                evidence.append({
                    "evidence_type": "toxicity_keyword",
                    "endpoint": match.group(0),
                    "candidate_value_and_unit": None,
                    "value_association": "not_resolved",
                    "candidate_compounds": candidate_compounds,
                    "compound_association": "same_sentence_candidate_only" if candidate_compounds else "not_resolved",
                    "quote": sentence,
                    "input_artifact_name": artifact_name or str(segment.get("input_artifact_name") or ""),
                    "input_artifact_sha256": artifact_sha256 or str(segment.get("input_artifact_sha256") or ""),
                    "source_location": location or segment.get("member") or "Document location unavailable",
                    "source_page": segment.get("page"),
                    "segment_index": segment_index,
                    "sentence_index": sentence_index,
                })
    return evidence


def dataset_template_csv() -> bytes:
    """Return a blank, non-labelled dataset template; no example outcomes are fabricated."""
    content = (
        "compound_id,smiles,endpoint_label,assay,concentration,unit,source,doi\n"
        ",,,,,,,\n"
    )
    return content.encode("utf-8")


def alert_template_csv() -> bytes:
    """Return a blank source-attributed SMARTS alert template."""
    content = "alert_name,smarts,source,notes\n"
    return content.encode("utf-8")


def prepared_dataset_csv(prepared: dict[str, Any]) -> bytes:
    """Export the curated, canonicalized endpoint table without RDKit objects."""
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["source_row", "original_smiles", "canonical_smiles", "binary_label", "raw_label", "murcko_scaffold", "study_ids"],
    )
    writer.writeheader()
    for item in prepared.get("records", []):
        writer.writerow({
            "source_row": item.get("row_number"),
            "original_smiles": item.get("original_smiles"),
            "canonical_smiles": item.get("canonical_smiles"),
            "binary_label": item.get("label"),
            "raw_label": item.get("raw_label"),
            "murcko_scaffold": item.get("scaffold"),
            "study_ids": json.dumps(item.get("study_ids", []), ensure_ascii=False),
        })
    return output.getvalue().encode("utf-8-sig")


def toxicity_evidence_csv(evidence: list[dict[str, Any]]) -> bytes:
    """Export literature-derived endpoint candidates with their provenance."""
    fields = [
        "input_artifact_name", "input_artifact_sha256", "evidence_type", "endpoint",
        "candidate_value_and_unit", "value_association", "candidate_compounds",
        "compound_association", "quote", "source_location", "source_page",
        "segment_index", "sentence_index",
    ]
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for item in evidence:
        row = dict(item)
        row["candidate_compounds"] = json.dumps(row.get("candidate_compounds") or [], ensure_ascii=False)
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


def prediction_results_csv(results: list[dict[str, Any]]) -> bytes:
    """Export single- or batch-prediction outputs without dropping warnings."""
    fields = [
        "valid", "input_smiles", "canonical_smiles", "model_score_positive_class",
        "predicted_class", "ensemble_tree_disagreement_sd",
        "nearest_training_similarity", "nearest_training_smiles", "nearest_training_label", "nearest_training_class",
        "classification_threshold_used", "conformal_alpha", "conformal_prediction_set",
        "conformal_prediction_set_labels", "conformal_set_size", "conformal_thresholds",
        "similarity_threshold_used", "similarity_screen", "error", "warning",
    ]
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(results)
    return output.getvalue().encode("utf-8-sig")


def external_validation_csv(result: dict[str, Any]) -> bytes:
    """Export independent external-validation predictions and provenance fields."""
    fields = [
        "external_row", "original_smiles", "canonical_smiles", "observed_label",
        "true_binary_label", "positive_class_model_score", "predicted_class",
        "classification_threshold", "conformal_prediction_set", "conformal_prediction_set_labels",
        "nearest_training_similarity", "nearest_training_smiles",
        "nearest_training_label", "nearest_training_class", "similarity_screen",
    ]
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(result.get("results", []))
    return output.getvalue().encode("utf-8-sig")
