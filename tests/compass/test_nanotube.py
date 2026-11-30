"""Carbon nanotubes by (n, m) (nanotube.py).

Oracles (Dresselhaus, Dresselhaus & Eklund 1996, ch. 19; a = √3 · 1.42 = 2.4595 Å):
  * D = a √(n² + nm + m²) / π: (10, 10) 13.56 Å, (10, 0) 7.83 Å, (6, 4) 6.83 Å;
  * |T| = a for armchair, √3 a = 4.26 Å for zigzag, √3 a √(n² + nm + m²) / d_R for (6, 4): d_R = 2, 18.57 Å;
  * atoms per period N = 4 (n² + nm + m²) / d_R: (10, 10) 40, (10, 0) 40, (6, 4) 152;
  * the chiral angle: 30° armchair, 0° zigzag, (6, 4) arccos(16 / (2 √76)) = 23.41°; metallic when 3 | n − m;
  * the periodic tube: every carbon has three neighbours at about 1.42 Å across the period;
  * the open armchair tube (5, 5): 10 carbons with two neighbours at each end — 20 hydrogens at 1.09 Å.
"""

from math import acos, degrees, sqrt

import numpy as np
import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import nanotube as nt

A = sqrt(3) * 1.42


def test_the_numbers_of_a_tube():
    for (n, m), d, period, atoms in (((10, 10), 13.56, A, 40), ((10, 0), 7.83, sqrt(3) * A, 40),
                                     ((6, 4), 6.83, sqrt(3) * A * sqrt(76) / 2, 152)):
        found = nt.info(n, m)
        assert abs(found.diameter - d) < 0.005 and abs(found.period - period) < 1e-6 and found.atoms == atoms
    assert [nt.info(*x).kind for x in ((5, 5), (9, 0), (6, 4))] == ['armchair', 'zigzag', 'chiral']
    assert abs(nt.info(6, 4).angle - degrees(acos(16 / (2 * sqrt(76))))) < 1e-9 and abs(nt.info(5, 5).angle - 30) < 1e-9
    assert nt.info(9, 0).metallic and nt.info(7, 4).metallic and not nt.info(10, 0).metallic


def test_the_periodic_tube_is_closed():
    for n, m in ((10, 10), (10, 0), (6, 4)):
        crystal = nt.periodic(n, m)
        assert len(crystal.sites) == nt.info(n, m).atoms and abs(crystal.cell.c - nt.info(n, m).period) < 1e-6
        xyz = np.array([a.position for a in cr.build(crystal, (1, 1, 3)).atoms])
        middle = xyz[(xyz[:, 2] >= crystal.cell.c - 1e-6) & (xyz[:, 2] < 2 * crystal.cell.c - 1e-6)]
        d = np.linalg.norm(middle[:, None, :] - xyz[None, :, :], axis=2)
        near = (d > 0.1) & (d < 1.6)
        assert (near.sum(axis=1) == 3).all() and 1.40 < d[near].min() and d[near].max() <= 1.42 + 1e-9
        assert abs(crystal.cell.a - (nt.info(n, m).diameter + 10.0)) < 1e-9


def test_an_open_tube_has_hydrogens_on_its_ends():
    tube = nt.build(5, 5, cells=2)
    carbons = np.array([a.position for a in tube.atoms if a.symbol == 'C'])
    hydrogens = np.array([a.position for a in tube.atoms if a.symbol == 'H'])
    assert len(carbons) == 40 and len(hydrogens) == 20
    d = np.linalg.norm(hydrogens[:, None, :] - carbons[None, :, :], axis=2)
    assert np.allclose(d.min(axis=1), 1.09)
    assert abs(carbons[:, 2].mean()) < 1e-9  # centred on the axis z
    radius = np.hypot(carbons[:, 0], carbons[:, 1])
    assert np.allclose(radius, nt.info(5, 5).diameter / 2)
    for bad in ((2, 0, 1), (4, 5, 1), (5, 5, 0), (31, 0, 1)):
        with pytest.raises(ValueError):
            nt.build(*bad[:2], cells=bad[2])
