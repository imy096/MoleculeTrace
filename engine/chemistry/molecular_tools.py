
from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors, Draw, QED


def analyze_smiles(smiles):
    """Validate a SMILES string and calculate molecular properties."""

    molecule = Chem.MolFromSmiles(smiles)

    if molecule is None:
        return {
            "valid": False,
            "error": "Invalid SMILES structure."
        }

    return {
        "valid": True,
        "canonical_smiles": Chem.MolToSmiles(molecule),
        "formula": rdMolDescriptors.CalcMolFormula(molecule),
        "molecular_weight": round(
            Descriptors.MolWt(molecule), 3
        ),
        "logP": round(Descriptors.MolLogP(molecule), 3),
        "TPSA": round(
            Descriptors.TPSA(molecule), 3
        ),
        "H_bond_donors": rdMolDescriptors.CalcNumHBD(molecule),
        "H_bond_acceptors": rdMolDescriptors.CalcNumHBA(molecule),
        "rotatable_bonds": rdMolDescriptors.CalcNumRotatableBonds(molecule),
        "ring_count": rdMolDescriptors.CalcNumRings(molecule),
        "aromatic_ring_count": rdMolDescriptors.CalcNumAromaticRings(molecule),
        "fraction_csp3": round(rdMolDescriptors.CalcFractionCSP3(molecule), 3),
        "formal_charge": Chem.GetFormalCharge(molecule),
        "qed": round(QED.qed(molecule), 3),
        "heavy_atoms": molecule.GetNumHeavyAtoms()
    }


def draw_molecule(smiles):
    """Generate a 2D image of a valid molecular structure."""

    molecule = Chem.MolFromSmiles(smiles)

    if molecule is None:
        return None

    return Draw.MolToImage(
        molecule,
        size=(500, 350),
        kekulize=True
    )


def draw_molecule_highlighted(smiles, atom_indices, size=(600, 420)):
    """Draw a valid molecule and highlight atom indices returned by a SMARTS match.

    Highlighting communicates a substructure match only; it does not imply that
    the highlighted fragment is causal or toxic.
    """
    molecule = Chem.MolFromSmiles(str(smiles or "").strip())
    if molecule is None:
        return None
    valid_indices = sorted({
        int(index) for index in (atom_indices or [])
        if isinstance(index, (int, float)) and 0 <= int(index) < molecule.GetNumAtoms()
    })
    if not valid_indices:
        return Draw.MolToImage(molecule, size=size, kekulize=True)
    return Draw.MolToImage(
        molecule,
        size=size,
        kekulize=True,
        highlightAtoms=valid_indices,
        highlightColor=(1.0, 0.78, 0.25),
    )
