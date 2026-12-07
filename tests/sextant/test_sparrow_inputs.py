"""The script of SCINE Sparrow Sextant writes, its run and its installation (modules/sextant/sparrow_inputs.py, 0.362.0).

Oracles: the methods of Sparrow 3.1.0 (its calculators PM6, AM1, RM1, PM3, MNDO, DFTB0, DFTB2, DFTB3); the settings of
its geometry optimizer (geometry_optimization_settings of scine-utilities-python 6.0.0: geoopt_constrained_atoms only
in Cartesian coordinates); the gradient of its DFTB3 checked against central differences of the energy (wrong, so
refused for geometries and frequencies); the outputs in tests/data/sparrow give the progress and the normal end.
"""

import ast
import os
from pathlib import Path

import pytest

from azimuth.core import Atom, Calculation, Molecule, bases_for, methods_for
from modules.sextant import inputs, install_tools, runner, sparrow_inputs

DATA = Path(__file__).parents[1] / 'data' / 'sparrow'
WATER = Molecule('water', (Atom('O', 0.0, 0.0, 0.117), Atom('H', 0.0, 0.757, -0.469), Atom('H', 0.0, -0.757, -0.469)))


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_carries_the_settings_and_compiles():
    script = sparrow_inputs.sparrow_script(WATER, Calculation('PM6', task='Оптимизация + частоты', dispersion='',
                                                              opt_conv='tight', max_cycles=40))
    compile(script, 'job.py', 'exec')
    s = settings(script)
    assert (s['method'], s['optimize'], s['frequencies'], s['tight'], s['max_cycles']) == ('PM6', True, True, True, 40)
    assert s['base'] == 'H2O_PM6' and 'O 0.00000000 0.00000000 0.11700000' in script
    uv = settings(sparrow_inputs.sparrow_script(WATER, Calculation('DFTB2 (mio)', task='Спектр UV-Vis (TD-DFT)',
                                                                   dispersion='', states=8, triplets=True)))
    assert (uv['method'], uv['excited'], uv['states'], uv['triplets']) == ('DFTB2', True, 8, True)
    radical = settings(sparrow_inputs.sparrow_script(Molecule('OH', (Atom('O', 0, 0, 0), Atom('H', 0, 0, 0.97))),
                                                     Calculation('AM1', task='Энергия', dispersion='', multiplicity=2)))
    assert radical['unrestricted'] and radical['multiplicity'] == 2
    fixed = settings(sparrow_inputs.sparrow_script(WATER, Calculation('AM1', task='Оптимизация', dispersion=''),
                                                   (('C', (0, 1)),)))
    assert fixed['fixed'] == [0, 1]
    assert settings(sparrow_inputs.sparrow_script(WATER, Calculation('AM1', task='Энергия', dispersion=''),
                                                  (('C', (0,)),)))['fixed'] == []
    assert methods_for('sparrow') == ('PM6', 'AM1', 'RM1', 'MNDO', 'PM3', 'DFTB3 (3ob)', 'DFTB2 (mio)', 'DFTB0 (mio)')
    assert bases_for('sparrow') == () and inputs.tasks_for('sparrow') == sparrow_inputs.SPARROW_TASKS
    assert list(inputs.input_files('sparrow', WATER, Calculation('PM6', task='Энергия', dispersion=''))) == ['H2O_PM6.py']


@pytest.mark.parametrize('calc, words', [
    (Calculation('B3LYP', task='Энергия', dispersion=''), 'MNDO'),
    (Calculation('PM6', task='ЯМР (экранирование)', dispersion=''), 'задачу'),
    (Calculation('DFTB3 (3ob)', task='Оптимизация', dispersion=''), 'DFTB\\+'),
    (Calculation('DFTB3 (3ob)', task='Частоты и термохимия', dispersion=''), 'градиент'.capitalize()),
    (Calculation('PM6', task='Энергия', dispersion='', solvent='water'), 'растворитель'),
    (Calculation('DFTB3 (3ob)', task='Энергия', dispersion='D3BJ'), 'Дисперсионной'),
    (Calculation('PM6', task='Спектр UV-Vis (TD-DFT)', dispersion='', multiplicity=3), 'синглетного'),
    (Calculation('PM6', task='Энергия', dispersion='', extra='x'), 'ключевые'),
])
def test_what_is_not_written_for_sparrow_is_refused(calc, words):
    with pytest.raises(ValueError, match=words):
        sparrow_inputs.sparrow_script(WATER, calc)


def test_the_elements_of_a_dftb_set_and_the_fixed_atoms_only():
    salt = Molecule('NaCl', (Atom('Na', 0, 0, 0), Atom('Cl', 0, 0, 2.36)))
    with pytest.raises(ValueError, match='Cl, Na'):
        sparrow_inputs.sparrow_script(salt, Calculation('DFTB2 (mio)', task='Энергия', dispersion=''))
    assert sparrow_inputs.sparrow_script(salt, Calculation('PM6', task='Энергия', dispersion=''))  # NDDO: no set
    with pytest.raises(ValueError, match='атомы'):
        sparrow_inputs.sparrow_script(WATER, Calculation('PM6', task='Оптимизация', dispersion=''), (('B', (0, 1)),))


def test_the_progress_and_the_end_of_a_run():
    text = (DATA / 'water_pm6_optfreq.out').read_text(encoding='utf-8')
    cycles, energy = runner.progress('sparrow', text)
    assert cycles == 7 and energy == pytest.approx(-11.725746444376627, abs=1e-9)
    assert runner.finished_normally('sparrow', text, 0)
    assert not runner.finished_normally('sparrow', text.replace('@@AZIMUTH {"kind": "done"}', ''), 0)


@pytest.mark.skipif(os.name == 'nt', reason='no Sparrow for Windows')
def test_the_python_of_sparrow_is_found_and_run(tmp_path):
    prefix = tmp_path / 'sparrow'
    python = prefix / 'bin' / 'python'
    (prefix / 'lib' / 'python3.12' / 'site-packages' / 'scine_sparrow').mkdir(parents=True)
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\n')
    python.chmod(0o755)
    assert install_tools.sparrow_program(tmp_path.parent) is None  # .tools/sparrow is not there
    assert runner.check_program('sparrow', python) == python
    bare = tmp_path / 'other' / 'bin' / 'python'  # a Python without scine_sparrow is not Sparrow
    bare.parent.mkdir(parents=True)
    bare.write_text('#!/bin/sh\n')
    bare.chmod(0o755)
    with pytest.raises(ValueError, match='Sparrow'):
        runner.check_program('sparrow', bare)
    spec = runner.prepare('sparrow', python, WATER, Calculation('PM6', task='Энергия', dispersion=''), (),
                          tmp_path / 'jobs', __import__('datetime').datetime(2026, 12, 7, 12, 0))
    assert spec.command == (str(python), '-u', 'H2O_PM6.py') and spec.env['PYTHONNOUSERSITE'] == '1'


def test_the_installation_of_sparrow():
    root = Path('/x/Azimuth')
    argv = install_tools.command('/bin/mamba', root, ['sparrow'], windows=False, darwin=True)
    assert argv[1:5] == ['create', '-y', '-p', str(root / '.tools' / 'sparrow')]
    assert argv[-2:] == ['scine-sparrow', 'scine-sparrow-python']  # not «sparrow» of conda-forge (Apache Arrow)
    assert install_tools.places(root, ['sparrow']) == [root / '.tools' / 'sparrow']
    compile(install_tools.SPARROW_CHECK, 'check', 'exec')
