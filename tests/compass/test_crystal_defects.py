"""Point defects in a supercell (crystal_defects.py).

Oracles, counted by hand on rock salt (a = 5.6402 Å, 4 NaCl per cell): the supercell 2 × 2 × 2 holds 64 atoms — a
vacancy leaves 31 Na and 32 Cl, a substitution of Na by K 31 Na, 1 K, 32 Cl; the largest hole of rock salt is the
tetrahedral one at (¼, ¼, ¼) of the cell, a√3/4 = 2.442 Å from its four Na and four Cl — (⅛, ⅛, ⅛) of the
supercell; an interstitial 0.3 Å from an atom is refused. E_f of a vacancy of Na with E(defect) = −100 eV, E(host) =
−105 eV, μ(Na) = −1.3 eV: −100 + 105 − (−1)(−1.3) = 3.7 eV.
"""

import pytest

from modules.compass.chemistry import crystal_defects as cd
from tests.compass.test_crystal_symmetry import rock_salt

A = 5.6402


def _count(crystal):
    out = {}
    for s in crystal.sites:
        out[s.symbol] = out.get(s.symbol, 0) + 1
    return out


def test_vacancy_and_substitution():
    from modules.compass.chemistry import crystal as cr

    salt = rock_salt()
    na = next(k for k, s in enumerate(cr.supercell(salt, (2, 2, 2)).sites) if s.symbol == 'Na')
    vacancy = cd.make(salt, (2, 2, 2), 'vacancy', na)
    assert _count(vacancy.crystal) == {'Na': 31, 'Cl': 32} and vacancy.changes == {'Na': -1}
    assert vacancy.crystal.space_group == 'P 1' and abs(vacancy.crystal.cell.a - 2 * A) < 1e-9
    swap = cd.make(salt, (2, 2, 2), 'substitution', na, 'K')
    assert _count(swap.crystal) == {'Na': 31, 'K': 1, 'Cl': 32} and swap.changes == {'Na': -1, 'K': 1}
    with pytest.raises(ValueError):
        cd.make(salt, (2, 2, 2), 'vacancy', 64)


def test_the_largest_hole_and_an_interstitial():
    point, gap = cd.free_point(rock_salt())
    assert abs(gap - A * 3 ** 0.5 / 4) < 0.01
    assert all(abs(abs(x - 0.5) - 0.25) < 0.01 for x in point)  # (¼ or ¾) along every axis
    made = cd.make(rock_salt(), (2, 2, 2), 'interstitial', symbol='Li', position=(0.125, 0.125, 0.125))
    assert _count(made.crystal) == {'Na': 32, 'Cl': 32, 'Li': 1} and made.changes == {'Li': 1}
    assert '2.44' in made.note
    with pytest.raises(ValueError):
        cd.make(rock_salt(), (2, 2, 2), 'interstitial', symbol='Li', position=(0.02, 0.0, 0.0))


def test_formation_energy():
    assert abs(cd.formation_energy(-100.0, -105.0, {'Na': -1}, {'Na': -1.3}) - 3.7) < 1e-12
    with pytest.raises(ValueError):
        cd.formation_energy(-100.0, -105.0, {'Na': -1, 'K': 1}, {'Na': -1.3})
