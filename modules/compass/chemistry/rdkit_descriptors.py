"""Run by a Python with RDKit (not imported by Azimuth): descriptors of the records of an SDF, one JSON line each.

    python -I rdkit_descriptors.py in.sdf

Every record keeps its explicit hydrogens and bonds (no hydrogens added); per record a line
{"ok": true, "logp": …, "mr": …, "tpsa": …, "donors": …, "acceptors": …, "rotatable": …, "weight": …, "heavy": …,
"rings": …, "aromatic_rings": …} — Crippen logP and molar refractivity (Wildman & Crippen 1999), TPSA (Ertl 2000, N
and O only, as Spartan and most tables), the donors (NH + OH) and acceptors (N + O) of the rule of five of Lipinski
(CalcNumLipinskiHBD / HBA), the rotatable bonds, the average molecular weight; or {"ok": false, "why": "…"}.
Standard library and RDKit only.
"""

import json
import sys

from rdkit import Chem, RDLogger
from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors


def describe(mol):
    for atom in mol.GetAtoms():
        atom.SetNoImplicit(True)
    Chem.SanitizeMol(mol)
    return {'ok': True, 'logp': Crippen.MolLogP(mol), 'mr': Crippen.MolMR(mol), 'tpsa': rdMolDescriptors.CalcTPSA(mol),
            'donors': rdMolDescriptors.CalcNumLipinskiHBD(mol), 'acceptors': rdMolDescriptors.CalcNumLipinskiHBA(mol),
            'rotatable': rdMolDescriptors.CalcNumRotatableBonds(mol), 'weight': Descriptors.MolWt(mol),
            'heavy': mol.GetNumHeavyAtoms(), 'rings': rdMolDescriptors.CalcNumRings(mol),
            'aromatic_rings': rdMolDescriptors.CalcNumAromaticRings(mol)}


def main(source):
    RDLogger.DisableLog('rdApp.*')
    for mol in Chem.SDMolSupplier(source, removeHs=False, sanitize=False):
        try:
            if mol is None:
                raise ValueError('RDKit could not read the record')
            line = describe(mol)
        except Exception as exc:  # noqa: BLE001 — said for that record, the others go on
            line = {'ok': False, 'why': str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__}
        print(json.dumps(line), flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
