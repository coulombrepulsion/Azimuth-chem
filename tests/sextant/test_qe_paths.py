"""The band path and the steps of the bands and the density of states.

Oracles: for the fcc lattice X = (0, 1, 0) and L = (½, ½, ½) of the conventional reciprocal basis are at |k| = 2π/a and
2π/a·√3/2 from Γ (Bradley & Cracknell); in the primitive cell of crystal.primitive (rows P) the fractions are f·Pᵀ —
X of silicon is (½, 0, ½) there by hand: (0, 1, 0)·Pᵀ with P = ((½, ½, 0), (½, 0, −½), (0, ½, −½)).
The outputs of pw.x 7.6 for silicon (tests/data/qe): 297 k-points of 8 bands, the top of the valence band 6.2016 eV at
Γ.
"""

from math import pi, sqrt
from pathlib import Path

import pytest

from modules.compass.chemistry import crystal as cr
from modules.sextant import qe_inputs, qe_paths
from modules.spectrum.readers import qe
from tests.sextant.test_qe_inputs import silicon

DATA = Path(__file__).resolve().parents[1] / 'data' / 'qe'


def test_the_fcc_path_of_silicon():
    si = silicon()
    assert qe_paths.lattice(si) == 'cF'
    basis = cr.primitive_basis(si)
    p = qe_paths.path(si, basis)
    labels = [label for _, label in p.ticks]
    assert labels == ['Γ', 'X', 'W', 'K', 'Γ', 'L', 'U', 'W', 'L', 'K|U', 'X']
    x = [t for t, _ in p.ticks]
    a = si.cell.a
    assert abs(x[1] - 2 * pi / a) < 1e-9  # Γ–X
    assert abs(x[5] - x[4] - 2 * pi / a * sqrt(3) / 2) < 1e-9  # Γ–L
    ticks = {'K|U': x[9]}
    x_point = p.fractions[p.x.index(x[1])]
    expected = tuple(sum(f * b for f, b in zip((0, 1, 0), row)) for row in basis)
    assert all(abs(u - v) < 1e-9 for u, v in zip(x_point, expected)) and abs(expected[0] - 0.5) < 1e-9
    assert p.breaks == [p.x.index(ticks['K|U']) + 1] and len(p.fractions) == len(p.x)


def test_a_general_lattice_gets_the_general_path():
    from tests.compass.test_crystal_contacts import water_chain

    from dataclasses import replace

    p = qe_paths.path(replace(water_chain(), cell=cr.Cell(3.0, 4.0, 5.0, 80.0, 85.0, 95.0)))  # P 1 — triclinic
    assert p.general and [label for _, label in p.ticks] == ['Γ', 'X|Γ', 'Y|Γ', 'Z']
    # the box 2.9 × 6 × 6 Å of the chain is a tetragonal lattice (its fourfold axis along a): the path of that zone
    q = qe_paths.path(water_chain())
    assert q.kind == 'tP' and not q.general and [label for _, label in q.ticks][:5] == ['Γ', 'X', 'M', 'Γ', 'Z']
    assert q.fractions[q.x.index(q.ticks[4][0])] == pytest.approx((0.5, 0.0, 0.0))  # Z — along the short edge a


def test_a_primitive_cell_written_as_p1_gets_the_path_of_its_lattice():
    """The owner, 2026-12-15: the primitive cell of silicon in P 1 got Γ–X, Γ–Y, Γ–Z of a triclinic cell — three
    points L; X was not computed. Oracle: the path of the same crystal from its file with the group F d -3 m — the
    same |k| at every point; X = (½, 0, ½) and L = (½, 0, 0) of the primitive reciprocal cell (Setyawan & Curtarolo)."""
    import numpy as np

    si = silicon()
    whole = qe_paths.path(si, cr.primitive_basis(si))
    alone = cr.primitive(si)
    assert alone.space_group == 'P 1' and len(alone.operations) == 1 and qe_paths.lattice(alone) == 'other'
    p = qe_paths.path(alone)
    assert p.kind == 'cF' and not p.general and p.x == pytest.approx(whole.x)
    assert [label for _, label in p.ticks] == [label for _, label in whole.ticks]
    assert [x for x, _ in p.ticks] == pytest.approx([x for x, _ in whole.ticks])
    at = lambda n: p.fractions[p.x.index(p.ticks[n][0])]
    assert at(1) == pytest.approx((0.5, 0.0, 0.5), abs=1e-9) and at(5) == pytest.approx((0.5, 0.0, 0.0), abs=1e-9)
    b_whole = 2 * pi * np.linalg.inv(np.array(cr.primitive_basis(si)) @ np.array(si.cell.vectors())).T
    b_alone = 2 * pi * np.linalg.inv(np.array(alone.cell.vectors())).T
    assert np.linalg.norm(np.array(p.fractions) @ b_alone, axis=1) == pytest.approx(
        np.linalg.norm(np.array(whole.fractions) @ b_whole, axis=1), abs=1e-9)


