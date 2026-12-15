"""The frame of a lattice for pw.x (modules/compass/chemistry/lattice_frame.py).

Oracles:
  * the proper rotations of a lattice: 24 cubic, 12 hexagonal, 8 tetragonal, 6 rhombohedral, 4 orthorhombic,
    2 monoclinic, 1 triclinic; pw.x finds those that are matrices of 0 and ±1 or belong to its hexagonal set;
  * the primitive face-centred cubic cell laid with a along x: 6 of its 24 found (12 of 48 with the inversion — what
    the owner saw for silicon, 2026-12-15); turned: the rows are a/2 · (1 0 1), (1 1 0), (0 1 1) up to order and sign;
  * the real runs of pw.x 7.6 on primitive silicon (tests/data/qe/si_primitive_*.out): 12 Sym. Ops. and 48, fewer
    k-points, the same energy.
"""
from pathlib import Path
import re

import numpy as np
import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import lattice_frame as lf
from modules.sextant import qe_inputs as qi

DATA = Path(__file__).resolve().parents[1] / 'data' / 'qe'


def rows(a, b, c, alpha, beta, gamma):
    return np.array(cr.Cell(a, b, c, alpha, beta, gamma).vectors())


def primitive(vectors):
    v = np.array(vectors, float)
    length = np.linalg.norm(v, axis=1)
    angle = lambda i, j: float(np.degrees(np.arccos(v[i] @ v[j] / length[i] / length[j])))  # noqa: E731
    return rows(length[0], length[1], length[2], angle(1, 2), angle(0, 2), angle(0, 1))


CONVENTIONAL = {'cubic': (rows(5, 5, 5, 90, 90, 90), 24), 'hexagonal': (rows(3, 3, 5, 90, 90, 120), 12),
                'tetragonal': (rows(3, 3, 5, 90, 90, 90), 8), 'orthorhombic': (rows(4, 5, 6, 90, 90, 90), 4),
                'monoclinic': (rows(5, 6, 7, 90, 105, 90), 2), 'triclinic': (rows(5, 6, 7, 80, 85, 95), 1)}
CENTRED = {'fcc': (rows(3.84, 3.84, 3.84, 60, 60, 60), 6, 24),
           'bcc': (rows(2.5, 2.5, 2.5, 109.4712206, 109.4712206, 109.4712206), 2, 24),
           'rhombohedral': (rows(4, 4, 4, 57, 57, 57), 1, 6),
           'body-centred tetragonal': (primitive([[-1.5, 1.5, 2.5], [1.5, -1.5, 2.5], [1.5, 1.5, -2.5]]), 2, 8),
           'base-centred orthorhombic': (primitive([[2, -2.5, 0], [2, 2.5, 0], [0, 0, 6]]), 2, 4),
           'face-centred orthorhombic': (primitive([[0, 2.5, 3], [2, 0, 3], [2, 2.5, 0]]), 1, 4)}


@pytest.mark.parametrize('name', CONVENTIONAL)
def test_a_conventional_cell_is_left_as_it_is(name):
    cell, count = CONVENTIONAL[name]
    assert lf.found(cell) == (count, count)
    turned, f = lf.aligned(cell)
    assert np.array_equal(turned, cell) and np.array_equal(f, np.eye(3))


@pytest.mark.parametrize('name', CENTRED)
def test_a_primitive_cell_of_a_centred_lattice_is_turned(name):
    cell, before, count = CENTRED[name]
    assert lf.found(cell) == (before, count)
    turned, f = lf.aligned(cell)
    assert lf.found(turned) == (count, count)
    assert np.linalg.det(f) == pytest.approx(1) and np.allclose(f @ f.T, np.eye(3), atol=1e-9)  # a proper rotation
    assert np.allclose(turned @ turned.T, cell @ cell.T, atol=1e-8)  # the same lattice: lengths and angles
    assert np.allclose(turned, cell @ f.T, atol=1e-8)


def test_face_centred_cubic_rows():
    turned, _ = lf.aligned(rows(3.84, 3.84, 3.84, 60, 60, 60))
    half = 3.84 / np.sqrt(2)
    assert sorted(np.round(np.abs(turned).ravel() / half, 6)) == [0, 0, 0, 1, 1, 1, 1, 1, 1]
    assert all(sorted(np.round(np.abs(row) / half, 6)) == [0, 1, 1] for row in turned)


def silicon(primitive_cell):
    text = ('data_Si\n_cell_length_a 5.431\n_cell_length_b 5.431\n_cell_length_c 5.431\n'
            "_space_group_name_H-M_alt 'F d -3 m :2'\nloop_\n_atom_site_label\n_atom_site_fract_x\n"
            '_atom_site_fract_y\n_atom_site_fract_z\nSi1 0.125 0.125 0.125\n')
    found = cr.parse_cif(text)
    return cr.primitive(found) if primitive_cell else found


def cell_of(text):
    lines = text.split('CELL_PARAMETERS angstrom\n')[1].split('\n')[:3]
    return np.array([[float(x) for x in line.split()] for line in lines])


def test_the_input_of_pw():
    pseudo = {'Si': ('Si.upf', 30.0, 240.0)}
    whole = silicon(False)
    assert np.allclose(cell_of(qi.pw_input(whole, 'Энергия', pseudo)), np.diag([5.431] * 3))  # as before
    small = silicon(True)
    text = qi.pw_input(small, 'Энергия', pseudo)
    cell = cell_of(text)
    assert 'nat = 2' in text and lf.found(cell) == (24, 24) and lf.found(np.array(small.cell.vectors())) == (6, 24)
    assert np.allclose(cell @ cell.T, np.array(small.cell.vectors()) @ np.array(small.cell.vectors()).T, atol=1e-6)
    # the atoms in crystal coordinates: the same as in the cell of the program
    positions = text.split('ATOMIC_POSITIONS crystal\n')[1].split('K_POINTS')[0].strip().split('\n')
    mine = [a[1:4] for a in cr.unit_cell(small)]
    assert np.allclose([[float(x) for x in line.split()[1:]] for line in positions], mine, atol=1e-7)


def _said(name):
    text = (DATA / name).read_text(encoding='utf-8')
    return (int(re.search(r'(\d+) Sym\. Ops', text)[1]), int(re.search(r'number of k points=\s*(\d+)', text)[1]),
            float(re.search(r'!\s+total energy\s+=\s+(-?[\d.]+)', text)[1]), 'JOB DONE' in text)


def test_the_real_runs_of_pw_on_primitive_silicon():
    before, after = _said('si_primitive_a_along_x_pw76.out'), _said('si_primitive_turned_pw76.out')
    assert before[0] == 12 and after[0] == 48 and before[3] and after[3]
    assert after[1] < before[1]
    assert after[2] == pytest.approx(before[2], abs=2e-6)  # Ry
