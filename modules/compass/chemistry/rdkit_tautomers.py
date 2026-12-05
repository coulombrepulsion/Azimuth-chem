"""Run by a Python with RDKit (not imported by Azimuth): the tautomers of the first record of an SDF in 3D.

    python -I rdkit_tautomers.py in.sdf out.sdf [limit]

The record keeps its explicit hydrogens and formal charges. RDKit's TautomerEnumerator (rdMolStandardize; the rules of
Sitzmann et al., J. Comput. Aided Mol. Des. 24, 521 (2010)) lists its tautomers — at most limit (20) — the canonical
one first; each gets its hydrogens, 3D coordinates (ETKDGv3, the lowest of 8 conformers after MMFF94; UFF when MMFF has
no parameters) and the data items «SMILES», «Tautomer» (its number from 1), «Canonical» (yes / no), «Field» (MMFF94,
UFF or ETKDG) and «Energy» (kcal/mol of that field — a guide only: a force field does not weigh tautomers well).
Standard library and RDKit only. Errors: one line «error: …» on the standard output, exit code 1.
"""

import sys

from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem
from rdkit.Chem.MolStandardize import rdMolStandardize


def embedded(mol, seed=0xA21, count=8):
    mol = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = seed
    ids = list(AllChem.EmbedMultipleConfs(mol, numConfs=count, params=params))
    if not ids:
        params.useRandomCoords = True
        ids = list(AllChem.EmbedMultipleConfs(mol, numConfs=count, params=params))
    if not ids:
        raise ValueError('ETKDG did not embed it')
    field, energies = 'ETKDG', [0.0] * len(ids)
    if AllChem.MMFFHasAllMoleculeParams(mol):
        field, results = 'MMFF94', AllChem.MMFFOptimizeMoleculeConfs(mol, maxIters=2000)
        energies = [e for _, e in results]
    elif AllChem.UFFHasAllMoleculeParams(mol):
        field, results = 'UFF', AllChem.UFFOptimizeMoleculeConfs(mol, maxIters=2000)
        energies = [e for _, e in results]
    best = min(range(len(ids)), key=lambda k: energies[k])
    conf = mol.GetConformer(ids[best])
    out = Chem.Mol(mol)
    out.RemoveAllConformers()
    out.AddConformer(Chem.Conformer(conf), assignId=True)
    return out, field, energies[best]


def main(source, target, limit=20):
    RDLogger.DisableLog('rdApp.*')
    supplier = Chem.SDMolSupplier(source, removeHs=False)
    mol = next(iter(supplier), None)
    if mol is None:
        print('error: RDKit could not read the structure')
        sys.exit(1)
    enumerator = rdMolStandardize.TautomerEnumerator()
    enumerator.SetMaxTautomers(int(limit))
    plain = Chem.RemoveHs(mol)
    canonical = Chem.MolToSmiles(enumerator.Canonicalize(plain))
    found = [Chem.MolToSmiles(t) for t in enumerator.Enumerate(plain)]
    smiles = [canonical] + [s for s in dict.fromkeys(found) if s != canonical]
    writer = Chem.SDWriter(target)
    done = 0
    for k, text in enumerate(smiles[:int(limit)], start=1):
        try:
            made, field, energy = embedded(Chem.MolFromSmiles(text))
        except Exception as exc:  # noqa: BLE001 — that tautomer left out, the others go on
            print(f'skipped {text}: {exc}', flush=True)
            continue
        made.SetProp('_Name', f'tautomer {k}')
        made.SetProp('SMILES', text)
        made.SetProp('Tautomer', str(k))
        made.SetProp('Canonical', 'yes' if text == canonical else 'no')
        made.SetProp('Field', field)
        made.SetProp('Energy', f'{energy:.2f}')
        writer.write(made)
        done += 1
        print(f'{done} {len(smiles)}', flush=True)
    writer.close()
    if not done:
        print('error: no tautomer could be put in 3D')
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 20)
