"""Run by a Python with RDKit (not imported by Azimuth): MMFF94 (or MMFF94s) minimum of the first record of an SDF.

    python -I rdkit_mmff.py in.sdf out.sdf variant [fixed]

variant — MMFF94 or MMFF94s; fixed — the numbers (from 0) of the atoms held in place, comma separated. The record keeps
its atoms, their order, its bonds and explicit hydrogens (no hydrogens added). Written: out.sdf with the new
coordinates, and on the standard output one JSON line {"ok": true, "start": E₀, "energy": E, "converged": bool,
"steps": n} (kcal/mol) or {"ok": false, "why": "…"}. Standard library and RDKit only.
"""

import json
import sys

from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem

STEPS = 2000  # iterations of one call of Minimize; up to ROUNDS calls
ROUNDS = 10


def optimize(mol, variant, fixed):
    for atom in mol.GetAtoms():
        atom.SetNoImplicit(True)
    Chem.SanitizeMol(mol)
    props = AllChem.MMFFGetMoleculeProperties(mol, mmffVariant=variant)
    if props is None:
        raise ValueError(f'{variant} has no parameters for this structure (an unusual atom type or valence)')
    field = AllChem.MMFFGetMoleculeForceField(mol, props)
    for i in fixed:
        field.AddFixedPoint(i)
    field.Initialize()
    start = field.CalcEnergy()
    code, rounds = 1, 0
    while code == 1 and rounds < ROUNDS:
        code = field.Minimize(maxIts=STEPS)
        rounds += 1
    return {'ok': True, 'start': start, 'energy': field.CalcEnergy(), 'converged': code == 0, 'steps': rounds * STEPS}


def main(source, target, variant, fixed):
    RDLogger.DisableLog('rdApp.*')
    mol = next(iter(Chem.SDMolSupplier(source, removeHs=False, sanitize=False)), None)
    try:
        if mol is None:
            raise ValueError('RDKit could not read the record')
        line = optimize(mol, variant, fixed)
        Chem.MolToMolFile(mol, target, kekulize=False)
    except Exception as exc:  # noqa: BLE001 — said, Azimuth keeps the structure
        line = {'ok': False, 'why': str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__}
    print(json.dumps(line), flush=True)


if __name__ == '__main__':
    held = sys.argv[4] if len(sys.argv) > 4 else ''
    main(sys.argv[1], sys.argv[2], sys.argv[3], [int(x) for x in held.split(',') if x])
