"""The script of VeloxChem Sextant writes, its run and its installation (modules/sextant/veloxchem_inputs.py, 0.363.0).

Oracles: the functionals of available_functionals() of VeloxChem 1.0rc4 that computed water on the owner's Mac (an
unknown name aborts the process, so it must not be written); its D4 only; the constraints of geomeTRIC
(«freeze distance 1 2», atoms from 1); its own conda channel; the outputs of tests/data/veloxchem.
"""

import ast
import os
from pathlib import Path

import pytest

from azimuth.core import Atom, Calculation, Molecule, bases_for, methods_for
from modules.sextant import inputs, install_tools, runner, veloxchem_inputs

DATA = Path(__file__).parents[1] / 'data' / 'veloxchem'
WATER = Molecule('water', (Atom('O', 0.0, 0.0, 0.117), Atom('H', 0.0, 0.757, -0.469), Atom('H', 0.0, -0.757, -0.469)))


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_carries_the_settings_and_compiles():
    script = veloxchem_inputs.veloxchem_script(WATER, Calculation('PBE0', 'def2-TZVP', 'Оптимизация + частоты',
                                                                  dispersion='D4', solvent='water', cores=3,
                                                                  opt_conv='tight'), (('B', (0, 1)), ('C', (2,))))
    compile(script, 'job.py', 'exec')
    s = settings(script)
    assert (s['xc'], s['basis'], s['dispersion'], s['epsilon'], s['cores']) == ('pbe0', 'def2-TZVP', True, 78.36, 3)
    assert s['optimize'] and s['frequencies'] and s['tight'] and s['constraints'] == ['freeze distance 1 2', 'freeze xyz 3']
    td = settings(veloxchem_inputs.veloxchem_script(WATER, Calculation('CAM-B3LYP', 'def2-SVP', 'Спектр UV-Vis (TD-DFT)',
                                                                       dispersion='', states=7, tddft_mode='full')))
    assert td['tddft'] and (td['states'], td['tda']) == (7, False)
    assert 'ωB97X-D3' not in methods_for('veloxchem') and 'B3LYP' in methods_for('veloxchem')
    assert 'def2-SVP' in bases_for('veloxchem') and 'pcSseg-1' not in bases_for('veloxchem')
    assert inputs.tasks_for('veloxchem') == veloxchem_inputs.VELOXCHEM_TASKS
    assert list(inputs.input_files('veloxchem', WATER, Calculation(task='Энергия', dispersion=''))) == ['H2O_B3LYP_def2-SVP.py']


@pytest.mark.parametrize('calc, words', [
    (Calculation('ωB97X-D3', 'def2-SVP', 'Энергия', dispersion=''), 'нет метода'),
    (Calculation('B3LYP', 'def2-SVP', 'ЯМР (экранирование)', dispersion=''), 'задачу'),
    (Calculation('B3LYP', 'def2-SVP', 'Энергия', dispersion='D3BJ'), 'D4'),
    (Calculation('HF', 'def2-SVP', 'Энергия', dispersion='D4'), 'к HF'),
    (Calculation('B3LYP', 'def2-SVP', 'Энергия', dispersion='', solvent='water', solvent_model='smd'), 'C-PCM'),
    (Calculation('B3LYP', 'def2-SVP', 'Спектр UV-Vis (TD-DFT)', dispersion='', multiplicity=3), 'синглетного'),
    (Calculation('B3LYP', 'def2-SVP', 'Энергия', dispersion='', extra='x'), 'скрипт'),
])
def test_what_is_not_written_for_veloxchem_is_refused(calc, words):
    with pytest.raises(ValueError, match=words):
        veloxchem_inputs.veloxchem_script(WATER, calc)


def test_the_progress_and_the_end_of_a_run():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    cycles, energy = runner.progress('veloxchem', text)
    assert cycles == 4 and energy == pytest.approx(-76.35832550031701, abs=1e-9)
    assert runner.finished_normally('veloxchem', text, 0)


@pytest.mark.skipif(os.name == 'nt', reason='a POSIX prefix')
def test_the_python_of_veloxchem_is_found_and_run(tmp_path):
    prefix = install_tools.veloxchem_prefix(tmp_path)
    python = prefix / 'bin' / 'python'
    (prefix / 'lib' / 'python3.13' / 'site-packages' / 'veloxchem').mkdir(parents=True)
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\n')
    python.chmod(0o755)
    assert install_tools.veloxchem_program(tmp_path, windows=False) == python
    assert runner.check_program('veloxchem', python) == python
    spec = runner.prepare('veloxchem', python, WATER, Calculation(task='Энергия', dispersion=''), (), tmp_path / 'jobs',
                          __import__('datetime').datetime(2026, 12, 7, 12, 0))
    assert spec.command == (str(python), '-u', 'H2O_B3LYP_def2-SVP.py') and spec.env['PYTHONNOUSERSITE'] == '1'


def test_the_installation_of_veloxchem():
    root = Path('/x/Azimuth')
    argv = install_tools.command('/bin/mamba', root, ['veloxchem'], windows=False, darwin=True)
    assert argv[4] == str(root / '.tools' / 'veloxchem')
    assert argv[argv.index('-c') + 1] == 'https://conda.anaconda.org/veloxchem'  # its channel before conda-forge
    assert argv[-2:] == ['veloxchem', 'dftd4-python']
    compile(install_tools.VELOXCHEM_CHECK, 'check', 'exec')
