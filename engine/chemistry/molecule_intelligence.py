"""MoleculeTrace molecular intelligence algorithms.

Provides source-aware extraction of explicitly labelled SMILES/InChI identifiers,
structure standardisation for analysis, fingerprints, similarity, clustering,
scaffold grouping, functional-group screening and a conservative property-regression
workflow for researcher-supplied physical-property data.

No biological activity, toxicity, safety or harmful-substance ranking is inferred.
"""
from __future__ import annotations

import csv
import io
import math
import re
from collections import Counter, defaultdict
from typing import Any, Iterable

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors
from rdkit.Chem.Scaffolds import MurckoScaffold
from rdkit.ML.Cluster import Butina
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ENGINE_VERSION = "1.0.0"
MAX_MOLECULES = 500
MAX_SIMILARITY_MOLECULES = 250

# Only explicit labels are treated as structure candidates. This avoids treating
# arbitrary prose fragments as SMILES and preserves reviewable source context.
_SMILES_LABEL = re.compile(
    r"(?i)\b(?:canonical\s+)?smiles(?:\s+string)?\s*[:=]\s*[\x60'\" ]?([^\s,;|\x60'\"<>]+)"
)
_INCHI = re.compile(r"InChI=1S?/[A-Za-z0-9.+,;()\-*/?]+")
_INCHI_LABEL = re.compile(r"(?i)\bInChI\s*[:=]\s*(InChI=1S?/[A-Za-z0-9.+,;()\-*/?]+)")
_TRAILING = ".,:;)]}>"

FUNCTIONAL_GROUP_SMARTS = {
    "Alcohol": "[OX2H][CX4]",
    "Phenol": "[OX2H][c]",
    "Ether": "[OD2]([#6])[#6]",
    "Aldehyde": "[CX3H1](=O)[#6]",
    "Ketone": "[#6][CX3](=O)[#6]",
    "Carboxylic acid": "[CX3](=O)[OX2H1]",
    "Ester": "[CX3](=O)[OX2][#6]",
    "Amide": "[NX3][CX3](=[OX1])[#6]",
    "Amine": "[NX3;H2,H1;!$(NC=O)]",
    "Nitrile": "[C]#[N]",
    "Nitro": "[N+](=O)[O-]",
    "Sulfonyl": "[SX4](=O)(=O)",
    "Aryl halide": "[c][F,Cl,Br,I]",
    "Alkyl halide": "[CX4][F,Cl,Br,I]",
    "Alkene": "[CX3]=[CX3]",
    "Alkyne": "[CX2]#[CX2]",
}
_COMPILED_SMARTS = {
    name: Chem.MolFromSmarts(pattern)
    for name, pattern in FUNCTIONAL_GROUP_SMARTS.items()
}
DESCRIPTOR_FUNCTIONS = (
    ("MolWt", Descriptors.MolWt),
    ("MolLogP", Descriptors.MolLogP),
    ("TPSA", Descriptors.TPSA),
    ("HBD", rdMolDescriptors.CalcNumHBD),
    ("HBA", rdMolDescriptors.CalcNumHBA),
    ("RotatableBonds", rdMolDescriptors.CalcNumRotatableBonds),
    ("RingCount", rdMolDescriptors.CalcNumRings),
    ("AromaticRings", rdMolDescriptors.CalcNumAromaticRings),
    ("FractionCSP3", rdMolDescriptors.CalcFractionCSP3),
    ("HeavyAtoms", lambda mol: mol.GetNumHeavyAtoms()),
    ("FormalCharge", Chem.GetFormalCharge),
    ("LabuteASA", rdMolDescriptors.CalcLabuteASA),
    ("QED", None),
)


def _clean_identifier(value: str) -> str:
    value = str(value or "").strip().strip("`'\\"")
    while value and value[-1] in _TRAILING:
        value = value[:-1]
    return value


def parse_structure(identifier: str) -> tuple[Any | None, str | None, str | None]:
    """Parse SMILES or InChI and return molecule, canonical isomeric SMILES, format."""
    raw = _clean_identifier(identifier)
    if not raw:
        return None, None, None
    if raw.startswith("InChI="):
        try:
            mol = Chem.MolFromInchi(raw, removeHs=True)
        except Exception:
            mol = None
        source_format = "InChI"
    else:
        try:
            mol = Chem.MolFromSmiles(raw)
        except Exception:
            mol = None
        source_format = "SMILES"
    if mol is None:
        return None, None, source_format
    return mol, Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True), source_format


