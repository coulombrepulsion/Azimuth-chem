"""The optical properties of Quantum ESPRESSO (modules/compass/chemistry/optics.py, qe_inputs.OPTICS_TASK).

Oracles: silicon of the task «Оптические свойства» run on the owner's Mac, 2026-12-04 (pw.x, ph.x and epsilon.x 7.6,
SSSP 1.3 efficiency, the primitive cell of examples/10-crystals/Si_diamond.cif; tests/data/qe/optics): ph.x — ε∞ =
13.56 by the linear response; epsilon.x — ε₁(0) = 51.36, four times too far from 1 (the same four for NaCl: 7.85 against
2.51 of ph.x; for norm-conserving PseudoDojo as for SSSP; with and without symmetry — optics.py §2); divided by 4 —
13.59 against 13.56; the peak E₂ of silicon at 3.7 eV (PBE; 4.2 eV measured). The relations n + ik = √ε, R at normal
incidence, α = 2ωk/c by hand on ε = 2 + 1i and 4 + 0i.
"""

import gzip
import math
from pathlib import Path

import numpy as np
import pytest

from modules.compass.chemistry import optics
from modules.sextant import qe_inputs

DATA = Path(__file__).resolve().parents[1] / 'data' / 'qe' / 'optics'


def run_folder(tmp_path, ph=True, programs=True):
    folder = tmp_path / 'run'
    folder.mkdir()
    for name in qe_inputs.EPS_FILES:
        (folder / name).write_bytes(gzip.decompress((DATA / (name + '.gz')).read_bytes()))
    if ph:
        (folder / 'ph-eps.out').write_bytes(gzip.decompress((DATA / 'ph-eps.out.gz').read_bytes()))
    if programs:
        (folder / 'pw.out').write_text((DATA / 'pw_programs.out').read_text(encoding='utf-8'), encoding='utf-8')
    return folder


def test_silicon_on_the_scale_of_ph_x(tmp_path):
    found = optics.read(run_folder(tmp_path))
    assert found.version == '7.6' and found.eps_ph == pytest.approx(13.56, abs=0.01)
    assert found.raw_eps0 == pytest.approx(51.36, abs=0.01) and (found.scale, found.how) == (4.0, 'ph')
    assert optics.eps_infinity(found) == pytest.approx(13.59, abs=0.01)
    eps1, eps2 = optics.isotropic(found)
    assert found.energy[int(np.argmax(eps2))] == pytest.approx(3.72, abs=0.03) and eps2.max() == pytest.approx(58.5, abs=1)
    assert len(found.energy) == 1501 and found.energy[-1] == pytest.approx(30.0)
    lines = optics.lines(found, optics.MEASURED['Si'])
    assert '13.59' in lines[0] and '13.56' in lines[1] and '11.7' in lines[2] and 'поделены на 4' in lines[-1]


def test_the_scale_without_ph_x_and_when_they_agree():
    assert optics.scale_of(51.4, 13.6, '7.6') == (4.0, 'ph')
    assert optics.scale_of(13.6, 13.6, '7.6') == (1.0, 'ph')  # a build that is right: kept even of 7.6
    assert optics.scale_of(30.0, 13.6, '7.6') == (1.0, 'unclear')
    assert optics.scale_of(51.4, None, '7.6') == (4.0, 'version') and optics.scale_of(51.4, None, '7.6.1')[0] == 4.0
    assert optics.scale_of(51.4, None, '7.2') == (1.0, 'unknown') and optics.scale_of(51.4, None, '') == (1.0, 'unknown')


def test_a_metal_has_no_ph_x(tmp_path):
    found = optics.read(run_folder(tmp_path, ph=False))
    assert (found.scale, found.how, found.eps_ph) == (4.0, 'version', None)
    assert optics.read(tmp_path) is None  # no files of epsilon.x


def test_n_k_absorption_and_reflectivity():
    d = optics.derived(np.array([1.0, 2.0]), np.array([2.0, 4.0]), np.array([1.0, 0.0]))
    n, k = math.sqrt((math.sqrt(5) + 2) / 2), math.sqrt((math.sqrt(5) - 2) / 2)
    assert d['n'][0] == pytest.approx(n) and d['k'][0] == pytest.approx(k)
    assert d['n'][1] == pytest.approx(2.0) and d['k'][1] == pytest.approx(0.0)
    assert d['reflectivity'][1] == pytest.approx(1 / 9)  # ((2 − 1)/(2 + 1))²
    assert d['alpha'][0] == pytest.approx(2 * 1.0 * k / optics.HBARC)  # 2ωk/c, cm⁻¹
    with pytest.raises(ValueError):
        optics.read_columns('# only a head\n')
    assert optics.ph_epsilon('nothing') is None and optics.version('') == ''


def test_the_steps_of_the_task(tmp_path):
    from tests.sextant.test_qe_paths import cr, silicon

    (tmp_path / 'Si.upf').write_text('<PP_HEADER z_valence="4.000000000000000E+000" />', encoding='utf-8')
    pseudo = {'Si': ('Si.upf', 30.0, 240.0)}
    steps = qe_inputs.steps(cr.primitive(silicon()), qe_inputs.OPTICS_TASK, pseudo, str(tmp_path))
    assert [s[:2] for s in steps] == [('scf.in', 'pw.x'), ('ph-eps.in', 'ph.x'), ('nscf.in', 'pw.x'),
                                      ('eps.in', 'epsilon.x')]
    assert qe_inputs.occupied_count(cr.primitive(silicon()), pseudo, str(tmp_path)) == 4
    nscf = steps[2][2]
    assert "calculation = 'nscf'" in nscf and 'nbnd = 12' in nscf and 'tetrahedra' not in nscf  # 3 × 4 occupied
    assert 'epsil = .true.' in steps[1][2] and 'trans = .false.' in steps[1][2]
    assert "calculation = 'eps'" in steps[3][2] and 'intrasmear = 0.0' in steps[3][2] and 'wmax = 30.0' in steps[3][2]
    assert qe_inputs.optional_output('ph-eps.in', 'ph.x') == 'ph-eps.out'
    with pytest.raises(ValueError):
        qe_inputs.steps(cr.primitive(silicon()), qe_inputs.OPTICS_TASK, pseudo, str(tmp_path),
                        options=qe_inputs.Options(functional='pbe0'))
