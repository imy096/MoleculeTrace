"""Curated educational molecule inspection.

This module intentionally restricts detailed analysis and 3D rendering to a small
allow-listed set of familiar, non-hazardous educational/food/biological molecules.
Arbitrary SMILES/InChI strings may be syntax-validated, but are not analysed or
rendered unless their canonical structure exactly matches an allow-listed example.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem, Descriptors, Draw, rdMolDescriptors


EDUCATIONAL_MOLECULES: dict[str, dict[str, str]] = {
    "Water": {
        "smiles": "O",
        "description": "A small polar molecule used to introduce molecular geometry and hydrogen bonding.",
    },
    "Acetic acid": {
        "smiles": "CC(=O)O",
        "description": "A simple carboxylic acid found in vinegar and useful for studying the carboxyl group.",
    },
    "Glycine": {
        "smiles": "NCC(=O)O",
        "description": "The simplest amino acid, containing an amino group and a carboxylic acid group.",
    },
    "Alanine": {
        "smiles": "C[C@@H](C(=O)O)N",
        "description": "A common amino acid used to explore stereochemistry and amino-acid structure.",
    },
    "Lactic acid": {
        "smiles": "C[C@H](O)C(=O)O",
        "description": "An organic acid containing both a hydroxyl group and a carboxylic acid group.",
    },
    "Citric acid": {
        "smiles": "C(C(=O)O)C(CC(=O)O)(C(=O)O)O",
        "description": "A naturally occurring food acid with three carboxylic acid groups and one hydroxyl group.",
    },
    "Glucose": {
        "smiles": "OCC1OC(O)C(O)C(O)C1O",
        "description": "A common monosaccharide used to study rings and multiple hydroxyl groups.",
    },
}

_FUNCTIONAL_GROUP_SMARTS = {
    "Alcohol / hydroxyl": "[OX2H][CX4]",
    "Carboxylic acid": "[CX3](=O)[OX2H1]",
    "Primary amine": "[NX3;H2;!$(NC=O)]",
    "Ether": "[OD2]([#6])[#6]",
    "Carbonyl": "[CX3]=[OX1]",
}
_COMPILED_GROUPS = {
    name: Chem.MolFromSmarts(pattern)
    for name, pattern in _FUNCTIONAL_GROUP_SMARTS.items()
}
_ELEMENT_SYMBOLS = {
    1: "H", 6: "C", 7: "N", 8: "O", 9: "F", 15: "P", 16: "S", 17: "Cl",
}


def _canonical_smiles(molecule) -> str:
    return Chem.MolToSmiles(molecule, canonical=True, isomericSmiles=True)


def _approved_canonical_map() -> dict[str, str]:
    approved: dict[str, str] = {}
    for name, details in EDUCATIONAL_MOLECULES.items():
        molecule = Chem.MolFromSmiles(details["smiles"])
        if molecule is None:  # pragma: no cover - protects library edits
            raise RuntimeError(f"Invalid curated educational structure: {name}")
        approved[_canonical_smiles(molecule)] = name
    return approved


_APPROVED_CANONICAL = _approved_canonical_map()


def validate_identifier(identifier: str, identifier_format: str = "SMILES") -> dict[str, Any]:
    """Validate syntax and identify whether a structure belongs to the curated lab set."""
    raw = str(identifier or "").strip()
    source_format = str(identifier_format or "SMILES").strip().upper()
    if not raw:
        return {"valid": False, "error": "Enter a SMILES or InChI identifier."}
    if source_format == "SMILES":
        molecule = Chem.MolFromSmiles(raw)
    elif source_format == "INCHI":
        try:
            molecule = Chem.MolFromInchi(raw, removeHs=True)
        except Exception:
            molecule = None
    else:
        return {"valid": False, "error": "Choose SMILES or InChI format."}
    if molecule is None:
        return {"valid": False, "error": f"RDKit could not parse this {source_format} identifier."}
    canonical = _canonical_smiles(molecule)
    approved_name = _APPROVED_CANONICAL.get(canonical)
    try:
        inchi = Chem.MolToInchi(molecule)
    except Exception:
        inchi = ""
    return {
        "valid": True,
        "identifier_format": source_format,
        "canonical_smiles": canonical,
        "inchi": inchi,
        "formula": rdMolDescriptors.CalcMolFormula(molecule),
        "approved_for_learning_lab": approved_name is not None,
        "approved_name": approved_name,
        "message": (
            f"Matches the curated educational example: {approved_name}."
            if approved_name
            else "The identifier is syntactically valid, but detailed analysis is limited to the curated educational molecule library."
        ),
    }


def analyze_educational_molecule(name: str) -> dict[str, Any]:
    """Calculate descriptive properties and atom/bond information for an approved example."""
    if name not in EDUCATIONAL_MOLECULES:
        raise ValueError("Choose a molecule from the curated educational library.")
    details = EDUCATIONAL_MOLECULES[name]
    molecule = Chem.MolFromSmiles(details["smiles"])
    if molecule is None:  # pragma: no cover - protected by library validation
        raise ValueError("The curated educational structure could not be parsed.")

    functional_groups = []
    for group_name, pattern in _COMPILED_GROUPS.items():
        matches = molecule.GetSubstructMatches(pattern) if pattern is not None else ()
        if matches:
            functional_groups.append({"group": group_name, "count": len(matches)})

    atoms = []
    for atom in molecule.GetAtoms():
        atoms.append({
            "atom_index": atom.GetIdx(),
            "element": atom.GetSymbol(),
            "atomic_number": atom.GetAtomicNum(),
            "formal_charge": atom.GetFormalCharge(),
            "degree": atom.GetDegree(),
            "hybridization": str(atom.GetHybridization()),
            "aromatic": bool(atom.GetIsAromatic()),
        })

    bonds = []
    for bond in molecule.GetBonds():
        bonds.append({
            "bond_index": bond.GetIdx(),
            "atom_a": bond.GetBeginAtomIdx(),
            "atom_b": bond.GetEndAtomIdx(),
            "element_a": bond.GetBeginAtom().GetSymbol(),
            "element_b": bond.GetEndAtom().GetSymbol(),
            "bond_type": str(bond.GetBondType()),
            "bond_order": float(bond.GetBondTypeAsDouble()),
            "aromatic": bool(bond.GetIsAromatic()),
        })

    return {
        "name": name,
        "description": details["description"],
        "canonical_smiles": _canonical_smiles(molecule),
        "inchi": Chem.MolToInchi(molecule),
        "formula": rdMolDescriptors.CalcMolFormula(molecule),
        "descriptors": {
            "molecular_weight_g_mol": round(float(Descriptors.MolWt(molecule)), 4),
            "calculated_logp": round(float(Descriptors.MolLogP(molecule)), 4),
            "tpsa_angstrom2": round(float(Descriptors.TPSA(molecule)), 4),
            "hydrogen_bond_donors": int(rdMolDescriptors.CalcNumHBD(molecule)),
            "hydrogen_bond_acceptors": int(rdMolDescriptors.CalcNumHBA(molecule)),
            "rotatable_bonds": int(rdMolDescriptors.CalcNumRotatableBonds(molecule)),
            "ring_count": int(rdMolDescriptors.CalcNumRings(molecule)),
            "heavy_atom_count": int(molecule.GetNumHeavyAtoms()),
            "formal_charge": int(Chem.GetFormalCharge(molecule)),
        },
        "functional_groups": functional_groups,
        "atoms": atoms,
        "bonds": bonds,
        "method_note": "Calculated from the curated 2D molecular graph using RDKit. Values are descriptive, not experimental measurements or safety assessments.",
    }


def draw_educational_molecule(name: str):
    """Return a 2D depiction for one curated molecule."""
    if name not in EDUCATIONAL_MOLECULES:
        raise ValueError("Choose a molecule from the curated educational library.")
    molecule = Chem.MolFromSmiles(EDUCATIONAL_MOLECULES[name]["smiles"])
    return Draw.MolToImage(molecule, size=(560, 380), kekulize=True)


def generate_3d_coordinates(name: str) -> dict[str, Any]:
    """Generate a reproducible teaching conformer and atom/bond coordinates."""
    if name not in EDUCATIONAL_MOLECULES:
        raise ValueError("Choose a molecule from the curated educational library.")
    base_molecule = Chem.MolFromSmiles(EDUCATIONAL_MOLECULES[name]["smiles"])
    molecule = Chem.AddHs(base_molecule)
    parameters = AllChem.ETKDGv3()
    parameters.randomSeed = 20261209
    parameters.useSmallRingTorsions = True
    status = AllChem.EmbedMolecule(molecule, parameters)
    if status != 0:
        raise ValueError(f"RDKit could not generate a 3D teaching conformer for {name}.")
    if AllChem.UFFHasAllMoleculeParams(molecule):
        AllChem.UFFOptimizeMolecule(molecule, maxIters=250)

    conformer = molecule.GetConformer()
    positions = np.asarray(conformer.GetPositions(), dtype=float)
    atoms = []
    for atom in molecule.GetAtoms():
        xyz = positions[atom.GetIdx()]
        atoms.append({
            "atom_index": atom.GetIdx(),
            "element": atom.GetSymbol(),
            "atomic_number": atom.GetAtomicNum(),
            "x": float(xyz[0]),
            "y": float(xyz[1]),
            "z": float(xyz[2]),
            "formal_charge": atom.GetFormalCharge(),
        })

    bonds = []
    for bond in molecule.GetBonds():
        atom_a = bond.GetBeginAtomIdx()
        atom_b = bond.GetEndAtomIdx()
        distance = float(np.linalg.norm(positions[atom_a] - positions[atom_b]))
        bonds.append({
            "bond_index": bond.GetIdx(),
            "atom_a": atom_a,
            "atom_b": atom_b,
            "bond_type": str(bond.GetBondType()),
            "bond_order": float(bond.GetBondTypeAsDouble()),
            "distance_angstrom": round(distance, 4),
        })

    return {
        "name": name,
        "coordinate_method": "RDKit ETKDGv3 conformer generation followed by UFF geometry optimisation when parameters are available.",
        "atoms": atoms,
        "bonds": bonds,
        "atom_count": len(atoms),
        "bond_count": len(bonds),
        "coordinates": positions.tolist(),
        "warning": "This is an illustrative computed conformer, not an experimentally measured geometry. Bond lengths and geometry depend on the conformer and force-field model.",
    }


def approved_molecule_for_identifier(identifier: str, identifier_format: str = "SMILES") -> str | None:
    """Return the curated molecule name only when the identifier is allow-listed."""
    result = validate_identifier(identifier, identifier_format)
    return result.get("approved_name") if result.get("valid") else None
