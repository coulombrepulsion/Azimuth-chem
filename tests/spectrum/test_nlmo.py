"""Natural localized MOs of the NBO computed here (modules/spectrum/analysis/natural_nlmo.py).

Oracle: the example «NLMO» of the NBO 7 manual (nbo7.chem.wisc.edu/ex_nlmo.htm, its output nlmo.pdf): formamide
RHF/3-21G at the geometry given there, computed here with ORCA 6.0.1 (tests/data/nbo/formamide_rhf_321g.*, orca_2mkl).
For each of the 12 NLMOs NBO 7 prints «% from parent NBO» and the atomic hybrid contributions; the amide lone pair of
nitrogen is 90.34 % of its NBO — 10 % delocalized onto the C=O antibond (the amide resonance).
"""

from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.analysis import natural_bonds, natural_nlmo, nbo
from modules.spectrum.readers.orbital_files import read_orbitals

DATA = Path(__file__).resolve().parents[1] / 'data' / 'nbo'
# label: (% from parent NBO, {atom: %}) — the NBO 7 manual
MANUAL = {
    'BD(1) H1–N3': (99.6544, {'H1': 28.951, 'N3': 70.708}),
    'BD(1) H2–N3': (99.6610, {'H2': 28.425, 'N3': 71.242}),
    'BD(1) N3–C4': (99.9141, {'N3': 64.097, 'C4': 35.830}),
    'BD(1) C4–O5': (99.9625, {'C4': 30.529, 'O5': 69.434}),
    'BD(2) C4–O5': (99.9011, {'C4': 34.069, 'O5': 65.833}),
    'BD(1) C4–H6': (99.4640, {'C4': 58.566, 'H6': 40.930}),
    'CR(1) N3': (99.9610, {'N3': 99.963}),
    'CR(1) C4': (99.9694, {'C4': 99.974}),
    'CR(1) O5': (99.9814, {'O5': 99.986}),
    'LP(1) N3': (90.3414, {'N3': 90.341}),
    'LP(1) O5': (99.1301, {'O5': 99.130}),
    'LP(2) O5': (94.2730, {'O5': 94.273}),
}


def test_formamide_as_the_manual_of_nbo_7():
    o = read_orbitals((DATA / 'formamide_rhf_321g.molden.input').read_text(encoding='utf-8'))
    analysis = natural_bonds.analyse(o)
    found = natural_nlmo.compute(analysis.parts[0])
    assert found.off_diagonal < 1e-8 and found.sweeps < 10
    labels = {nbo.label(n.parent, analysis.symbols): n for n in found.items}
    assert set(labels) == set(MANUAL)
    for label, (share, atoms) in MANUAL.items():
        n = labels[label]
        assert n.occupancy == pytest.approx(2.0, abs=1e-8)
        assert n.parent_share == pytest.approx(share, abs=0.04), label  # the cores 0.034 apart: their NAOs
        mine = {f'{analysis.symbols[a]}{a + 1}': s for a, s in n.atoms}
        for atom, value in atoms.items():
            assert mine[atom] == pytest.approx(value, abs=0.1), (label, atom)
    # the NLMOs are orthonormal in the metric of the basis and span the occupied space
    s = o.overlap()
    c = np.asarray(found.vectors)
    assert np.allclose(c.T @ s @ c, np.eye(c.shape[1]), atol=1e-8)
    occupied, _ = o.occupied()
    assert np.allclose((c @ c.T) @ s @ occupied, occupied, atol=1e-6)
    drawn = natural_nlmo.orbital_set(o, found, analysis.symbols)
    assert drawn.source == 'NLMO' and drawn.orbitals[9].symmetry.startswith('NLMO ')


def test_nbos_of_the_nbo_program_have_no_nlmo():
    with pytest.raises(ValueError, match='нет векторов'):
        natural_nlmo.compute(nbo.Part('', {}, ()))