def extract_molecules_from_segments(segments: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Find explicitly labelled SMILES/InChI in document segments, retaining provenance."""
    candidates: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    for segment_index, segment in enumerate(segments):
        text = str(segment.get("text") or "")
        location = str(segment.get("location") or (
            f"Page {segment.get('page')}" if segment.get("page") is not None else f"Segment {segment_index + 1}"
        ))
        matches: list[tuple[int, str, str]] = []
        for match in _SMILES_LABEL.finditer(text):
            matches.append((match.start(1), match.group(1), "SMILES"))
        for match in _INCHI.finditer(text):
            matches.append((match.start(), match.group(0), "InChI"))
        for match in _INCHI_LABEL.finditer(text):
            matches.append((match.start(1), match.group(1), "InChI"))
        # De-duplicate same-position detections and process in source order.
        seen_positions = set()
        for position, raw, source_format in sorted(matches):
            if position in seen_positions:
                continue
            seen_positions.add(position)
            raw = _clean_identifier(raw)
            mol, canonical, parsed_format = parse_structure(raw)
            context = text[max(0, position - 180):min(len(text), position + len(raw) + 180)].strip()
            item = {
                "source_identifier": raw,
                "source_format": source_format,
                "canonical_smiles": canonical,
                "location": location,
                "source_context": context,
                "segment_index": segment_index,
            }
            if mol is None:
                invalid.append({**item, "review_note": "Could not parse this candidate; verify it against the source."})
                continue
            candidates.append(item)

    unique: dict[str, dict[str, Any]] = {}
    for item in candidates:
        key = item["canonical_smiles"]
        if key not in unique:
            unique[key] = {**item, "source_occurrences": 1, "source_locations": [item["location"]]}
        else:
            unique[key]["source_occurrences"] += 1
            if item["location"] not in unique[key]["source_locations"]:
                unique[key]["source_locations"].append(item["location"])
    records = list(unique.values())
    for index, item in enumerate(records, start=1):
        item["molecule_id"] = f"MTM-{index:04d}"
    return {
        "engine_version": ENGINE_VERSION,
        "candidate_count": len(candidates) + len(invalid),
        "valid_occurrences": len(candidates),
        "unique_molecules": len(records),
        "records": records,
        "invalid_candidates": invalid,
        "method_note": (
            "Only explicitly labelled SMILES and InChI identifiers are extracted. "
            "Chemical names, images, reaction schemes and unlabelled formula-like text are not converted to structures."
        ),
    }


def _mol_from_record(record: dict[str, Any]):
    mol, canonical, _ = parse_structure(record.get("canonical_smiles") or record.get("smiles") or "")
    if mol is None:
        raise ValueError(f"Invalid molecular structure in record {record.get('molecule_id', '')}.")
    return mol, canonical


def molecular_descriptors(mol) -> dict[str, float]:
    from rdkit.Chem import QED
    values = {}
    for name, function in DESCRIPTOR_FUNCTIONS:
        values[name] = float(QED.qed(mol) if function is None else function(mol))
    return values


def molecular_fingerprint(mol, radius: int = 2, n_bits: int = 2048):
    return AllChem.GetMorganFingerprintAsBitVect(mol, radius, nBits=n_bits)


def analyze_molecule_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not records:
        return []
    if len(records) > MAX_MOLECULES:
        raise ValueError(f"Please analyse no more than {MAX_MOLECULES} unique molecules at a time.")
    output = []
    for record in records:
        mol, canonical = _mol_from_record(record)
        scaffold_mol = MurckoScaffold.GetScaffoldForMol(mol)
        scaffold = Chem.MolToSmiles(scaffold_mol, canonical=True) if scaffold_mol.GetNumAtoms() else "ACYCLIC"
        groups = {
            name: len(mol.GetSubstructMatches(pattern))
            for name, pattern in _COMPILED_SMARTS.items()
            if pattern is not None and mol.HasSubstructMatch(pattern)
        }
        output.append({
            **record,
            "canonical_smiles": canonical,
            "formula": rdMolDescriptors.CalcMolFormula(mol),
            "molecular_weight": round(float(Descriptors.MolWt(mol)), 4),
            "scaffold": scaffold,
            "descriptors": molecular_descriptors(mol),
            "functional_groups": groups,
            "fingerprint": molecular_fingerprint(mol),
        })
    return output


def pairwise_similarity(records: list[dict[str, Any]], *, min_similarity: float = 0.0) -> list[dict[str, Any]]:
    if len(records) > MAX_SIMILARITY_MOLECULES:
        raise ValueError(f"Similarity analysis is limited to {MAX_SIMILARITY_MOLECULES} molecules per run.")
    if not 0.0 <= min_similarity <= 1.0:
        raise ValueError("Similarity threshold must be between 0 and 1.")
    analysed = records if records and "fingerprint" in records[0] else analyze_molecule_records(records)
    fingerprints = [item["fingerprint"] for item in analysed]
    pairs = []
    for i in range(len(fingerprints)):
        similarities = DataStructs.BulkTanimotoSimilarity(fingerprints[i], fingerprints[i + 1:])
        for offset, score in enumerate(similarities, start=i + 1):
            if score >= min_similarity:
                pairs.append({
                    "molecule_a": analysed[i].get("molecule_id", f"M{i + 1}"),
                    "molecule_b": analysed[offset].get("molecule_id", f"M{offset + 1}"),
                    "similarity": round(float(score), 4),
                })
    return sorted(pairs, key=lambda row: row["similarity"], reverse=True)


def cluster_molecules(records: list[dict[str, Any]], *, similarity_cutoff: float = 0.6) -> list[dict[str, Any]]:
    """Cluster molecules with Morgan radius-2 fingerprints and Butina distance cutoff."""
    if not 0.0 < similarity_cutoff <= 1.0:
        raise ValueError("Similarity cutoff must be greater than 0 and no more than 1.")
    if not records:
        return []
    if len(records) > MAX_SIMILARITY_MOLECULES:
        raise ValueError(f"Clustering is limited to {MAX_SIMILARITY_MOLECULES} molecules per run.")
    analysed = records if "fingerprint" in records[0] else analyze_molecule_records(records)
    fps = [item["fingerprint"] for item in analysed]
    distances = []
    for i in range(1, len(fps)):
        similarities = DataStructs.BulkTanimotoSimilarity(fps[i], fps[:i])
        distances.extend(1.0 - value for value in similarities)
    clusters = Butina.ClusterData(
        distances, len(fps), 1.0 - similarity_cutoff,
        isDistData=True, reordering=True,
    )
    output = []
    for cluster_number, members in enumerate(clusters, start=1):
        scaffolds = Counter(analysed[index].get("scaffold", "") for index in members)
        output.append({
            "cluster": cluster_number,
            "size": len(members),
            "members": [analysed[index].get("molecule_id", f"M{index + 1}") for index in members],
            "dominant_scaffold": scaffolds.most_common(1)[0][0] if scaffolds else "",
        })
    return output


def scaffold_summary(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    analysed = records if records and "scaffold" in records[0] else analyze_molecule_records(records)
    grouped: dict[str, list[str]] = defaultdict(list)
    for index, item in enumerate(analysed, start=1):
        grouped[item["scaffold"]].append(item.get("molecule_id", f"M{index}"))
    return [
        {"scaffold": scaffold, "count": len(members), "molecule_ids": members}
        for scaffold, members in sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0]))
    ]


def molecule_records_csv(records: list[dict[str, Any]]) -> bytes:
    analysed = records if records and "descriptors" in records[0] else analyze_molecule_records(records)
    output = io.StringIO(newline="")
    fields = [
        "molecule_id", "source_identifier", "source_format", "canonical_smiles",
        "formula", "molecular_weight", "scaffold", "source_occurrences",
        "source_locations", *[name for name, _ in DESCRIPTOR_FUNCTIONS],
        "functional_groups",
    ]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for item in analysed:
        row = {**item, **item["descriptors"]}
        row["source_locations"] = " | ".join(item.get("source_locations", []))
        row["functional_groups"] = "; ".join(
            f"{name}:{count}" for name, count in item.get("functional_groups", {}).items()
        )
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


def _scaffold_group(mol, canonical: str) -> str:
    scaffold = MurckoScaffold.GetScaffoldForMol(mol)
    # Empty Murcko scaffolds are not all treated as one giant group. Use the
    # canonical acyclic structure as a conservative individual group identifier.
    if scaffold.GetNumAtoms() == 0:
        return f"ACYCLIC::{canonical}"
    return Chem.MolToSmiles(scaffold, canonical=True)


def _regression_features(molecules: list[Any]) -> np.ndarray:
    from rdkit.Chem import QED
    rows = []
    for mol in molecules:
        descriptors = [
            float(Descriptors.MolWt(mol)),
            float(Descriptors.MolLogP(mol)),
            float(Descriptors.TPSA(mol)),
            float(rdMolDescriptors.CalcNumHBD(mol)),
            float(rdMolDescriptors.CalcNumHBA(mol)),
            float(rdMolDescriptors.CalcNumRotatableBonds(mol)),
            float(rdMolDescriptors.CalcNumRings(mol)),
            float(rdMolDescriptors.CalcNumAromaticRings(mol)),
            float(rdMolDescriptors.CalcFractionCSP3(mol)),
            float(mol.GetNumHeavyAtoms()),
            float(Chem.GetFormalCharge(mol)),
            float(QED.qed(mol)),
        ]
        fp = molecular_fingerprint(mol, radius=2, n_bits=1024)
        bits = np.zeros((1024,), dtype=np.float32)
        DataStructs.ConvertToNumpyArray(fp, bits)
        rows.append(np.concatenate([np.asarray(descriptors, dtype=np.float32), bits]))
    return np.vstack(rows)


def train_physical_property_model(
    rows: list[dict[str, Any]],
    smiles_column: str,
    value_column: str,
    *,
    property_name: str,
    units: str,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train and hold out a scaffold-grouped model for a physical property.

    The property name is restricted to non-hazard physical properties in the UI.
    At least 40 unique valid structures and 8 chemical groups are required.
    """
    allowed = {
        "Water solubility (logS)", "Melting point", "Boiling point",
        "Density", "Refractive index", "Experimental logP",
    }
    if property_name not in allowed:
        raise ValueError("Choose a supported physical-property endpoint.")
    if not units.strip():
        raise ValueError("Specify the measurement units.")
    records, rejected, seen = [], [], set()
    for row_number, row in enumerate(rows, start=2):
        raw_smiles = str(row.get(smiles_column, "") or "").strip()
        raw_value = str(row.get(value_column, "") or "").strip().replace(",", ".")
        mol, canonical, _ = parse_structure(raw_smiles)
        try:
            value = float(raw_value)
        except ValueError:
            value = math.nan
        if mol is None or not math.isfinite(value):
            rejected.append({"row": row_number, "reason": "Invalid structure or non-numeric property value."})
            continue
        if canonical in seen:
            rejected.append({"row": row_number, "reason": "Duplicate canonical structure; review or aggregate replicates explicitly."})
            continue
        seen.add(canonical)
        records.append({
            "smiles": canonical, "mol": mol, "value": value,
            "group": _scaffold_group(mol, canonical),
        })
    if len(records) < 40:
        raise ValueError(f"Only {len(records)} unique valid structures remain. At least 40 are required for this research workflow.")
    y = np.asarray([item["value"] for item in records], dtype=float)
    groups = np.asarray([item["group"] for item in records], dtype=object)
    unique_groups = len(set(groups))
    if unique_groups < 8:
        raise ValueError(f"Only {unique_groups} distinct scaffold/acyclic groups remain. At least 8 are required.")
    X = _regression_features([item["mol"] for item in records])
    splitter = GroupShuffleSplit(n_splits=30, test_size=0.2, random_state=random_state)
    selected_split = None
    for train_idx, test_idx in splitter.split(X, y, groups):
        if len(set(groups[train_idx])) >= 5 and len(set(groups[test_idx])) >= 2 and len(test_idx) >= 8:
            selected_split = (train_idx, test_idx)
            break
    if selected_split is None:
        raise ValueError("Could not create a useful scaffold-disjoint holdout. Add more diverse compounds.")
    train_idx, test_idx = selected_split
    X_train, X_test = X[train_idx], X[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]
    group_train = groups[train_idx]
    n_splits = min(5, len(set(group_train)))
    cv = GroupKFold(n_splits=n_splits)
    candidates = {
        "Random Forest": RandomForestRegressor(
            n_estimators=220, min_samples_leaf=2, max_features=0.8,
            random_state=random_state, n_jobs=-1,
        ),
        "Extra Trees": ExtraTreesRegressor(
            n_estimators=220, min_samples_leaf=2, max_features=0.8,
            random_state=random_state, n_jobs=-1,
        ),
    }
    comparisons = []
    fitted = {}
    for name, estimator in candidates.items():
        scores = cross_val_score(
            estimator, X_train, y_train, groups=group_train,
            cv=cv, scoring="neg_mean_absolute_error", n_jobs=1,
        )
        fitted_estimator = estimator.fit(X_train, y_train)
        comparisons.append({
            "model": name,
            "group_cv_mae_mean": float(-np.mean(scores)),
            "group_cv_mae_std": float(np.std(scores)),
            "folds": n_splits,
        })
        fitted[name] = fitted_estimator
    comparisons.sort(key=lambda item: item["group_cv_mae_mean"])
    chosen = comparisons[0]["model"]
    model = fitted[chosen]
    prediction = np.asarray(model.predict(X_test), dtype=float)
    baseline_value = float(np.median(y_train))
    baseline_prediction = np.full_like(y_test, baseline_value)
    mae = float(mean_absolute_error(y_test, prediction))
    rmse = float(np.sqrt(mean_squared_error(y_test, prediction)))
    baseline_mae = float(mean_absolute_error(y_test, baseline_prediction))
    metrics = {
        "n_test": int(len(test_idx)),
        "mae": mae,
        "rmse": rmse,
        "r2": float(r2_score(y_test, prediction)) if len(y_test) >= 2 else None,
        "baseline_median_mae": baseline_mae,
        "beats_median_baseline": bool(mae < baseline_mae),
    }
    train_fps = [molecular_fingerprint(records[i]["mol"]) for i in train_idx]
    return {
        "model": model,
        "model_name": chosen,
        "property_name": property_name,
        "units": units.strip(),
        "comparisons": comparisons,
        "metrics": metrics,
        "training_smiles": [records[i]["smiles"] for i in train_idx],
        "training_fingerprints": train_fps,
        "training_rows": int(len(train_idx)),
        "test_rows": int(len(test_idx)),
        "unique_scaffold_groups": unique_groups,
        "rejected_rows": rejected,
        "random_state": int(random_state),
        "validation_method": "Scaffold-group holdout test; model selection uses GroupKFold on training compounds only.",
        "scientific_note": (
            "Research estimate for the named physical-property endpoint and supplied dataset only. "
            "No safety, toxicity, efficacy or regulatory inference is made. Independent external validation is still required."
        ),
    }


def predict_physical_property(model_bundle: dict[str, Any], smiles: str) -> dict[str, Any]:
    mol, canonical, _ = parse_structure(smiles)
    if mol is None:
        return {"valid": False, "error": "Invalid SMILES or InChI structure."}
    features = _regression_features([mol])
    prediction = float(model_bundle["model"].predict(features)[0])
    fp = molecular_fingerprint(mol)
    similarities = DataStructs.BulkTanimotoSimilarity(fp, model_bundle["training_fingerprints"])
    nearest = max(similarities) if similarities else None
    trees = getattr(model_bundle["model"], "estimators_", [])
    tree_values = np.asarray([tree.predict(features)[0] for tree in trees], dtype=float) if len(trees) else np.asarray([])
    spread = float(np.std(tree_values, ddof=1)) if len(tree_values) > 1 else None
    return {
        "valid": True,
        "canonical_smiles": canonical,
        "predicted_value": prediction,
        "units": model_bundle["units"],
        "nearest_training_similarity": float(nearest) if nearest is not None else None,
        "tree_prediction_spread": spread,
        "applicability_note": (
            "Low nearest-neighbour similarity: prediction may be an extrapolation."
            if nearest is not None and nearest < 0.3
            else "Nearest-neighbour similarity is shown as context, not a guarantee of reliability."
        ),
        "warning": model_bundle["scientific_note"],
    }
