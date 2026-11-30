"""Adsorption sites of a slab and an adsorbate on them (crystal_adsorption.py).

Oracles, by the geometry of fcc copper (a = 3.615 Å, d(Cu–Cu) = a/√2 = 2.556 Å):
  * the (111) face — four kinds of site: top, bridge (1.278 Å from two atoms), the hollows fcc and hcp (a/√6 =
    1.476 Å from three atoms; hcp has an atom of the second layer under it);
  * the (100) face — top, bridge and the four-fold hollow (a/2 = 1.808 Å from four atoms);
  * O over each site is at r(O) + r(Cu) = 0.66 + 1.32 = 1.98 Å (Cordero 2008) from every atom of the site; CO keeps
    its 1.15 Å, upright; E_ads = −106.5 − (−100) − (−5) = −1.5 eV.
"""

import numpy as np
import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_adsorption as ca
from modules.compass.chemistry import surface as sf

A = 3.615
CENTRING = ('x, y, z', 'x, y+1/2, z+1/2', 'x+1/2, y, z+1/2', 'x+1/2, y+1/2, z')


def copper(hkl):
    cu = cr.Crystal('Cu', cr.Cell(A, A, A), (cr.Site('Cu1', 'Cu', 0, 0, 0),),
                    tuple(cr.operation(o) for o in CENTRING), 'F m -3 m', (), 225, 'Cu', 4)
    return sf.slab(cu, hkl, 3, 15.0)


def _xyz(crystal):
    rows = np.array(crystal.cell.vectors())
    return [(s.symbol, np.array((s.x, s.y, s.z)) @ rows) for s in crystal.sites]


def test_the_sites_of_two_faces():
    found = {s.kind: s for s in ca.sites(copper((1, 1, 1)))}
    assert set(found) == {'top', 'bridge', 'hollow-fcc', 'hollow-hcp'}
    assert abs(found['bridge'].distance - A / 2 ** 0.5 / 2) < 1e-6
    assert all(abs(found[k].distance - A / 6 ** 0.5) < 1e-6 and len(found[k].atoms) == 3
               for k in ('hollow-fcc', 'hollow-hcp'))
    square = {s.kind: s for s in ca.sites(copper((1, 0, 0)))}
    assert set(square) == {'top', 'bridge', 'hollow-4'} and abs(square['hollow-4'].distance - A / 2) < 1e-6


def test_an_adsorbate_on_every_site():
    slab = copper((1, 1, 1))
    for site in ca.sites(slab):
        made, distance = ca.place(slab, site, 'O')
        assert abs(distance - 1.98) < 1e-6 and len(made.sites) == len(slab.sites) + 1
        atoms = _xyz(made)
        oxygen = atoms[-1][1]
        rows = np.array(made.cell.vectors())
        copper_atoms = [p + i * rows[0] + j * rows[1] for s, p in atoms[:-1] for i in (-1, 0, 1) for j in (-1, 0, 1)]
        near = sorted(np.linalg.norm(p - oxygen) for p in copper_atoms)
        count = {'top': 1, 'bridge': 2}.get(site.kind, 3)
        assert all(abs(x - 1.98) < 1e-6 for x in near[:count]) and near[count] > 1.98 + 0.1
    made, _ = ca.place(slab, ca.sites(slab)[0], 'CO')
    (c, pc), (o, po) = _xyz(made)[-2:]
    assert (c, o) == ('C', 'O') and abs(np.linalg.norm(po - pc) - 1.15) < 1e-9 and po[2] > pc[2]
    assert abs(ca.adsorption_energy(-106.5, -100.0, -5.0) - (-1.5)) < 1e-12
    with pytest.raises(ValueError):
        ca.place(slab, ca.sites(slab)[0], 'Xx2')
