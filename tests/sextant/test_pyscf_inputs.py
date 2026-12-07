"""The script of PySCF Sextant writes, its run and its installation (modules/sextant/pyscf_inputs.py, 0.359.0).

Oracles: the script compiles and carries the settings asked for (the names of Libxc and of the basis library of PySCF
2.15.1, checked on it 2026-12-07); what PySCF is not asked here is refused with what to choose; the constraints file
of geomeTRIC («$freeze», atoms from 1 — its documentation); the outputs of these scripts run by PySCF 2.15.1
(tests/data/pyscf) give the progress and the normal end; the prefix of PySCF is found without starting its Python.
"""

import ast
import os
import sys

import pytest

from azimuth.core import Atom, Calculation, Molecule
from modules.sextant import inputs, install_tools, pyscf_inputs, runner

from pathlib import Path

DATA = Path(__file__).parents[1] / 'data' / 'pyscf'
WATER = Molecule('water', (Atom('O', 0.0, 0.0, 0.117), Atom('H', 0.0, 0.757, -0.469), Atom('H', 0.0, -0.757, -0.469)))


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_carries_the_settings_and_compiles():
    calc = Calculation('PBE0', 'def2-TZVP', 'Оптимизация + частоты', cores=4, memory_mb=1500, dispersion='D3BJ',
                       solvent='water', opt_conv='tight', max_cycles=50)
    script = pyscf_inputs.pyscf_script(WATER, calc, windows=False)
    compile(script, 'job.py', 'exec')
    s = settings(script)
    assert (s['xc'], s['basis'], s['dispersion'], s['epsilon']) == ('pbe0', 'def2-tzvp', 'd3bj', 78.36)
    assert (s['cores'], s['memory'], s['optimize'], s['frequencies'], s['max_cycles'], s['tight']) == (4, 6000, True, True, 50, True)
    assert 'O 0.00000000 0.00000000 0.11700000' in script and s['base'] == 'H2O_PBE0_def2-TZVP_water'
    td = settings(pyscf_inputs.pyscf_script(WATER, Calculation(task='Спектр UV-Vis (TD-DFT)', states=7, tddft_mode='full',
                                                               triplets=True), windows=False))
    assert td['tddft'] and (td['states'], td['tda'], td['triplets']) == (7, False, True)
    radical = settings(pyscf_inputs.pyscf_script(Molecule('OH', (Atom('O', 0, 0, 0), Atom('H', 0, 0, 0.97))),
                                                 Calculation(task='Энергия', multiplicity=2), windows=False))
    assert radical['spin'] == 1
    cas = settings(pyscf_inputs.pyscf_script(WATER, Calculation('CASSCF', 'cc-pVDZ', 'Энергия', cas_electrons=4,
                                                                cas_orbitals=3), windows=False))
    assert cas['cas'] == (3, 4)


def test_the_constraints_of_geometric():
    script = pyscf_inputs.pyscf_script(WATER, Calculation(task='Оптимизация'), (('B', (0, 1)), ('C', (2,)), ('A', (1, 0, 2))),
                                       windows=False)
    assert "CONSTRAINTS = '$freeze\\ndistance 1 2\\nxyz 3\\nangle 2 1 3\\n'" in script
    assert "CONSTRAINTS = ''" in pyscf_inputs.pyscf_script(WATER, Calculation(task='Энергия'), (('B', (0, 1)),),
                                                           windows=False)


@pytest.mark.parametrize('calc, words', [
    (Calculation(task='ЯМР (экранирование)'), 'ORCA'),
    (Calculation('ωB97X-D3'), 'нет метода'),  # Libxc of PySCF 2.15 does not parse it
    (Calculation(basis='pcSseg-1'), 'нет базиса'),
    (Calculation('CCSD(T)', 'cc-pVDZ', 'Оптимизация'), 'только энергию'),
    (Calculation('MP2', 'cc-pVDZ', 'Оптимизация + частоты'), 'только энергию'),
    (Calculation(task='Энергия', solvent='water', solvent_model='smd'), 'C-PCM'),
    (Calculation(task='Энергия', extra='mf.xc = "pbe"'), 'скрипт'),
    (Calculation('HF', task='Энергия', dispersion='D3BJ'), 'к HF'),
])
def test_what_is_not_written_for_pyscf_is_refused(calc, words):
    with pytest.raises(ValueError, match=words):
        pyscf_inputs.pyscf_script(WATER, calc, windows=False)


