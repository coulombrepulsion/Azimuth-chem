"""Voronoi – Dirichlet polyhedra (crystal_voronoi.py).

Oracles: all the atoms of rock salt make a primitive cubic lattice of a/2 — every polyhedron a cube of edge a/2 (6
faces of 1/6 of 4π, V = a³/8, G3 = 1/12; the Na–Na planes only touch its edges); the atoms of CsCl — a body-centred
cubic lattice: truncated octahedra (8 hexagons to the other ion, 6 squares to the own, V = a³/2, G3 = 0.078543);
copper — rhombic dodecahedra (12 faces of 1/12, V = a³/4, G3 = 0.078745; Conway & Sloane 1999); silicon — 16 faces
(4 to the bonded atoms, 12 to the next), V = a³/8. The polyhedra fill space: the volumes of all atoms of a cell sum to
its volume (benzoic acid of the examples).
"""

from pathlib import Path

import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_voronoi as cv
from tests.compass.test_crystal_symmetry import rock_salt
from tests.compass.test_crystal_topology import copper, cscl, diamond


def test_rock_salt_cubes():
    a = 5.6402
    for p in cv.polyhedra(rock_salt()):
        assert p.cn == 6 and abs(p.volume - a ** 3 / 8) < 1e-6 and abs(p.g3 - 1 / 12) < 1e-6
        assert all(abs(f.omega - 100 / 6) < 1e-6 and f.symbol != p.symbol for f in p.faces)


def test_cscl_truncated_octahedra():
    a = 4.12
    for p in cv.polyhedra(cscl()):
        assert p.cn == 14 and abs(p.volume - a ** 3 / 2) < 1e-6 and abs(p.g3 - 0.078543) < 2e-6
        assert sum(f.symbol != p.symbol for f in p.faces) == 8
        assert abs(sum(f.omega for f in p.faces) - 100) < 1e-6


def test_copper_rhombic_dodecahedra():
    a = 3.615
    p = cv.polyhedra(copper())[0]
    assert p.cn == 12 and abs(p.volume - a ** 3 / 4) < 1e-6 and abs(p.g3 - 0.078745) < 2e-6
    assert all(abs(f.omega - 100 / 12) < 1e-6 for f in p.faces)
    assert abs(p.rsd - (3 * p.volume / (4 * 3.141592653589793)) ** (1 / 3)) < 1e-12


def test_silicon():
    a = 3.567
    p = cv.polyhedra(diamond())[0]
    assert p.cn == 16 and abs(p.volume - a ** 3 / 8) < 1e-6
    assert [round(f.distance, 3) for f in p.faces[:4]] == [round(a * 3 ** 0.5 / 4, 3)] * 4


def test_volumes_fill_the_cell():
    path = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'benzoic_acid.cif'
    crystal = cr.parse_cif(path.read_text(encoding='utf-8'))
    assert sum(cv.all_volumes(crystal)) == pytest.approx(crystal.cell.volume(), rel=1e-6)
    found = cv.polyhedra(crystal)
    assert len(found) == len({s.label for s in crystal.sites})


def test_faces_for_the_model():
    # the rhombic dodecahedron of copper: 12 rhombi, vertices at a√3/4 (8) and a/2 (6) from the atom
    from types import SimpleNamespace

    import numpy as np

    a = 3.615
    p = cv.polyhedra(copper())[0]
    assert len(p.rings) == 12 and all(len(r) == 4 for r in p.rings)
    lengths = {round(float(np.linalg.norm(v)), 4) for r in p.rings for v in r}
    assert lengths == {round(a * 3 ** 0.5 / 4, 4), round(a / 2, 4)}
    molecule = SimpleNamespace(atoms=[SimpleNamespace(position=(0.0, 0.0, 0.0)),
                                      SimpleNamespace(position=(10.0, 0.0, 0.0))])
    sites = [('Cu1', (0, 0, 0)), ('Cu1', (0, 0, 0))]
    ((symbol, polygons),) = cv.model_faces(p, molecule, sites)  # the copy nearest the centre (5, 0, 0): either
    assert symbol == 'Cu' and len(polygons) == 12
    assert cv.model_faces(p, molecule, [('Cu2', None), (None, None)]) == []
