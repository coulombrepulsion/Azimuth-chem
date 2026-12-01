"""The bond lengths of a structure against the CSD means of Allen et al. 1987
(modules/compass/chemistry/bond_lengths.py).

Oracles: the rows of TABLE read off the paper (J. Chem. Soc., Perkin Trans. 2, 1987, S1–S19) — C*–C* 1.530, σ 0.015,
n 5777 (S6), C≈C of phenyl rings 1.384 / 0.013 / 3264 (S8), the C=O of ketones (C*)₂C=O 1.210 / 0.008 / 474 (S13),
Car–Cl with an ortho Cl 1.720 / 0.010 / 364 (S9); the kind of each bond of molecules whose chemistry fixes it (acetic
acid, methyl acetate, acetamide, nitrobenzene, dimethyl sulfone, pyridine, cyclopropane, 2,2,2-trifluorochloroethane);
z = (r − d)/σ by hand: a C–C of ethane stretched to 1.580 Å has z = (1.580 − 1.530)/0.015 = 3.3 — unusual; the crystal
structure of hexachlorobenzene (tests/data/crystal/clbenz.cif) — every bond found, none unusual, C–Cl as Car–Cl o-Cl₂.
"""

from pathlib import Path

import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import bond_lengths as bl


def test_the_rows_as_in_the_paper():
    assert bl.TABLE['C3-C3'][1:] == (1.530, 0.015, 5777, 'S6')
    assert bl.TABLE['Car~Car'][1:] == (1.384, 0.013, 3264, 'S8')
    assert bl.TABLE['C3-C=O ketone'][1:] == (1.210, 0.008, 474, 'S13')
    assert bl.TABLE['Car-Cl o'][1:] == (1.720, 0.010, 364, 'S9')
    for key, row in bl.TABLE.items():
        assert 0.9 < row.d < 2.2 and 0 < row.sigma < 0.05 and row.n >= 4, key
        assert row.page in {f'S{k}' for k in range(5, 18)}, key


def _kinds(smiles):
    from modules.compass.chemistry.formats_smiles import from_smiles

    molecule = from_smiles(smiles)
    found, missing = bl.check(molecule)
    s = [a.symbol for a in molecule.atoms]
    return {tuple(sorted((s[f.i], s[f.j]))) + (f.key,) for f in found}, missing


@pytest.mark.parametrize('smiles, expected', [
    ('CC(=O)O', {('C', 'C', 'C3-COOH'), ('C', 'O', 'C3-C(=O)OH'), ('C', 'O', 'C3-CO-OH'), ('H', 'O', 'O-H acid')}),
    ('CC(=O)OC', {('C', 'C', 'C3-COOC'), ('C', 'O', 'C3-C(=O)OC'), ('C', 'O', 'C3-CO-OC'), ('C', 'O', 'C3-O-CO')}),
    ('CC(=O)N', {('C', 'C', 'C3-CONH2'), ('C', 'O', 'C(=O)NH2'), ('C', 'N', 'CO-NH2'), ('H', 'N', 'N3-H')}),
    ('c1ccccc1[N+](=O)[O-]', {('C', 'N', 'Car-NO2'), ('N', 'O', 'NO2 Car'), ('C', 'C', 'Car~Car')}),
    ('CS(=O)(=O)C', {('C', 'S', 'C3-SO2'), ('O', 'S', 'S=O2')}),
    ('c1ccncc1', {('C', 'N', 'C~N'), ('C', 'H', 'Car-H')}),
    ('C1CC1', {('C', 'C', 'C3-C3 r3'), ('C', 'H', 'C3-H 2')}),
    ('ClCC(F)(F)F', {('C', 'Cl', 'C3-Cl 1'), ('C', 'F', 'C3-F3'), ('C', 'C', 'C3-C3')}),
])
def test_the_kind_of_each_bond(smiles, expected):
    found, missing = _kinds(smiles)
    assert expected <= found and not missing, (found, missing)


def test_z_and_the_unusual_bonds():
    hydrogens = [Atom('H', x, y, z) for x in (-0.36, 1.94) for y, z in ((1.03, 0), (-0.51, 0.89), (-0.51, -0.89))]
    ethane = Molecule('ethane', (Atom('C', 0, 0, 0), Atom('C', 1.58, 0, 0), *hydrogens))
    found, missing = bl.check(ethane)
    cc = next(f for f in found if f.key == 'C3-C3')
    assert cc.z == pytest.approx(10 / 3) and bl.unusual(found) == [cc] and not missing
    assert 'необычных (|z| ≥ 3): 1' in bl.text(ethane, found, missing)


def test_a_crystal_structure():
    from modules.compass.chemistry import crystal as cr, crystal_symmetry as cs

    path = Path(__file__).resolve().parents[1] / 'data' / 'crystal' / 'clbenz.cif'
    molecule, _ = cs.whole_molecules(cr.parse_cif(path.read_text()))
    found, missing = bl.check(molecule)
    assert len(found) == 24 and not missing and not bl.unusual(found)
    assert {f.key for f in found} == {'Car~Car', 'Car-Cl o'}