def test_the_steps_of_the_bands_and_of_the_density_of_states(tmp_path):
    (tmp_path / 'Si.upf').write_text('<PP_HEADER z_valence="4.000000000000000E+000" />', encoding='utf-8')
    prim = cr.primitive(silicon())
    pseudo = {'Si': ('Si.upf', 30.0, 240.0)}
    assert qe_inputs.valence(tmp_path / 'Si.upf') == 4.0 and qe_inputs.bands_count(prim, pseudo, tmp_path) == 8
    bands = qe_inputs.steps(prim, qe_inputs.BANDS_TASK, pseudo, str(tmp_path), basis=cr.primitive_basis(silicon()),
                            conventional=silicon())
    assert [s[:2] for s in bands] == [('scf.in', 'pw.x'), ('bands.in', 'pw.x')]
    assert "calculation = 'bands'" in bands[1][2] and 'nbnd = 8' in bands[1][2] and 'tstress' not in bands[1][2]
    # 0.379.1: the same path as its corners — «K_POINTS crystal_b» (slide 28 of lecture 13). 11 ticks, a jump «K|U»: 12
    # corners; a segment of n points — n − 1 steps; the jump — 0; pw.x makes Σ steps + (runs) points: the 297 of the list
    listed = bands[1][2]
    assert 'K_POINTS crystal\n  297\n' in listed
    cornered = qe_inputs.steps(prim, qe_inputs.BANDS_TASK, pseudo, str(tmp_path), basis=cr.primitive_basis(silicon()),
                               conventional=silicon(), options=qe_inputs.Options(path_format='crystal_b'))[1][2]
    card = cornered[cornered.index('K_POINTS crystal_b'):].splitlines()
    rows = [line.split() for line in card[2:2 + int(card[1])]]
    assert int(card[1]) == 12 and [float(v) for v in rows[1][:3]] == pytest.approx([0.5, 0.0, 0.5])  # X after Γ
    steps = [int(r[3]) for r in rows]
    assert steps.count(0) == 1 and steps[-1] == 1 and sum(steps[:-1]) + 2 == 297
    assert cornered[:cornered.index('K_POINTS')] == listed[:listed.index('K_POINTS')]  # nothing else differs
    with pytest.raises(ValueError):
        qe_inputs.steps(prim, qe_inputs.BANDS_TASK, pseudo, str(tmp_path), options=qe_inputs.Options(path_format='tpiba'))
    dos = qe_inputs.steps(prim, qe_inputs.DOS_TASK, pseudo, str(tmp_path))
    assert [s[1] for s in dos] == ['pw.x', 'pw.x', 'dos.x', 'projwfc.x'] and "fildos = 'azimuth.dos'" in dos[2][2]
    assert "filpdos = 'azimuth'" in dos[3][2] and qe_inputs.optional_output('projwfc.in', 'projwfc.x') == 'projwfc.out'
    assert "occupations = 'tetrahedra_opt'" in dos[1][2] and 'smearing' not in dos[1][2]


def test_the_bands_and_the_dos_of_pw76():
    text = (DATA / 'si_bands_pw76.out').read_text(encoding='utf-8')
    assert len(qe.runs(text)) == 2 and qe.read(qe.runs(text)[0]).highest == 6.2012
    found = qe.bands(text)
    assert len(found.k) == 297 and all(len(e) == 8 for e in found.energies)
    assert found.energies[0][:4] == [-5.7594, 6.2016, 6.2016, 6.2016]  # Γ: the triply degenerate top of the valence band
    gap = min(e[4] for e in found.energies) - max(e[3] for e in found.energies)
    assert abs(gap - 0.5741) < 1e-4
    dos = qe.read_dos((DATA / 'si_dos_pw76.dos').read_text(encoding='utf-8'))
    assert dos.fermi == 6.651 and len(dos.energies) == 2207 and abs(dos.integrated[-1] - 16.0) < 1e-6


def anatase(a=3.785, c=9.514):
    text = (f'data_anatase\n_cell_length_a {a}\n_cell_length_b {a}\n_cell_length_c {c}\n_cell_angle_alpha 90\n'
            "_cell_angle_beta 90\n_cell_angle_gamma 90\n_space_group_name_H-M_alt 'I 41/a m d :1'\nloop_\n_atom_site_label\n"
            '_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\nTi1 0 0 0\nO1 0 0 0.2081\n')
    return cr.parse_cif(text)


