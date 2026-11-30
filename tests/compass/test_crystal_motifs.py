"""Contacts of a given pair of elements (crystal_motifs.py).

Oracles, counted by hand:
  * chlorine atoms alone in a cubic cell of 3.4 Å (P 1, one atom): six neighbours at 3.4 Å — three contacts Cl···Cl
    per cell; up to 4.9 Å also the twelve at 3.4√2 = 4.81 Å — six more, nine; up to 3.3 Å none;
  * Cl at the corner and Br at the centre of a cubic cell of 4.0 Å (as CsCl; not bonded: 3.46 Å is far above the
    covalent 2.2 Å): the Cl has 8 Br at a√3/2 = 3.464 Å — 8 contacts Cl···Br up to 3.5 Å, and Br···Cl is the same
    search; Cl···Cl up to 4.1 Å — 3 contacts at 4.0 Å;
  * rock salt is a framework: Na–Cl at 2.82 Å are bonds there, not contacts — the search finds none.
"""

import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_motifs as cm
from tests.compass.test_crystal_symmetry import rock_salt


def chlorine():
    return cr.Crystal('Cl', cr.Cell(3.4, 3.4, 3.4), (cr.Site('Cl1', 'Cl', 0.0, 0.0, 0.0),), (cr.operation('x, y, z'),),
                      'P 1', (), 1, 'Cl', 1)


def test_chlorine_contacts():
    near = cm.pair_contacts(chlorine(), 'Cl', 'Cl', 3.5)
    assert len(near) == 3 and all(abs(c.distance - 3.4) < 1e-9 for c in near)
    assert len(cm.pair_contacts(chlorine(), 'Cl', 'Cl', 4.9)) == 9
    assert cm.pair_contacts(chlorine(), 'Cl', 'Cl', 3.3) == ()
    assert len(cm.pair_contacts(chlorine(), 'Cl', 'Cl', 4.9, d_min=4.0)) == 6


def test_two_elements_and_a_framework():
    cell = cr.Crystal('ClBr', cr.Cell(4.0, 4.0, 4.0), (cr.Site('Cl1', 'Cl', 0.0, 0.0, 0.0),
                                                      cr.Site('Br1', 'Br', 0.5, 0.5, 0.5)),
                      (cr.operation('x, y, z'),), 'P 1', (), 1, 'BrCl', 1)
    found = cm.pair_contacts(cell, 'Cl', 'Br', 3.5)
    assert len(found) == 8 and all(abs(c.distance - 2 * 3 ** 0.5) < 1e-9 for c in found)
    assert len(cm.pair_contacts(cell, 'br', 'CL', 3.5)) == 8
    assert len(cm.pair_contacts(cell, 'Cl', 'Cl', 4.1)) == 3
    assert cm.pair_contacts(rock_salt(), 'Na', 'Cl', 2.9) == ()
    with pytest.raises(ValueError):
        cm.pair_contacts(cell, 'Cl', 'Xx', 3.0)
