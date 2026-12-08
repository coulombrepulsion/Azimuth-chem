"""The script of GPAW Sextant writes, its run and its installation (modules/sextant/gpaw_inputs.py, 0.366.0).

Oracles: the PAW datasets of gpaw-data 1.0.1 (LDA, PBE, RPBE, revPBE; BLYP and PBEsol have none — GPAW 26.11.0 refused
them on water, 2026-12-07); PBE0 only in plane waves; no dispersion in the conda-forge build («gpaw info»: DFT-D3 no,
DFT-D4 no); no Windows build on conda-forge; the outputs of tests/data/gpaw.
"""

import ast
import os
from pathlib import Path

import pytest

from azimuth.core import Atom, Calculation, Molecule, bases_for, methods_for
from modules.sextant import gpaw_inputs, inputs, install_tools, runner

DATA = Path(__file__).parents[1] / 'data' / 'gpaw'
WATER = Molecule('water', (Atom('O', 0.0, 0.0, 0.117), Atom('H', 0.0, 0.757, -0.469), Atom('H', 0.0, -0.757, -0.469)))


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_carries_the_settings_and_compiles():
    script = gpaw_inputs.gpaw_script(WATER, Calculation('RPBE', 'FD h 0.20 Å', 'Оптимизация + частоты', dispersion='',
                                                        cores=3, opt_conv='tight'), (('B', (0, 1)), ('C', (2,))))
    compile(script, 'job.py', 'exec')
    s = settings(script)
    assert (s['xc'], s['mode'], s['size'], s['cores'], s['fmax']) == ('RPBE', 'fd', 0.2, 3, 0.01)
    assert s['optimize'] and s['frequencies'] and s['fixed'] == [2] and s['bonds'] == [[0, 1]]
    pw = settings(gpaw_inputs.gpaw_script(WATER, Calculation('PBE0', 'PW 600 эВ', 'Энергия', dispersion='')))
    assert (pw['mode'], pw['size'], pw['optimize']) == ('pw', 600.0, False)
    assert methods_for('gpaw') == ('PBE', 'PBE0', 'LDA', 'RPBE', 'revPBE') or set(methods_for('gpaw')) == {
        'LDA', 'PBE', 'RPBE', 'revPBE', 'PBE0'}
    assert set(bases_for('gpaw')) == {'LCAO dzp', 'FD h 0.20 Å', 'PW 400 эВ', 'PW 600 эВ'}
    assert 'LCAO dzp' not in bases_for('orca') and 'RPBE' not in methods_for('orca')
    assert inputs.tasks_for('gpaw') == gpaw_inputs.GPAW_TASKS
    files = inputs.input_files('gpaw', WATER, Calculation('PBE', 'LCAO dzp', 'Энергия', dispersion=''))
    assert list(files) == ['H2O_PBE_LCAO_dzp.py']


@pytest.mark.parametrize('calc, words', [
    (Calculation('B3LYP', 'LCAO dzp', 'Энергия', dispersion=''), 'нет метода'),
    (Calculation('PBE', 'def2-SVP', 'Энергия', dispersion=''), 'нет базиса'),
    (Calculation('PBE0', 'LCAO dzp', 'Энергия', dispersion=''), 'плоскими волнами'),
    (Calculation('PBE0', 'PW 400 эВ', 'Оптимизация + частоты', dispersion=''), 'Частоты'),
    (Calculation('PBE', 'LCAO dzp', 'Спектр UV-Vis (TD-DFT)', dispersion=''), 'задачу'),
    (Calculation('PBE', 'LCAO dzp', 'Энергия', dispersion='D3BJ'), 'Дисперсионной'),
    (Calculation('PBE', 'LCAO dzp', 'Энергия', dispersion='', solvent='water'), 'растворитель'),
    (Calculation('PBE', 'LCAO dzp', 'Энергия', dispersion='', extra='x'), 'скрипт'),
])
def test_what_is_not_written_for_gpaw_is_refused(calc, words):
    with pytest.raises(ValueError, match=words):
        gpaw_inputs.gpaw_script(WATER, calc)


def test_an_angle_is_not_frozen_by_ase_here():
    with pytest.raises(ValueError, match='углы'):
        gpaw_inputs.gpaw_script(WATER, Calculation('PBE', 'LCAO dzp', 'Оптимизация', dispersion=''), (('A', (1, 0, 2)),))


def test_the_progress_and_the_end_of_a_run():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    cycles, energy = runner.progress('gpaw', text)
    assert cycles == 3 and energy == pytest.approx(-76.39603223541584, abs=1e-6)
    assert runner.finished_normally('gpaw', text, 0)


@pytest.mark.skipif(os.name == 'nt', reason='a POSIX prefix')
def test_the_python_of_gpaw_is_found_and_run(tmp_path):
    prefix = install_tools.gpaw_prefix(tmp_path)
    python = prefix / 'bin' / 'python'
    (prefix / 'lib' / 'python3.14' / 'site-packages' / 'gpaw').mkdir(parents=True)
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\n')
    python.chmod(0o755)
    assert install_tools.gpaw_program(tmp_path) == python
    assert runner.check_program('gpaw', python) == python
    spec = runner.prepare('gpaw', python, WATER, Calculation('PBE', 'LCAO dzp', 'Энергия', dispersion=''), (),
                          tmp_path / 'jobs', __import__('datetime').datetime(2026, 12, 7, 12, 0))
    assert spec.command == (str(python), '-u', 'H2O_PBE_LCAO_dzp.py') and spec.env['PYTHONNOUSERSITE'] == '1'


def test_the_installation_of_gpaw():
    root = Path('/x/Azimuth')
    argv = install_tools.command('/bin/mamba', root, ['gpaw'], windows=False, darwin=True)
    assert argv[4] == str(root / '.tools' / 'gpaw')
    assert argv[-3:] == ['gpaw=*=*nompi*', 'gpaw-data', 'phonopy']  # no MPI, the PAW datasets, Phonopy (0.372.0)
    compile(install_tools.GPAW_CHECK, 'check', 'exec')