def test_the_path_of_a_body_centred_tetragonal_lattice():
    # anatase (c > a): the path of Setyawan & Curtarolo for BCT₂. The oracle is the geometry of the zone, not their
    # table: a point on a face of the Brillouin zone is as far from Γ as from a neighbouring point G of the
    # reciprocal lattice — for a body-centred cell the G = h b₁ + k b₂ + l b₃ of the conventional cell with h + k + l
    # even — and no G is nearer
    import numpy as np

    crystal = anatase()
    assert qe_paths.lattice(crystal) == 'tI' and len(cr.unit_cell(cr.primitive(crystal))) == 6
    a, c = 3.785, 9.514
    for cell_a, cell_c in ((a, c), (4.0, 3.0)):  # BCT₂ and BCT₁
        points, segments = qe_paths.body_centred_tetragonal(cell_a, cell_c)
        scale = np.array([2 * pi / cell_a, 2 * pi / cell_a, 2 * pi / cell_c])
        lattice = [np.array((h, k, m)) * scale for h in range(-2, 3) for k in range(-2, 3) for m in range(-3, 4)
                   if (h + k + m) % 2 == 0 and (h, k, m) != (0, 0, 0)]
        for label, f in points.items():
            k = np.array(f) * scale
            nearest = min(float(np.linalg.norm(k - g)) for g in lattice)
            if label == 'Γ':
                continue
            assert nearest == pytest.approx(float(np.linalg.norm(k)), abs=1e-9), label  # on the boundary of the zone
        assert all(label in points for run in segments for label in run)
    p = qe_paths.path(crystal, cr.primitive_basis(crystal))
    assert [label for _, label in p.ticks] == ['Γ', 'X', 'Y', 'Σ', 'Γ', 'Z', 'Σ₁', 'N', 'P', 'Y₁', 'Z|X', 'P'] and not p.general
    assert p.ticks[1][0] == pytest.approx(2 * pi / a * sqrt(2) / 2)  # X = (½, ½, 0) of the conventional cell
    assert p.ticks[5][0] - p.ticks[4][0] == pytest.approx(2 * pi / c)  # Γ–Z: to the face along c
    # the fractions in the primitive cell: integers for a vector of the reciprocal lattice — Z twice is one
    index = next(k for k, x in enumerate(p.x) if abs(x - p.ticks[5][0]) < 1e-9)
    assert np.allclose(np.array(p.fractions[index]) * 2, np.round(np.array(p.fractions[index]) * 2), atol=1e-9)
    assert [label for _, label in qe_paths.path(anatase(4.0, 3.0)).ticks][:4] == ['Γ', 'X', 'M', 'Γ']


def test_the_steps_of_the_charges_of_bader(tmp_path):
    # 0.311.0: scf, then pp.x — the valence density (an error of it ends the job) and the density with the cores (PAW
    # only: its error is its own, ae.in → pp-ae.out), each a Gaussian cube of the whole FFT grid
    from modules.sextant import cluster, qe_local

    (tmp_path / 'Si.upf').write_text('<PP_HEADER z_valence="4.000000000000000E+000" />', encoding='utf-8')
    steps = qe_inputs.steps(cr.primitive(silicon()), qe_inputs.BADER_TASK, {'Si': ('Si.upf', 30.0, 240.0)}, str(tmp_path))
    assert [s[:2] for s in steps] == [('scf.in', 'pw.x'), ('rho.in', 'pp.x'), ('ae.in', 'pp.x')]
    assert "calculation = 'scf'" in steps[0][2]
    for (_name, _tool, text), plot, cube in zip(steps[1:], (0, 21), qe_inputs.BADER_CUBES):
        assert f'plot_num = {plot}' in text and 'output_format = 6' in text and 'iflag = 3' in text
        assert f"fileout = '{cube}'" in text and "outdir = './out'" in text
    assert qe_inputs.optional_output('rho.in', 'pp.x') is None and qe_inputs.optional_output('ae.in', 'pp.x') == 'pp-ae.out'
    lines = cluster.qe_lines(4, [s[:2] for s in steps])
    assert any('-in rho.in >> pw.out 2>&1 || exit $?' in line for line in lines)
    assert any('-in ae.in > pp-ae.out 2>&1 || true' in line for line in lines)
    _argv, script, _env = qe_local.posix_command(steps, '/opt/qe/bin/pw.x', 2, environ={})
    assert '/opt/qe/bin/pp.x -in ae.in > pp-ae.out 2>&1 || true' in script and '/opt/qe/bin/pp.x -in rho.in\n' in script
