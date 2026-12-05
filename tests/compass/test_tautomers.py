"""The tautomers by RDKit (tautomers.py), where RDKit is on the computer."""

import pytest

from modules.compass.chemistry import embed3d, tautomers
from modules.compass.chemistry.formats import read_sdf_records, sdf_properties
from modules.compass.chemistry.formats_smiles import from_smiles


def python():
    found = embed3d.find_python(None)
    if found is None:
        pytest.skip('no Python with RDKit on this computer')
    return found


@pytest.mark.parametrize('smiles,least,expected', [
    ('Oc1ccccn1', 2, {'O=c1cccc[nH]1', 'Oc1ccccn1'}),  # 2-hydroxypyridine ⇄ 2-pyridone
    ('CC(=O)CC(C)=O', 2, {'CC(=O)CC(C)=O', 'CC(=O)C=C(C)O'}),  # acetylacetone: diketone ⇄ enol
])
def test_tautomers_in_3d(tmp_path, smiles, least, expected):
    target = tmp_path / 't.sdf'
    count = tautomers.run(python(), from_smiles(smiles), target)
    text = target.read_text(encoding='utf-8')
    molecules, props = read_sdf_records(text), sdf_properties(text)
    assert count == len(molecules) >= least
    assert props[0]['Canonical'] == 'yes' and all(p['Canonical'] == 'no' for p in props[1:])
    assert expected <= {p['SMILES'] for p in props}
    formula = from_smiles(smiles).formula
    assert all(m.formula == formula for m in molecules)  # the same atoms, the proton moved


def test_no_rdkit_script_is_said(tmp_path, monkeypatch):
    monkeypatch.setattr(tautomers, 'SCRIPT', tmp_path / 'none.py')
    with pytest.raises(ValueError, match='rdkit_tautomers'):
        tautomers.run('python', from_smiles('CC=O'), tmp_path / 'x.sdf')
