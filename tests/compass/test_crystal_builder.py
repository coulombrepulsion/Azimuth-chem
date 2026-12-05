"""A crystal from its space group, cell and asymmetric unit (crystal_builder.py)."""

import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_builder as cb


def made(name):
    group, cell, atoms = cb.EXAMPLES[name]
    entry = cb.group(group)
    return entry, cb.cell(entry, *cell), [cb.Atom(*a) for a in atoms]


def shortest(cell, atoms, first, second):
    return min(cr._separation(cell, a[1:4], b[1:4]) for a in atoms for b in atoms if a[0] == first and b[0] == second
               and a is not b)


@pytest.mark.parametrize('name,counts,pair,distance', [
    ('NaCl — каменная соль', {'Na1': 4, 'Cl1': 4}, ('Na', 'Cl'), 2.820),  # a/2
    ('CsCl', {'Cs1': 1, 'Cl1': 1}, ('Cs', 'Cl'), 3.571),  # a√3/2
    ('Алмаз', {'C1': 8}, ('C', 'C'), 1.545),  # a√3/4
    ('Рутил TiO₂', {'Ti1': 2, 'O1': 4}, ('Ti', 'O'), 1.948),
    ('α-Кварц SiO₂', {'Si1': 3, 'O1': 6}, ('Si', 'O'), 1.604),
    ('Перовскит SrTiO₃', {'Sr1': 1, 'Ti1': 1, 'O1': 3}, ('Ti', 'O'), 1.952),  # a/2
])
def test_the_examples(name, counts, pair, distance):
    entry, cell, atoms = made(name)
    crystal = cb.crystal(entry, cell, atoms, name)
    assert cb.multiplicities(crystal) == counts  # the Wyckoff multiplicities
    found = cr.unit_cell(crystal)
    assert shortest(cell, found, *pair) == pytest.approx(distance, abs=2e-3)
    back = cr.parse_cif(cb.cif(entry, cell, atoms, name))  # what Compass opens
    assert back.number == entry['number'] and back.cell == cell
    assert sorted(a[0] for a in cr.unit_cell(back)) == sorted(a[0] for a in found)


@pytest.mark.parametrize('text,number,system,free', [
    ('225', 225, 'cubic', ('a',)), ('F m -3 m', 225, 'cubic', ('a',)), ('P 21/c', 14, 'monoclinic',
                                                                         ('a', 'b', 'c', 'beta')),
    ('P 1 1 21/b', 14, 'monoclinic', ('a', 'b', 'c', 'gamma')), ('P1', 1, 'triclinic', ('a', 'b', 'c', 'alpha', 'beta', 'gamma')),
    ('166', 166, 'trigonal', ('a', 'c')), ('166:R', 166, 'rhombohedral', ('a', 'alpha')),
    ('P n m a', 62, 'orthorhombic', ('a', 'b', 'c')), ('P 63/m m c', 194, 'hexagonal', ('a', 'c')),
])
def test_groups_and_their_systems(text, number, system, free):
    entry = cb.group(text)
    assert entry['number'] == number and cb.system(entry) == system and cb.free(entry) == free


def test_the_cell_follows_the_system():
    hexagonal = cb.cell(cb.group('194'), 3.2, 99, 5.2, 80, 70, 60)
    assert (hexagonal.b, hexagonal.alpha, hexagonal.gamma) == (3.2, 90.0, 120.0) and hexagonal.c == 5.2
    rhombohedral = cb.cell(cb.group('166:R'), 4.0, alpha=70.0)
    assert (rhombohedral.b, rhombohedral.c, rhombohedral.beta, rhombohedral.gamma) == (4.0, 4.0, 70.0, 70.0)
    monoclinic = cb.cell(cb.group('14'), 5, 6, 7, 80, 100, 70)
    assert (monoclinic.alpha, monoclinic.beta, monoclinic.gamma) == (90.0, 100.0, 90.0)


@pytest.mark.parametrize('text', ['', '0', '231', 'Q 9', 'xyz'])
def test_not_a_group(text):
    with pytest.raises(ValueError):
        cb.group(text)


def test_mistakes_are_said():
    entry = cb.group('225')
    cell = cb.cell(entry, 5.64)
    with pytest.raises(ValueError, match='хотя бы один'):
        cb.crystal(entry, cell, [])
    with pytest.raises(ValueError, match='элемент'):
        cb.crystal(entry, cell, [cb.Atom('Xx', 0, 0, 0)])
    with pytest.raises(ValueError, match='одной точке'):  # Cl on a copy of Na made by the F centring
        cb.multiplicities(cb.crystal(entry, cell, [cb.Atom('Na', 0, 0, 0), cb.Atom('Cl', 0, 0.5, 0.5)]))
    general = cb.crystal(entry, cell, [cb.Atom('C', 0.11, 0.23, 0.37)])
    assert cb.multiplicities(general) == {'C1': 192}  # the general position of F m -3 m


@pytest.mark.parametrize('name,letters', [
    ('NaCl — каменная соль', {'Na1': '4a', 'Cl1': '4b'}), ('CsCl', {'Cs1': '1a', 'Cl1': '1b'}),
    ('Алмаз', {'C1': '8a'}), ('Рутил TiO₂', {'Ti1': '2a', 'O1': '4f'}), ('α-Кварц SiO₂', {'Si1': '3a', 'O1': '6c'}),
    ('Перовскит SrTiO₃', {'Sr1': '1a', 'Ti1': '1b', 'O1': '3c'}),
])
def test_wyckoff_positions(name, letters):
    # 0.336.0: the letters of the International Tables (the table of pyxtal, standard settings)
    entry, cell, atoms = made(name)
    assert cb.wyckoff(entry, cb.crystal(entry, cell, atoms)) == letters


def test_wyckoff_of_points():
    fm3m = cb.group('225')
    assert cb.wyckoff_of(fm3m, (0.11, 0.23, 0.37)) == '192l' and cb.wyckoff_of(fm3m, (0.2, 0, 0)) == '24e'
    assert cb.wyckoff_of(fm3m, (0.25, 0.25, 0.75)) == '8c'
    assert cb.wyckoff_of(cb.group('227:1'), (0, 0, 0)) == ''  # origin choice 1: the table is of choice 2
    assert cb.wyckoff_of(cb.group('47'), (0.5, 0.5, 0.5)) == '1h' and cb.wyckoff_of(cb.group('47'), (0.1, 0.2, 0.3)) == '8α'
