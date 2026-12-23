"""The van der Waals volume and surface areas (modules/compass/chemistry/molecular_size.py) against geometry."""

from math import pi

import pytest

from azimuth.core import read_xyz
from modules.compass.chemistry import molecular_size as ms


def test_one_atom_is_a_sphere():
    argon = read_xyz('1\n\nAr 0 0 0')
    r = 1.88
    assert ms.volume(argon, 0.05) == pytest.approx(4 / 3 * pi * r ** 3, rel=0.01)
    assert ms.area(argon) == pytest.approx(4 * pi * r ** 2, rel=1e-12)  # nothing covers its points
    assert ms.area(argon, probe=1.4) == pytest.approx(4 * pi * 3.28 ** 2, rel=1e-12)
    assert ms.size(argon, 0.05)['diameter'] == pytest.approx(2 * r, rel=0.005)


def test_two_spheres_overlap_as_a_lens():
    # two Ar 2.5 Å apart: V = 2·(4/3)πr³ − the lens 2·πh²(3r − h)/3, h = r − d/2; the area loses the two caps 2πrh
    r, d = 1.88, 2.5
    h = r - d / 2
    pair = read_xyz(f'2\n\nAr 0 0 0\nAr {d} 0 0')
    lens = 2 * pi * h * h * (3 * r - h) / 3
    assert ms.volume(pair, 0.05) == pytest.approx(2 * 4 / 3 * pi * r ** 3 - lens, rel=0.01)
    assert ms.area(pair, points=4000) == pytest.approx(2 * (4 * pi * r * r - 2 * pi * r * h), rel=0.01)
    far = read_xyz('2\n\nAr 0 0 0\nAr 10 0 0')
    assert ms.area(far) == pytest.approx(2 * 4 * pi * r * r, rel=1e-12)


def test_dummy_atoms_and_unknown_elements():
    water_x = read_xyz('4\n\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\nX 0 0 5')
    assert ms.size(water_x, 0.1)['atoms'] == 3
    assert ms.radius('Og') == ms.DEFAULT and ms.radius('C') == 1.70


def test_the_areas_of_the_atoms():
    # He in the middle of a cube of eight Ar 2 Å away: a probe reaches it nowhere; the parts sum to the whole
    d = 2 / 3 ** 0.5
    corners = [(x, y, z) for x in (-d, d) for y in (-d, d) for z in (-d, d)]
    cage = read_xyz('10\n\nX 0 0 9\nHe 0 0 0\n' + '\n'.join(f'Ar {x} {y} {z}' for x, y, z in corners))
    areas = ms.atom_areas(cage)
    assert [a.index for a in areas] == list(range(1, 10))  # the numbers in the molecule, X left out
    assert areas[0].symbol == 'He' and areas[0].area == 0 and areas[0].share == 0
    assert sum(a.area for a in areas) == pytest.approx(ms.area(cage, ms.WATER))
    # two Ar: each loses the cap 2πRh, R = r + probe, h = R − d/2 — a share of h / 2R
    pair = ms.atom_areas(read_xyz('2\n\nAr 0 0 0\nAr 2.5 0 0'), points=4000)
    grown = 1.88 + 1.4
    assert pair[0].share == pytest.approx(1 - (grown - 1.25) / (2 * grown), abs=0.003)
    # a larger probe finds less of a hollow open
    assert ms.atom_areas(cage, 3.0)[1].share <= ms.atom_areas(cage, 1.4)[1].share


def test_the_radii_of_the_metals():
    # Alvarez, Dalton Trans. 2013, 42, 8617, Table 1
    assert [ms.radius(s) for s in ('Eu', 'Gd', 'Am', 'U', 'Cs', 'Fe')] == [2.87, 2.83, 2.83, 2.71, 3.48, 2.44]
    assert ms.radius('Zn') == 1.39 and 'Eu' not in ms.BONDI  # Bondi's kept where he has one; the drawing — his alone
    odd = read_xyz('4\n\nPm 0 0 0\nCf 5 0 0\nC 9 0 0\nX 1 1 1')
    assert ms.missing(odd) == ['Pm'] and ms.rough(odd) == ['Cf']