def test_no_dispersion_on_windows_and_the_tasks_of_sextant():
    with pytest.raises(ValueError, match='Windows'):
        pyscf_inputs.pyscf_script(WATER, Calculation(task='Энергия', dispersion='D4'), windows=True)
    assert pyscf_inputs.pyscf_script(WATER, Calculation(task='Энергия'), windows=True)
    assert 'pyscf' in inputs.KINDS and inputs.tasks_for('pyscf') == pyscf_inputs.PYSCF_TASKS
    files = inputs.input_files('pyscf', WATER, Calculation(task='Энергия'))
    assert list(files) == ['H2O_B3LYP_def2-SVP.py'] and inputs.preview('pyscf', WATER, Calculation(task='Энергия'))


def test_the_progress_and_the_end_of_a_run():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    cycles, energy = runner.progress('pyscf', text)
    assert cycles == 4 and energy == pytest.approx(-76.35831575, abs=1e-7)
    assert runner.finished_normally('pyscf', text, 0)
    assert not runner.finished_normally('pyscf', text.replace('@@AZIMUTH {"kind": "done"}', ''), 0)


@pytest.mark.skipif(os.name == 'nt', reason='a POSIX prefix')
def test_the_python_of_pyscf_is_found_and_run(tmp_path):
    root = tmp_path / 'Azimuth'
    python = install_tools.pyscf_prefix(root) / 'bin' / 'python'
    (install_tools.pyscf_prefix(root) / 'lib' / 'python3.12' / 'site-packages' / 'pyscf').mkdir(parents=True)
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_text('#!/bin/sh\n')
    python.chmod(0o755)
    assert install_tools.pyscf_program(root, windows=False) == python
    lonely = tmp_path / 'other' / 'bin' / 'python3'  # a Python without PySCF is not PySCF
    lonely.parent.mkdir(parents=True)
    lonely.write_text('#!/bin/sh\n')
    lonely.chmod(0o755)
    assert runner.find_program('pyscf', configured=str(lonely), home=tmp_path, path_env=str(lonely.parent),
                               system=False) is None
    assert runner.find_program('pyscf', configured=str(python), system=False) == python
    with pytest.raises(ValueError, match='PySCF'):
        runner.check_program('pyscf', lonely)
    spec = runner.prepare('pyscf', python, WATER, Calculation(task='Энергия', cores=1), (), tmp_path / 'jobs',
                          __import__('datetime').datetime(2026, 12, 7, 12, 0))
    assert spec.command == (str(python), '-u', 'H2O_B3LYP_def2-SVP.py') and spec.output.name == 'H2O_B3LYP_def2-SVP.out'
    assert spec.env['PYTHONNOUSERSITE'] == '1' and spec.env['PYSCF_TMPDIR'] == str(spec.folder)


def test_the_installation_of_pyscf():
    root = Path('/x/Azimuth')
    mac = install_tools.command('/bin/mamba', root, ['pyscf'], windows=False, darwin=True)
    assert mac[1:5] == ['create', '-y', '-p', str(root / '.tools' / 'pyscf')]
    assert mac[-3:] == ['pyscf', 'geometric', 'pyscf-dispersion']
    windows = install_tools.command('/bin/mamba', root, ['pyscf'], windows=True, darwin=False)
    assert windows[-2:] == ['pyscf', 'geometric']  # no pyscf-dispersion for win-64
    assert install_tools.places(root, ['xtb', 'pyscf']) == [root / '.tools' / 'calc', root / '.tools' / 'pyscf']
    assert sys.executable  # the check itself runs the Python of the prefix (install_pyscf, PYSCF_CHECK)
    assert 'Azimuth check' in install_tools.PYSCF_CHECK
