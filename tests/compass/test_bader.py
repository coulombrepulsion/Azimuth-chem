"""Bader charges on a grid (modules/compass/chemistry/bader.py).

Oracles: densities made of Gaussians whose integrals are known (N_i electrons each) — two far apart in a cubic cell,
whose basins hold N_i exactly up to the tails; a rock-salt arrangement where the atoms equal by symmetry must get equal
electrons and the sum of the cell must be Σ N_i; a cube written and read back unchanged; the table of the species of
pw.out of Quantum ESPRESSO 7 (its own text, tests/data/qe).
"""

import numpy as np
import pytest

from modules.compass.chemistry import bader


def gaussians(cell, n, centres, counts, sigmas):
    cell = np.asarray(cell, float)
    axes = cell / n
    points = np.indices((n, n, n)).reshape(3, -1).T @ axes
    inverse = np.linalg.inv(cell)
    rho = np.zeros(len(points))
    for centre, count, sigma in zip(centres, counts, sigmas):
        d = (points - centre) @ inverse
        d -= np.round(d)
        r = np.linalg.norm(d @ cell, axis=1)
        rho += count * np.exp(-r ** 2 / (2 * sigma ** 2)) / (2 * np.pi * sigma ** 2) ** 1.5
    return rho.reshape(n, n, n), axes


def test_two_far_gaussians_are_their_own_basins():
    rho, axes = gaussians(np.eye(3) * 10.0, 40, [(2.5, 2.5, 2.5), (7.5, 7.5, 7.5)], [3, 5], [0.7, 0.9])
    found = bader.partition(rho, axes, [(1, (2.5, 2.5, 2.5)), (2, (7.5, 7.5, 7.5))])
    assert np.allclose(found.electrons, [3, 5], atol=1e-4) and found.maxima == 2 and found.non_nuclear == 0
    assert abs(found.volumes.sum() - 1000.0) < 1e-6 and abs(found.total - 8) < 1e-4
    assert bader.charges(found.electrons, [4, 4]) == pytest.approx([1, -1], abs=1e-4)


def test_atoms_equal_by_symmetry_get_equal_electrons():
    a = 10.6
    fcc = [np.array(v) * a / 2 for v in ((0, 0, 0), (1, 1, 0), (1, 0, 1), (0, 1, 1))]
    na, cl = fcc, [v + np.array([a / 2, 0, 0]) for v in fcc]
    rho, axes = gaussians(np.eye(3) * a, 48, na + cl, [8.2] * 4 + [7.8] * 4, [0.9] * 4 + [1.3] * 4)
    found = bader.partition(rho, axes, [(11, tuple(v)) for v in na] + [(17, tuple(v)) for v in cl])
    # all the grid is shared out (the sum of the basins is the sum of the grid, ≈ 64 for this spacing of 0.22 bohr)
    assert abs(found.electrons.sum() - found.total) < 1e-9 and abs(found.total - 64) < 0.01
    # the on-grid method leans to the directions of the grid: a few hundredths of e (Tang et al., 2009)
    assert np.ptp(found.electrons[:4]) < 0.03 and np.ptp(found.electrons[4:]) < 0.03
    assert found.electrons[0] > 8.2  # the wider anion spills into the cation's region: the zero-flux surface moves


def test_a_non_nuclear_maximum_is_given_to_the_nearest_atom_and_counted():
    rho, axes = gaussians(np.eye(3) * 10.0, 40, [(2.5, 2.5, 2.5), (6.0, 6.0, 6.0)], [3, 1], [0.7, 0.6])
    found = bader.partition(rho, axes, [(1, (2.5, 2.5, 2.5))])
    assert found.non_nuclear == 1 and abs(found.electrons[0] - 4) < 1e-3 and found.distance > bader.NEAR


def test_a_skewed_cell_and_a_reference_density():
    cell = np.array([[8.0, 0, 0], [4.0, 6.928203, 0], [0, 0, 9.0]])  # hexagonal, γ = 60°
    centres = [np.array([1.0, 1.0, 1.0]), np.array([1.0, 1.0, 1.0]) + (cell[0] + cell[1] + cell[2]) / 2]
    rho, axes = gaussians(cell, 36, centres, [2, 6], [0.6, 0.8])
    sharp, _ = gaussians(cell, 36, centres, [2, 6], [0.3, 0.3])  # the «cores»: the same basins here
    atoms = [(3, tuple(centres[0])), (8, tuple(centres[1]))]
    plain, guided = bader.partition(rho, axes, atoms), bader.partition(rho, axes, atoms, reference=sharp)
    assert np.allclose(plain.electrons, [2, 6], atol=2e-3) and np.allclose(guided.electrons, [2, 6], atol=2e-3)
    with pytest.raises(ValueError):
        bader.partition(rho, axes, atoms, reference=sharp[:-1])


