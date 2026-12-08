"""The script of SIESTA Sextant writes, its run and its installation (modules/sextant/siesta_inputs.py, 0.367.0).

Oracles: the conda-forge build of SIESTA 5.4.2 (no DFT-D3: «Need to compile with DFTD3 support»; Write.HirshfeldPop —
the key that writes the Hirshfeld charges, «Write.Hirshfeld» writes none); the pseudopotentials of PseudoDojo NC SR PBE
v0.4.1 in psml (72 elements, H–Rn without Ce–Yb and At) of the commit 823b18f of github.com/PseudoDojo/ONCVPSP-PBE-SR;
no Windows build; the outputs of tests/data/siesta.
"""

import ast
import hashlib
import os
from pathlib import Path

import pytest

from azimuth.core import Atom, Calculation, Molecule, bases_for, methods_for
from modules.sextant import inputs, install_tools, runner, siesta_inputs

DATA = Path(__file__).parents[1] / 'data' / 'siesta'
WATER = Molecule('water', (Atom('O', 0.0, 0.0, 0.117), Atom('H', 0.0, 0.757, -0.469), Atom('H', 0.0, -0.757, -0.469)))


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_carries_the_settings_and_compiles():
    script = siesta_inputs.siesta_script(WATER, Calculation('PBE', 'SIESTA SZP', 'Оптимизация + частоты', dispersion='',
                                                            cores=3, opt_conv='tight', multiplicity=3), (('C', (2,)),))
    compile(script, 'job.py', 'exec')
    s = settings(script)
    assert (s['xc'], s['size'], s['cores'], s['fmax'], s['multiplicity']) == ('PBE', 'SZP', 3, 0.01, 3)
    assert s['optimize'] and s['frequencies'] and s['fixed'] == [2]
    assert s['masses'] == pytest.approx([15.99491461957, 1.00782503223, 1.00782503223])  # those of Spectrum
    assert methods_for('siesta') == ('PBE',) and set(bases_for('siesta')) == {'SIESTA SZP', 'SIESTA DZP'}
    assert inputs.tasks_for('siesta') == siesta_inputs.SIESTA_TASKS
    files = inputs.input_files('siesta', WATER, Calculation('PBE', 'SIESTA DZP', 'Энергия', dispersion=''))
    assert list(files) == ['H2O_PBE_SIESTA_DZP.py']


@pytest.mark.parametrize('calc, words', [
    (Calculation('B3LYP', 'SIESTA DZP', 'Энергия', dispersion=''), 'нет метода'),
    (Calculation('PBE', 'def2-SVP', 'Энергия', dispersion=''), 'нет базиса'),
    (Calculation('PBE', 'SIESTA DZP', 'Спектр UV-Vis (TD-DFT)', dispersion=''), 'задачу'),
    (Calculation('PBE', 'SIESTA DZP', 'Энергия', dispersion='D3BJ'), 'Дисперсионной'),
    (Calculation('PBE', 'SIESTA DZP', 'Энергия', dispersion='', solvent='water'), 'растворитель'),
    (Calculation('PBE', 'SIESTA DZP', 'Энергия', dispersion='', extra='x'), 'скрипт'),
])
def test_what_is_not_written_for_siesta_is_refused(calc, words):
    with pytest.raises(ValueError, match=words):
        siesta_inputs.siesta_script(WATER, calc)


def test_a_bond_is_not_fixed_and_an_element_without_a_pseudopotential():
    with pytest.raises(ValueError, match='только атомы'):
        siesta_inputs.siesta_script(WATER, Calculation('PBE', 'SIESTA DZP', 'Оптимизация', dispersion=''), (('B', (0, 1)),))
    europium = Molecule('EuO', (Atom('Eu', 0, 0, 0), Atom('O', 0, 0, 1.9)))
    with pytest.raises(ValueError, match='H–La, Lu–Po'):  # the elements of the pseudopotentials of PseudoDojo
        siesta_inputs.siesta_script(europium, Calculation('PBE', 'SIESTA DZP', 'Энергия', dispersion='', multiplicity=2))


def test_the_progress_and_the_end_of_a_run():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    cycles, energy = runner.progress('siesta', text)
    assert cycles == 3 and energy == pytest.approx(-17.67660455265922, abs=1e-6)
    assert runner.finished_normally('siesta', text, 0)


@pytest.mark.skipif(os.name == 'nt', reason='a POSIX prefix')
def test_the_python_of_siesta_is_found_and_run(tmp_path):
    prefix = install_tools.siesta_prefix(tmp_path)
    (prefix / 'bin').mkdir(parents=True)
    for name in ('python', 'siesta'):
        (prefix / 'bin' / name).write_text('#!/bin/sh\n')
        (prefix / 'bin' / name).chmod(0o755)
    python = prefix / 'bin' / 'python'
    assert install_tools.siesta_program(tmp_path) == python
    assert runner.check_program('siesta', python) == python
    spec = runner.prepare('siesta', python, WATER, Calculation('PBE', 'SIESTA DZP', 'Энергия', dispersion=''), (),
                          tmp_path / 'jobs', __import__('datetime').datetime(2026, 12, 8, 12, 0))
    assert spec.command == (str(python), '-u', 'H2O_PBE_SIESTA_DZP.py') and spec.env['PYTHONNOUSERSITE'] == '1'


def test_the_installation_and_the_pseudopotentials(tmp_path, monkeypatch):
    root = Path('/x/Azimuth')
    argv = install_tools.command('/bin/mamba', root, ['siesta'], windows=False, darwin=True)
    assert argv[4] == str(root / '.tools' / 'siesta') and argv[-3:] == ['siesta=*=nompi*', 'python', 'numpy']
    data = install_tools.siesta_pseudos()
    assert len(data['files']) == 72 and data['commit'].startswith('823b18f')
    assert set(data['files']) == siesta_inputs.ELEMENTS and {'H', 'C', 'O', 'Pt', 'Rn'} <= siesta_inputs.ELEMENTS
    assert 'Eu' not in siesta_inputs.ELEMENTS and all(len(sha) == 64 for _, sha in data['files'].values())
    asked = []

    def fake(url, sha256):  # the bytes whose digest is the one asked
        asked.append(url)
        return b'x' if sha256 == hashlib.sha256(b'x').hexdigest() else b''

    monkeypatch.setattr(install_tools, 'download', fake)
    url = install_tools.SIESTA_RAW.format(repository=data['repository'], commit=data['commit'], path=data['files']['O'][0])
    assert url == ('https://raw.githubusercontent.com/PseudoDojo/ONCVPSP-PBE-SR/'
                   '823b18f7701b6303e0e69114eaa645173f706600/O/O_std.psml')
