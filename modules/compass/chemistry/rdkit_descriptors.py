"""Run by a Python with RDKit (not imported by Azimuth): descriptors of the records of an SDF, one JSON line each.

    python -I rdkit_descriptors.py in.sdf [query.json]

query.json (0.329.0, the table of a series): {"smarts": "…"} — the atoms of each record matching the substructure
(SMARTS; a SMILES is a SMARTS too) as "match": [[atoms], …] (none: []); {"reference": k} or {"reference_smiles": "…"}
— "similarity": the Tanimoto coefficient of the Morgan fingerprints (radius 2, 2048 bits; ECFP4 — Rogers, Hahn, J.
Chem. Inf. Model. 50, 742 (2010)) to record k (from 0) or to that molecule; and every line has "smiles" (canonical).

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


def _fingerprint(mol):
    from rdkit.Chem import rdFingerprintGenerator

    return rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048).GetFingerprint(Chem.RemoveHs(mol))


def main(source, query_path=None):
    RDLogger.DisableLog('rdApp.*')
    query = json.load(open(query_path, encoding='utf-8')) if query_path else {}
    pattern = Chem.MolFromSmarts(query['smarts']) if query.get('smarts') else None
    if query.get('smarts') and pattern is None:
        print(json.dumps({'ok': False, 'why': 'SMARTS', 'query': True}), flush=True)
        return
    mols = list(Chem.SDMolSupplier(source, removeHs=False, sanitize=False))
    reference = None
    if query.get('reference_smiles'):
        reference = Chem.MolFromSmiles(query['reference_smiles'])
        if reference is None:
            print(json.dumps({'ok': False, 'why': 'SMILES', 'query': True}), flush=True)
            return
    lines, prints = [], []
    for mol in mols:
        try:
            if mol is None:
                raise ValueError('RDKit could not read the record')
            line = describe(mol)
            line['smiles'] = Chem.MolToSmiles(Chem.RemoveHs(mol))
            if pattern is not None:
                line['match'] = [list(m) for m in mol.GetSubstructMatches(pattern, uniquify=True, maxMatches=100)]
            prints.append(_fingerprint(mol) if 'reference' in query or reference is not None else None)
        except Exception as exc:  # noqa: BLE001 — said for that record, the others go on
            line = {'ok': False, 'why': str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__}
            prints.append(None)
        lines.append(line)
    target = None
    if reference is not None:
        target = _fingerprint(reference)
    elif 'reference' in query and 0 <= int(query['reference']) < len(prints):
        target = prints[int(query['reference'])]
    if target is not None:
        from rdkit import DataStructs

        for line, fp in zip(lines, prints):
            if fp is not None:
                line['similarity'] = DataStructs.TanimotoSimilarity(target, fp)
    for line in lines:
        print(json.dumps(line), flush=True)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