def test_a_cube_written_and_read_back():
    rho, axes = gaussians(np.eye(3) * 6.0, 12, [(1.0, 1.0, 1.0)], [2], [0.8])
    text = bader.write_cube([(3, (1.0, 1.0, 1.0))], axes, rho)
    cube = bader.read_cube(text)
    assert cube.atoms == ((3, (1.0, 1.0, 1.0)),) and cube.values.shape == (12, 12, 12)
    assert np.allclose(cube.axes, axes) and np.allclose(cube.values, rho, rtol=1e-4, atol=1e-12)
    with pytest.raises(ValueError):
        bader.read_cube('title\ncomment\n  1 0 0\n')


def test_the_valences_of_pw_out():
    text = ('     atomic species   valence    mass     pseudopotential\n'
            '        Na             9.00    22.98977     Na( 1.00)\n'
            '        Cl             7.00    35.45300     Cl( 1.00)\n'
            '        Fe1           16.00    55.84500     Fe( 1.00)\n\n'
            '     48 Sym. Ops., with inversion, found\n')
    assert bader.valences(text) == {'Na': 9.0, 'Cl': 7.0, 'Fe': 16.0}
    assert bader.valences('no table') == {}


DATA = __import__('pathlib').Path(__file__).resolve().parents[1] / 'data' / 'qe' / 'bader'


def _run_folder(tmp_path, name, reference=False):
    import gzip
    import shutil

    folder = tmp_path / name
    folder.mkdir()
    (folder / 'azimuth.rho.cube').write_bytes(gzip.decompress((DATA / f'{name}_rho.cube.gz').read_bytes()))
    if reference:
        (folder / 'azimuth.ae.cube').write_bytes(gzip.decompress((DATA / f'{name}_ae.cube.gz').read_bytes()))
    shutil.copy(DATA / f'{name}_pw76.out', folder / 'pw.out')
    return folder


def test_rock_salt_and_magnesia_of_quantum_espresso(tmp_path):
    # pw.x 7.6 (SSSP 1.3 efficiency, PBE) and pp.x on this computer, 2026-12-04: the cube holds e/bohr³ (16 valence
    # electrons of NaCl, 8 of MgO, summed exactly); NaCl ±0.86 (PBE Bader in the literature ≈ ±0.86 … 0.88);
    # MgO without the cores: the valence density of Mg2+ has no maximum of its own — a tiny basin, +1.98;
    # with the density with the cores of PAW as the reference of the basins: +1.60 (the literature ≈ +1.7 on finer
    # grids — the grid 45³ of ecutrho 360 Ry is coarse for the cores)
    from modules.compass.chemistry import crystal_results

    nacl = crystal_results.bader_of(_run_folder(tmp_path, 'nacl'))
    assert nacl.symbols == ('Na', 'Cl') and not nacl.reference and nacl.grid == (45, 45, 45)
    assert nacl.charges == pytest.approx((0.857, -0.857), abs=0.002) and abs(nacl.electrons - 16) < 1e-3
    assert nacl.volumes[1] > 3 * nacl.volumes[0]  # the anion is the big one
    plain = crystal_results.bader_of(_run_folder(tmp_path, 'mgo'))
    assert plain.charges[0] == pytest.approx(1.98, abs=0.01) and plain.volumes[0] < 1.0
    (tmp_path / 'with').mkdir()
    folder = _run_folder(tmp_path / 'with', 'mgo', reference=True)
    guided = crystal_results.bader_of(folder)
    assert guided.reference and guided.charges == pytest.approx((1.60, -1.60), abs=0.01) and guided.volumes[0] > 5
    # kept beside the run and read back as it was
    assert (folder / 'bader.csv').is_file() and crystal_results.bader_of(folder, compute=False) == guided
    rows = guided.per_element()
    assert [r[0] for r in rows] == ['Mg', 'O'] and rows[0][1] == 1 and rows[0][3] == 0.0
    # on the model: each atom the charge of its element
    assert crystal_results.bader_model(guided, [('O', (0, 0, 0)), ('Mg', (1, 1, 1)), ('Na', (2, 2, 2))]) == \
        [pytest.approx(-1.60, abs=0.01), pytest.approx(1.60, abs=0.01), None]


def test_the_summary_lines_of_a_run(tmp_path):
    from modules.compass.actions.qe_results import bader_lines

    folder = _run_folder(tmp_path, 'nacl')
    lines = bader_lines(folder)
    assert lines[0].startswith('Заряды Бейдера') and 'Na +0.857' in lines[0] and 'Cl −0.857' in lines[0]
    assert 'по валентной плотности' in lines[1] and '45×45×45' in lines[1]
    assert bader_lines(tmp_path) == [] and bader_lines(None) == []
