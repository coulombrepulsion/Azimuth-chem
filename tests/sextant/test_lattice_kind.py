"""The Bravais lattice of a cell without written symmetry (modules/compass/chemistry/lattice_kind.py).

Oracles: the primitive cells of the textbook lattices built by hand from their conventional edges — fcc a/2·(0,1,1)…,
bcc a/2·(−1,1,1)…, body-centred tetragonal ½(−a, a, c)… — and laid as Azimuth lays a cell (a along x, b in the plane
xy): the conventional edges and the centring must come back; V(conventional)/V(primitive) = 4, 2, 1.
"""

import numpy as np
import pytest

from modules.compass.chemistry import lattice_kind as lk


def laid(rows):
    q, r = np.linalg.qr(np.array(rows, float).T)
    return r.T * np.sign(np.diag(r))


@pytest.mark.parametrize('rows, kind, edges', [
    (np.array([[0, .5, .5], [.5, 0, .5], [.5, .5, 0]]) * 5.431, 'cF', (5.431, 5.431, 5.431)),
    (laid(np.array([[0, .5, .5], [.5, 0, .5], [.5, .5, 0]]) * 5.431), 'cF', (5.431, 5.431, 5.431)),
    (laid(np.array([[-.5, .5, .5], [.5, -.5, .5], [.5, .5, -.5]]) * 3.0), 'cI', (3.0, 3.0, 3.0)),
    (np.eye(3) * 4.0, 'cP', (4.0, 4.0, 4.0)),
    (np.diag([3.0, 3.0, 5.0]), 'tP', (3.0, 3.0, 5.0)),
    (np.diag([2.9, 6.0, 6.0]), 'tP', (6.0, 6.0, 2.9)),
    (laid([[-1.9, 1.9, 4.75], [1.9, -1.9, 4.75], [1.9, 1.9, -4.75]]), 'tI', (3.8, 3.8, 9.5)),
    (np.diag([3.0, 4.0, 5.0]), 'oP', (3.0, 4.0, 5.0)),
    ([[2.46, 0, 0], [-1.23, 2.46 * 3 ** 0.5 / 2, 0], [0, 0, 6.7]], 'hP', (2.46, 2.46, 6.7)),
])
def test_the_lattice_and_its_conventional_cell(rows, kind, edges):
    found, cell = lk.conventional(rows)
    assert found == kind and np.linalg.norm(cell, axis=1) == pytest.approx(edges, abs=1e-6)
    assert np.linalg.det(cell) > 0
    ratio = np.linalg.det(cell) / abs(np.linalg.det(np.array(rows, float)))
    assert ratio == pytest.approx({'P': 1, 'I': 2, 'F': 4}[kind[1]], abs=1e-6)
    whole = np.array(rows, float) @ np.linalg.inv(cell)  # the cell in fractions of the conventional one: halves at most
    assert np.abs(whole * 2 - np.round(whole * 2)).max() < 1e-6


def test_lattices_without_a_path_of_their_own():
    assert lk.conventional(laid([[1, 1, .3], [1, .3, 1], [.3, 1, 1.0]])) is None  # rhombohedral
    assert lk.conventional([[3, 0, 0], [.5, 4, 0], [.3, .7, 5.0]]) is None  # triclinic
    assert lk.conventional(laid([[1.5, 2, 0], [-1.5, 2, 0], [0, 0, 5.0]])) is None  # base-centred orthorhombic
