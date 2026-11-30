"""Descriptors of a molecule by RDKit (descriptors.py, rdkit_descriptors.py).

Oracles:
  * a fake «Python» (a POSIX script) prints two JSON lines — the values read in order, a failed record kept with its
    reason; the rule of five counted by hand: M 600, logP 6.2, 7 donors, 4 acceptors break three rules;
  * where RDKit is found on the computer: ethanol — logP −0.0014 (Wildman–Crippen), TPSA 20.23 Å² (one OH), one donor
    and one acceptor, M 46.07; aspirin CC(=O)Oc1ccccc1C(=O)O — logP 1.31, TPSA 63.60 Å² (PubChem lists 63.6), donors 1,
    acceptors 4 (N + O), one ring, aromatic.
"""

import os

import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import descriptors as ds
from modules.compass.chemistry import embed3d

WATER = Molecule('water', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)),
                 ((0, 1, 1), (0, 2, 1)))


def fake_python(tmp_path):
    path = tmp_path / 'python'
    path.write_text('#!/bin/sh\n'
                    'echo \'{"ok": true, "logp": 6.2, "mr": 10.5, "tpsa": 20.23, "donors": 7, "acceptors": 4, '
                    '"rotatable": 3, "weight": 600.0, "heavy": 40, "rings": 2, "aromatic_rings": 1}\'\n'
                    'echo \'{"ok": false, "why": "Explicit valence for atom # 0 O, 3, is greater than permitted"}\'\n',
                    encoding='utf-8')
    path.chmod(0o755)
    return path


@pytest.mark.skipif(os.name == 'nt', reason='the fake Python is a POSIX script')
def test_the_lines_of_rdkit_are_read_in_order(tmp_path):
    first, second = ds.run(fake_python(tmp_path), [WATER, WATER])
    assert first.logp == 6.2 and first.donors == 7 and first.weight == 600.0 and first.aromatic_rings == 1
    assert 'valence' in second
    assert len(ds.lipinski(first)) == 3
    text = ds.text(first)
    assert 'TPSA: 20.23 Å²' in text and 'нарушено 3 из 4' in text
    with pytest.raises(ValueError):  # three records, two lines
        ds.run(fake_python(tmp_path), [WATER] * 3)


def test_real_rdkit_where_it_is():
    from modules.compass.chemistry import formats

    python = embed3d.find_python(None)
    if python is None:
        pytest.skip('no Python with RDKit on this computer')
    ethanol, aspirin = ds.run(python, [formats.from_smiles('CCO'), formats.from_smiles('CC(=O)Oc1ccccc1C(=O)O')])
    assert abs(ethanol.logp - (-0.0014)) < 0.01 and abs(ethanol.tpsa - 20.23) < 0.01
    assert (ethanol.donors, ethanol.acceptors) == (1, 1) and abs(ethanol.weight - 46.07) < 0.01
    assert abs(aspirin.logp - 1.31) < 0.02 and abs(aspirin.tpsa - 63.60) < 0.01
    assert (aspirin.donors, aspirin.acceptors, aspirin.rings, aspirin.aromatic_rings) == (1, 4, 1, 1)
    assert not ds.lipinski(aspirin)
