"""The wavefunction without the window (azimuth/headless_wavefunction.py, 0.356.0).

Oracles: water (Molden 5.7, MP2 natural orbitals of tests/data/orbitals; Gaussian 16 .fchk) — 5 doubly occupied
orbitals, so the HOMO is the 5th; the molecular graph of water has 3 nuclei and 2 bond critical points on the O–H bonds
(Poincaré–Hopf n − b + r − c = 1); the isosurfaces of an orbital have both signs; the spectra of ORCA 6.0.1 outputs
(tests/data/orca601: the frequencies, TD-DFT states and NMR shieldings of water) give as many lines as the reader.
Multiwfn (ELF) only where it is installed.
"""

from pathlib import Path

import numpy as np
import pytest

from azimuth import headless_wavefunction as hw

DATA = Path(__file__).parents[1] / 'data'
WATER = DATA / 'orbitals' / 'molden5.7_water_mp2.molden'
FCHK = DATA / 'orbitals' / 'water_mp2_g16.fchk'
ORCA = DATA / 'orca601'


def _png(path):
    return Path(path).is_file() and Path(path).read_bytes()[:4] == b'\x89PNG'


def test_the_orbitals_and_their_names():
    found = hw.orbitals(WATER, around=2)
    rows = found['spins']['alpha']['orbitals']
    assert found['formula'] == 'H2O' and [r['label'] for r in rows] == ['HOMO-1', 'HOMO', 'LUMO', 'LUMO+1']
    assert rows[1]['number'] == 5 and found['spins']['alpha']['gap_ev'] > 0
    orbital_set = hw.load(WATER)
    assert orbital_set.orbitals[hw.resolve_orbital(orbital_set, 'homo')].number == 5
    assert orbital_set.orbitals[hw.resolve_orbital(orbital_set, 'lumo+1')].number == 7
    assert orbital_set.orbitals[hw.resolve_orbital(orbital_set, '3')].number == 3
    with pytest.raises(ValueError, match='homo'):
        hw.resolve_orbital(orbital_set, 'highest')
    with pytest.raises(ValueError, match='beyond'):
        hw.resolve_orbital(orbital_set, 'homo-40')


def test_an_orbital_and_the_density_as_cubes_and_pictures(tmp_path):
    homo = hw.surface(WATER, 'orbital', 'homo', step=0.25, out=tmp_path)
    assert _png(homo['picture']) and Path(homo['cube']).read_text().count('\n') > 100
    assert homo['minimum'] < 0 < homo['maximum'] and homo['triangles'] > 100  # both signs drawn
    assert '+' in homo['scale'] and '−' in homo['scale']  # the signs and the isovalue on the picture
    bare = hw.surface(WATER, 'orbital', 'homo', step=0.25, out=tmp_path, scale=False)
    assert _png(bare['picture']) and bare['scale'] is None
    again = hw.surface(WATER, 'orbital', 'homo', step=0.25, out=tmp_path)
    assert again['picture'] != homo['picture']  # never over a file
    rho = hw.surface(FCHK, 'density', iso=0.02, step=0.25, out=tmp_path)
    assert _png(rho['picture']) and rho['isovalue'] == 0.02 and rho['minimum'] >= 0 and '0.02' in rho['scale']
    with pytest.raises(ValueError, match='what is one of'):
        hw.surface(WATER, 'colour', out=tmp_path)


def test_a_surface_drawn_off_the_main_thread_keeps_the_process(tmp_path):
    """0.356.3: the MCP server draws in a thread of a task — VTK there (OpenGL off the main thread of macOS) killed the
    server 5 times of 5; now a child process draws, and this process lives to compare its picture."""
    import threading

    found = {}
    worker = threading.Thread(target=lambda: found.update(hw.surface(FCHK, 'density', iso=0.02, step=0.3,
                                                                     out=tmp_path)))
    worker.start()
    worker.join(180)
    assert not worker.is_alive() and _png(found['picture'])
    here = hw.surface(FCHK, 'density', iso=0.02, step=0.3, out=tmp_path)  # the main thread: drawn here
    if here['engine'].startswith('vtk'):  # 'vtk (child process)' on Windows too (0.368.0)
        assert found['engine'] == 'vtk (child process)'
    else:  # no OpenGL here: both by matplotlib
        assert found['engine'].startswith('matplotlib')


def test_a_map_in_the_plane_and_the_molecular_graph(tmp_path):
    made = hw.plane_map(WATER, 'rho', atoms=[1, 2, 3], points=81, out=tmp_path)
    assert _png(made['picture']) and Path(made['table']).read_text().count('\n') == 81 * 81 + 1
    assert sum(p['kind'] == 'bond' for p in made['critical_points_in_plane']) == 2
    orbital = hw.plane_map(WATER, 'orbital', orbital='homo-1', points=61, cps=False, out=tmp_path)
    assert orbital['minimum'] < 0 < orbital['maximum']
    found = hw.graph(WATER, out=tmp_path)
    assert _png(found['picture']) and found['counts']['b'] == 2 and found['poincare_hopf'] == 1
    assert sorted(sorted(b['atoms']) for b in found['bonds']) == [[1, 2], [1, 3]]
    assert all(b['laplacian'] < 0 for b in found['bonds'])  # shared (covalent) O–H


