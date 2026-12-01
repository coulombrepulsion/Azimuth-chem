"""Two layers of ORCA, QM/QM2 (azimuth/core.qm_layers, qm_block; the reader of its energy).

Oracle: a real run of ORCA 6.0.1 (tests/data/orca_qmqm2, its input written by hand): NH₄⁺·H₂O with NH₄⁺ (atoms 1–5) by
B3LYP/def2-SVP and the water by HF-3c — «! … QM/HF-3c», %qmmm with QMAtoms {0:4}, Charge_Total 1, Mult_Total 1, and
«* xyz 1 1» of the high level; ORCA prints «Charge of total system ... 1», 10 electrons in the high level and the energy
of the whole −132.360969495729 Eh («(QM/QM2)»), the plain line −56.8317 being the high level alone. The other checks
are counted: the water as the high level (atoms 6–8) is neutral — «* xyz 0 1» and QMAtoms {5:7}; NH₄ taken neutral has
11 electrons — singlet refused; every atom, or a TD-DFT task, refused.
"""

from pathlib import Path

import pytest

from azimuth.core import TDDFT_TASK, Calculation, orca_input, read_xyz

DATA = Path(__file__).resolve().parents[1] / 'data' / 'orca_qmqm2'
XYZ = ('8\nnh4 water\nN 0.000 0.000 0.000\nH 0.590 0.590 0.590\nH -0.590 -0.590 0.590\nH -0.590 0.590 -0.590\n'
       'H 0.590 -0.590 -0.590\nO 1.700 1.700 1.700\nH 2.250 1.400 2.400\nH 2.300 2.300 1.300\n')


def calc(**more):
    base = dict(method='B3LYP', basis='def2-SVP', task='Энергия', charge=1, multiplicity=1, cores=2, memory_mb=1000,
                qm_atoms='1-5', qm2_method='HF-3c', qm_charge=1, qm_mult=1)
    base.update(more)
    return Calculation(**base)


def test_the_input_of_the_run():
    text = orca_input(read_xyz(XYZ), calc())
    first = text.splitlines()[1]
    assert first.startswith('! B3LYP') and first.endswith('QM/HF-3c')
    assert '%qmmm\n  QMAtoms {0:4} end\n  Charge_Total 1\n  Mult_Total 1\nend\n' in text and '* xyz 1 1\n' in text
    run = (DATA / 'nh4_water_qm_hf3c.inp').read_text(encoding='utf-8')
    assert 'QMAtoms {0:4} end' in run and 'Charge_Total 1' in run and 'Mult_Total 1' in run and '* xyz 1 1' in run


def test_other_layers_and_refusals():
    water = orca_input(read_xyz(XYZ), calc(qm_atoms='6-8', qm_charge=0))
    assert 'QMAtoms {5:7} end' in water and '* xyz 0 1\n' in water and 'Charge_Total 1' in water
    assert 'QMAtoms {0 2:3} end' in orca_input(read_xyz(XYZ), calc(qm_atoms='1, 3-4', qm_charge=0, qm_mult=2))
    plain = orca_input(read_xyz(XYZ), calc(qm_atoms=''))
    assert '%qmmm' not in plain and 'QM/' not in plain and '* xyz 1 1' in plain
    for bad in (dict(qm_charge=0), dict(qm_atoms='1-8'), dict(task=TDDFT_TASK),
                dict(qm2_method='MM')):
        with pytest.raises(ValueError):
            orca_input(read_xyz(XYZ), calc(**bad))


def test_the_energy_of_the_whole():
    from modules.spectrum.readers.outputs import read_any

    path = DATA / 'nh4_water_qm_hf3c.out'
    out = read_any(path.read_text(encoding='utf-8'), str(path))
    assert abs(out.energies[-1] - (-132.360969495729)) < 1e-9


def test_orca_is_given_xtb_for_the_low_level(tmp_path, monkeypatch):
    # the low level GFN2-xTB: ORCA starts the program xtb, told by XTBEXE (as for the method GFN2-xTB itself, ORCA
    # 6.0.1: «Please set the XTBEXE environment variable» without it); HF-3c needs no xtb
    from modules.sextant import runner

    import os

    if os.name == 'nt':
        pytest.skip('a POSIX script stands for ORCA')
    orca = tmp_path / 'orca_6' / 'orca'
    orca.parent.mkdir()
    orca.write_text('#!/bin/sh\n', encoding='utf-8')
    orca.chmod(0o755)
    (orca.parent / 'orca_scf').write_text('')  # the parts of ORCA beside it (runner checks them)
    monkeypatch.setattr(runner, 'xtb_for_orca', lambda program, configured=None, environ=None: tmp_path / 'xtb')
    spec = runner.prepare('orca', orca, read_xyz(XYZ), calc(qm2_method='XTB', cores=1), (), tmp_path / 'jobs')
    assert spec.env.get('XTBEXE') == str(tmp_path / 'xtb') and 'QM/XTB' in spec.folder.joinpath(
        next(p.name for p in spec.folder.iterdir() if p.suffix == '.inp')).read_text(encoding='utf-8')
    plain = runner.prepare('orca', orca, read_xyz(XYZ), calc(cores=1), (), tmp_path / 'jobs2')
    assert 'XTBEXE' not in plain.env or plain.env.get('XTBEXE') != str(tmp_path / 'xtb')
