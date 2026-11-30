"""A slice between two planes (hkl) (crystal_slice.py).

Oracles, counted by hand on rock salt (a = 5.6402 Å, Na at 0 0 0 + F, Cl at ½ ½ ½ + F):
  * (100), depth 0…0.1 Å in one cell with its faces: the face x = 0 — a 3 × 3 grid, 5 Na and 4 Cl;
  * (111): Na at h + k + l = 0, 1, 2, 3 (depth m·d, d = a/√3), Cl at ½, 3/2, 5/2 — the slice d ± 0.1 d holds the six Na
    of x + y + z = 1 in the cell (1 0 0, 0 1 0, 0 0 1, ½ ½ 0, ½ 0 ½, 0 ½ ½) and no Cl;
  * the depths of a cell along (100): 0 and a;
  * ethanol in P2₁/c (Z = 4): the slice (010) through the whole cell holds the 4 molecules whole (36 atoms), any
    slice of whole molecules a multiple of 9 atoms.
"""

import pytest

from modules.compass.chemistry import crystal_slice as sl
from tests.compass.test_crystal_symmetry import ethanol_crystal, rock_salt

A = 5.6402


def test_a_face_of_rock_salt():
    found = sl.cut(rock_salt(), (1, 0, 0), 0.0, 0.1, (1, 1, 1))
    symbols = sorted(a.symbol for a in found.molecule.atoms)
    assert symbols == ['Cl'] * 4 + ['Na'] * 5
    assert all(abs(a.x) < 1e-6 for a in found.molecule.atoms)
    assert abs(found.spacing - A) < 1e-9
    assert len(found.planes) == 2 and all(len(p) == 4 for p in found.planes)  # the face and the plane 0.1 Å inside


def test_a_layer_of_sodium_along_111():
    d = A / 3 ** 0.5
    found = sl.cut(rock_salt(), (1, 1, 1), 0.9 * d, 0.2 * d, (1, 1, 1))
    assert [a.symbol for a in found.molecule.atoms] == ['Na'] * 6
    lo, hi = sl.depths(rock_salt(), (1, 0, 0), (1, 1, 1))
    assert abs(lo) < 1e-9 and abs(hi - A) < 1e-9


def test_whole_molecules_and_the_limits():
    crystal, _ = ethanol_crystal()
    every = sl.cut(crystal, (0, 1, 0), 0.0, 10.0, (1, 1, 1), whole=True, factor=1.22)
    assert len(every.molecule.atoms) == 36
    half = sl.cut(crystal, (0, 1, 0), 0.0, 5.0, (1, 1, 1), whole=True, factor=1.22)
    assert len(half.molecule.atoms) % 9 == 0 and 0 < len(half.molecule.atoms) < 36
    for bad in (dict(hkl=(0, 0, 0)), dict(thickness=0.0), dict(start=100.0)):
        args = dict(hkl=(1, 0, 0), start=0.0, thickness=1.0) | bad
        with pytest.raises(ValueError):
            sl.cut(rock_salt(), args['hkl'], args['start'], args['thickness'], (1, 1, 1))