def test_the_spectra_of_outputs(tmp_path):
    ir = hw.spectrum(ORCA / 'h2o_optfreq.out', 'ir', out=tmp_path)
    assert _png(ir['picture']) and ir['lines'] == 3
    uv = hw.spectrum(ORCA / 'h2o_tddft.out', 'uvvis', out=tmp_path)
    assert _png(uv['picture']) and uv['lines'] >= 3
    nmr = hw.spectrum(ORCA / 'h2o_nmr.out', 'nmr', out=tmp_path)
    assert _png(nmr['picture']) and nmr['lines'] == 3
    with pytest.raises(ValueError, match='no UVVIS|no excited'):
        hw.spectrum(ORCA / 'h2o_optfreq.out', 'uvvis', out=tmp_path)


def test_elf_by_multiwfn(tmp_path):
    from modules.spectrum.wavefunction import multiwfn

    if multiwfn.find() is None:
        pytest.skip('Multiwfn is not installed here')
    made = hw.surface(FCHK, 'elf', step=0.3, out=tmp_path, cores=2)
    assert _png(made['picture']) and 0.9 < made['maximum'] <= 1.0 and made['triangles'] > 0


def test_one_scale_for_many_pictures_the_view_from_above_and_the_surface_as_csv(tmp_path):
    """0.356.4 (for an article: six pictures on one scale): range [low, high] — white exactly on zero, the halves
    stretched apart; view 'top' — along the normal of the mean plane; the ESP surface as CSV."""
    colours, _ = hw.scale_colors([-60, -30, 0, 15, 30, 90], span=(-60, 30))
    white, blue, red = np.ones(3), np.array([0x0a, 0x2f, 0xd8]) / 255, np.array([0xd8, 0x12, 0x0a]) / 255
    assert np.allclose(colours[2], white) and np.allclose(colours[0], blue) and np.allclose(colours[4], red)
    assert np.allclose(colours[1], (blue + white) / 2) and np.allclose(colours[3], (white + red) / 2)
    assert np.allclose(colours[5], red)  # beyond the range — its end
    for wrong in ([10, 30], [-5], 'wide'):
        with pytest.raises(ValueError, match='range'):
            hw.colour_range(wrong)
    assert hw.view_angles('top') == (90.0, -90.0) and hw.view_angles([30, 10]) == (30.0, 10.0)
    with pytest.raises(ValueError, match='view'):
        hw.view_angles('below')
    made = hw.plane_map(WATER, 'laplacian', atoms=[1, 2, 3], points=61, cps=False, out=tmp_path, range=[-2, 1])
    assert _png(made['picture'])
    files = hw._write_surface(tmp_path, 'w', [[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], [-0.01, 0, 0.02])
    lines = Path(files['vertices']).read_text().splitlines()
    assert lines[0] == 'x_A,y_A,z_A,esp_au,esp_kcal_mol' and lines[1].endswith(',-6.2751')
    assert Path(files['triangles']).read_text().splitlines() == ['i,j,k', '0,1,2'] and files['triangle_count'] == 1


def test_a_map_of_multiwfn_is_laid_on_our_axes():
    """0.356.4: Multiwfn's grid has axes of its own in the plane (turned, mirrored) — resampled on u, v, a field
    f = x + 2y of the plane comes back where it is; before, a map of water put the peak of H3 1.5 Å off."""
    u, v, origin = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.zeros(3)
    turn = np.radians(130)
    a_axis = 0.1 * np.array([np.cos(turn), np.sin(turn), 0])
    b_axis = 0.1 * np.array([np.sin(turn), -np.cos(turn), 0])  # mirrored: a left-handed pair
    i, j = np.meshgrid(np.arange(61), np.arange(61), indexing='ij')
    points = np.array([-3.0, 1.0, 0]) + i[..., None] * a_axis + j[..., None] * b_axis
    values = points[..., 0] + 2 * points[..., 1]
    xs, ys, back = hw._on_our_axes(points, values, origin, u, v)
    gx, gy = np.meshgrid(xs, ys)
    known = np.isfinite(back)
    assert known.mean() > 0.99 and np.allclose(back[known], (gx + 2 * gy)[known], atol=1e-9)


def test_the_esp_on_one_scale_from_above(tmp_path):
    from modules.spectrum.wavefunction import multiwfn

    if multiwfn.find() is None:
        pytest.skip('Multiwfn is not installed here')
    made = hw.esp_surface(FCHK, out=tmp_path, cores=2, view='top', range=[-60, 30])
    assert _png(made['picture']) and made['view'] == [90.0, -90.0] and made['scale'].endswith('-60 … 30')
    rows = np.loadtxt(made['vertices'], delimiter=',', skiprows=1)
    assert rows.shape == (made['vertex_count'], 5) and rows[:, 4].min() < -30 and rows[:, 4].max() > 20
    assert np.loadtxt(made['triangles'], delimiter=',', skiprows=1, dtype=int).max() < made['vertex_count']


def test_the_tools_of_the_server(tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).parents[2] / 'tools'))
    import azimuth_mcp

    server = azimuth_mcp.Server(journal=None)
    found = server.call('azimuth_orbitals', {'path': str(WATER), 'around': 1})
    assert [r['label'] for r in found['spins']['alpha']['orbitals']] == ['HOMO', 'LUMO']
    made = server.call('azimuth_wavefunction', {'path': str(WATER), 'action': 'graph', 'out': str(tmp_path)})
    assert made['state'] == 'done' and made['result']['counts']['b'] == 2
    with pytest.raises(ValueError, match='action'):
        server.call('azimuth_wavefunction', {'path': str(WATER), 'action': 'paint'})
