"""A molecular crystal from a molecule (modules/compass/chemistry/crystal_molecular.py, 0.375.0).

Oracles: the number of general positions of a group (P21/c — 4, P-1 — 2, P212121 — 4, Pbca — 8; International Tables
A); a molecule at an inversion centre of P-1 that has no centre of its own overlaps its copy; the volume of ice Ih per
molecule (32.6 Å³: a = 4.52, c = 7.37 Å, Z = 4) as the scale a fitted cell of water should be near.
"""

import numpy as np
import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_builder as cb
from modules.compass.chemistry import crystal_molecular as cm

WATER = [('O', 0.0, 0.0, 0.1173), ('H', 0.0, 0.7572, -0.4692), ('H', 0.0, -0.7572, -0.4692)]
BENZENE = [('C', 1.397 * np.cos(k * np.pi / 3), 1.397 * np.sin(k * np.pi / 3), 0.0) for k in range(6)] + \
    [('H', 2.48 * np.cos(k * np.pi / 3), 2.48 * np.sin(k * np.pi / 3), 0.0) for k in range(6)]


def test_the_molecule_keeps_its_shape_in_the_cell():
    entry = cb.group('P 21/c')
    cell = cb.cell(entry, 7.0, 8.0, 9.0, 90, 105, 90)
    atoms = cm.asymmetric_atoms(WATER, cell, (0.25, 0.3, 0.1))
    r = np.array([cell.cartesian((a.x, a.y, a.z)) for a in atoms])
    given = np.array([p[1:] for p in WATER])
    assert np.allclose(r - r.mean(axis=0), given - given.mean(axis=0), atol=1e-9)
    f = np.array([[a.x, a.y, a.z] for a in atoms])
    assert np.allclose(f.mean(axis=0), (0.25, 0.3, 0.1))


@pytest.mark.parametrize('group, z', [('P 21/c', 4), ('P -1', 2), ('P 21 21 21', 4), ('P b c a', 8), ('P 1', 1)])
def test_z_is_the_number_of_general_positions(group, z):
    entry = cb.group(group)
    cell = cb.cell(entry, 12.0, 13.0, 14.0, 90, 100 if 'c' in group and '21/c' in group else 90, 90)
    packed = cm.packing(entry, cell, cm.asymmetric_atoms(WATER, cell, (0.13, 0.21, 0.37)))
    assert packed.z == z and packed.shortest > 2.5 and packed.ratio > 0.8


def test_a_molecule_on_a_centre_without_a_centre_overlaps_one_with_it_does_not():
    entry = cb.group('P -1')
    cell = cb.cell(entry, 8.0, 8.0, 8.0, 90, 90, 90)
    water = cm.packing(entry, cell, cm.asymmetric_atoms(WATER, cell, (0, 0, 0)))
    assert water.z == 2 and water.ratio < 0.3  # its copy through the centre lies on it
    benzene = cm.packing(entry, cell, cm.asymmetric_atoms(BENZENE, cell, (0, 0, 0)))
    assert benzene.z == 1 and benzene.shortest > 2.5  # centrosymmetric: the copy is itself (Z = 1, as in benzene)


def test_the_fitted_cell_parts_the_molecules():
    entry = cb.group('P 21/c')
    small = cb.cell(entry, 3.0, 3.0, 3.0, 90, 100, 90)
    assert cm.packing(entry, small, cm.asymmetric_atoms(WATER, small)).ratio < 0.8
    fitted = cm.fit_cell(entry, small, WATER)
    packed = cm.packing(entry, fitted, cm.asymmetric_atoms(WATER, fitted))
    assert packed.ratio == pytest.approx(cm.TARGET, abs=1e-3) and fitted.beta == 100
    assert fitted.a / fitted.b == pytest.approx(1.0) and 20 < fitted.volume() / packed.z < 60  # ice: 32.6 Å³
    assert cm.fit_cell(entry, small, WATER, target=50.0) is None


def test_the_crystal_of_the_molecule_has_z_molecules():
    entry = cb.group('P 21/c')
    cell = cm.fit_cell(entry, cb.cell(entry, 5, 5, 5, 90, 100, 90), WATER)
    atoms = cm.asymmetric_atoms(WATER, cell)
    made = cb.crystal(entry, cell, atoms, 'лёд')
    assert len(cr.unit_cell(made)) == 12  # 4 molecules × 3 atoms
    assert '_space_group_IT_number 14' in cb.cif(entry, cell, atoms, 'лёд')
