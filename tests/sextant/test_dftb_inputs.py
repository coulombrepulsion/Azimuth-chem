"""The job of DFTB+ Sextant writes, its run and its installation (modules/sextant/dftb_inputs.py, 0.360.0).

Oracles: the README of the parameter set 3ob-3-1 (the Hubbard derivatives, the maximal angular momenta, ζ = 4.00 and
D3(BJ) a1 = 0.746, a2 = 4.191, s8 = 3.209); the input syntax of DFTB+ (one assignment per line — DFTB+ 25.1 refuses
«O = "p"  H = "s"» on one line with «Superfluous data found»); the outputs of these scripts run by DFTB+ 25.1
(tests/data/dftbplus) give the progress and the normal end; the SHA-256 of the archives of dftbparams (taken
2026-12-07).
"""

import io
import os
import tarfile
from pathlib import Path

import pytest

from azimuth.core import Atom, Calculation, Molecule, auto_title, bases_for, methods_for
from modules.sextant import dftb_inputs, inputs, install_tools, runner

DATA = Path(__file__).parents[1] / 'data' / 'dftbplus'
WATER = Molecule('water', (Atom('O', 0.0, 0.0, 0.117), Atom('H', 0.0, 0.757, -0.469), Atom('H', 0.0, -0.757, -0.469)))
NACL = Molecule('NaCl', (Atom('Na', 0, 0, 0), Atom('Cl', 0, 0, 2.36)))


def test_the_job_of_dftb3_carries_the_parameters_of_3ob():
    script = dftb_inputs.dftb_script(WATER, Calculation('DFTB3 (3ob)', task='Оптимизация + частоты',
                                                        dispersion='D3BJ', cores=3, opt_conv='tight'))
    assert script.startswith('#!/bin/sh') and 'export OMP_NUM_THREADS=3' in script
    for line in ('    O = "p"', '    H = "s"', '  ThirdOrderFull = Yes', '    O = -0.1575', '    H = -0.1857',
                 '    Exponent = 4.00', '      a1 = 0.746', '      a2 = 4.191', '    s8 = 3.209', '    GradElem = 1e-05',
                 '    Prefix = "$SKDIR/3ob/"', 'Driver = SecondDerivatives {', '  <<< "geo_end.gen"', 'run opt', 'run freq'):
        assert line in script.splitlines(), line
    assert script.count('cat > dftb_in.hsd <<HSD') == 2 and script.rstrip().endswith('mark \'{"kind": "done"}\'')
    mio = dftb_inputs.dftb_script(WATER, Calculation('DFTB2 (mio)', task='Энергия', dispersion=''))
    assert 'ThirdOrderFull' not in mio and 'HCorrection' not in mio and '$SKDIR/mio/' in mio and 'run energy' in mio
    alone = dftb_inputs.dftb_script(WATER, Calculation('DFTB3 (3ob)', task='Частоты и термохимия', dispersion=''))
    assert alone.index('run energy') < alone.index('run freq')  # the energy at the geometry first
    salt = dftb_inputs.dftb_script(NACL, Calculation('DFTB3 (3ob)', task='Энергия', dispersion='', charge=0))
    assert '    Na = -0.0454' in salt and '    Cl = "d"' in salt


def test_fixed_atoms_and_the_names():
    script = dftb_inputs.dftb_script(WATER, Calculation('DFTB3 (3ob)', task='Оптимизация', dispersion=''),
                                     (('C', (0,)),))
    assert '  MovedAtoms = 2 3' in script.splitlines()
    assert 'MovedAtoms' not in dftb_inputs.dftb_script(WATER, Calculation('DFTB3 (3ob)', task='Оптимизация',
                                                                          dispersion=''))
    assert methods_for('dftbplus') == ('DFTB3 (3ob)', 'DFTB2 (mio)') and bases_for('dftbplus') == ()
    assert auto_title(WATER, Calculation('DFTB3 (3ob)', dispersion=''), 'dftbplus') == 'H2O_DFTB3 (3ob)'
    files = inputs.input_files('dftbplus', WATER, Calculation('DFTB3 (3ob)', task='Энергия', dispersion=''))
    assert list(files) == ['H2O_DFTB3_3ob.sh'] and 'dftbplus' in inputs.KINDS
    assert inputs.tasks_for('dftbplus') == dftb_inputs.DFTB_TASKS


@pytest.mark.parametrize('molecule, calc, words', [
    (WATER, Calculation('B3LYP', task='Энергия'), 'DFTB3'),
    (WATER, Calculation('DFTB3 (3ob)', task='Спектр UV-Vis (TD-DFT)', dispersion=''), 'задачу'),
    (Molecule('SiH4', (Atom('Si', 0, 0, 0), Atom('H', 0.85, 0.85, 0.85), Atom('H', -0.85, -0.85, 0.85),
                                Atom('H', -0.85, 0.85, -0.85), Atom('H', 0.85, -0.85, -0.85))), Calculation('DFTB3 (3ob)', task='Энергия',
                                                                                  dispersion=''), 'Si'),
    (NACL, Calculation('DFTB2 (mio)', task='Энергия', dispersion=''), 'Cl, Na'),
    (WATER, Calculation('DFTB3 (3ob)', task='Энергия', dispersion='', multiplicity=3), 'синглеты'),
    (WATER, Calculation('DFTB3 (3ob)', task='Энергия', dispersion='', solvent='water'), 'растворитель'),
    (WATER, Calculation('DFTB3 (3ob)', task='Энергия', dispersion='D4'), 'D3'),
    (WATER, Calculation('DFTB3 (3ob)', task='Энергия', dispersion='', extra='x'), 'ключевые'),
])
def test_what_is_not_written_for_dftb_is_refused(molecule, calc, words):
    with pytest.raises(ValueError, match=words):
        dftb_inputs.dftb_script(molecule, calc)


def test_a_bond_constraint_is_refused_in_an_optimization_only():
    with pytest.raises(ValueError, match='атомы'):
        dftb_inputs.dftb_script(WATER, Calculation('DFTB3 (3ob)', task='Оптимизация', dispersion=''), (('B', (0, 1)),))
    assert dftb_inputs.dftb_script(WATER, Calculation('DFTB3 (3ob)', task='Энергия', dispersion=''), (('B', (0, 1)),))


def test_the_progress_and_the_end_of_a_run():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    cycles, energy = runner.progress('dftbplus', text)
    assert cycles == 16 and energy == pytest.approx(-4.071813395, abs=1e-9)  # the displaced points are not cycles
    assert runner.finished_normally('dftbplus', text, 0)
    failed = (DATA / 'water_no_sets.out').read_text(encoding='utf-8')
    assert not runner.finished_normally('dftbplus', failed, 1)


def _program(tmp_path, with_sets=True):
    prefix = tmp_path / 'dftbplus'
    program = prefix / 'bin' / 'dftb+'
    program.parent.mkdir(parents=True)
    program.write_text('#!/bin/sh\n')
    program.chmod(0o755)
    if with_sets:
        (prefix / 'share' / 'slakos' / 'mio').mkdir(parents=True)
        (prefix / 'share' / 'slakos' / 'mio' / 'H-H.skf').write_text('')
    return program


@pytest.mark.skipif(os.name == 'nt', reason='no DFTB+ for Windows')
def test_the_run_takes_the_program_and_its_sets(tmp_path, monkeypatch):
    program = _program(tmp_path)
    monkeypatch.setattr(install_tools, 'tool_roots', lambda: [tmp_path / 'nowhere'])
    assert runner.check_program('dftbplus', program) == program
    spec = runner.prepare('dftbplus', program, WATER, Calculation('DFTB3 (3ob)', task='Энергия', dispersion='', cores=2),
                          (), tmp_path / 'jobs', __import__('datetime').datetime(2026, 12, 7, 12, 0))
    assert spec.command == ('/bin/sh', 'H2O_DFTB3_3ob.sh') and spec.output.name == 'H2O_DFTB3_3ob.out'
    assert spec.env['DFTB'] == str(program) and spec.env['SKDIR'] == str(program.parent.parent / 'share' / 'slakos')
    bare = _program(tmp_path / 'other', with_sets=False)
    with pytest.raises(ValueError, match='наборов параметров'):
        runner.check_program('dftbplus', bare)


def test_the_installation_of_dftb(tmp_path):
    root = Path('/x/Azimuth')
    argv = install_tools.command('/bin/mamba', root, ['dftbplus'], windows=False, darwin=True)
    assert argv[1:5] == ['create', '-y', '-p', str(root / '.tools' / 'dftbplus')] and argv[-1] == 'dftbplus=*=nompi_*'
    assert install_tools.places(root, ['dftbplus']) == [root / '.tools' / 'dftbplus']
    assert set(install_tools.DFTB_SETS) == {'3ob', 'mio'}
    # the parameter files of an archive of GitHub — only plain .skf of skfiles/, README and LICENSE, by their names
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:gz') as tar:
        for name, data in (('mio-1.1.0/skfiles/H-H.skf', b'skf'), ('mio-1.1.0/README', b'cite'),
                           ('mio-1.1.0/extras/x.skf', b'no'), ('mio-1.1.0/skfiles/../../evil.skf', b'no')):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    assert install_tools.unpack_sets(buffer.getvalue(), 'mio-1.1.0', tmp_path / 'mio') == 1
    assert sorted(p.name for p in (tmp_path / 'mio').iterdir()) == ['H-H.skf', 'README']
    assert not (tmp_path / 'evil.skf').exists()


def test_a_download_with_another_checksum_is_refused(monkeypatch):
    import hashlib
    import urllib.request

    class Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(urllib.request, 'urlopen', lambda url, timeout=0: Response(b'sets'))
    assert install_tools.download('https://x/sets.tar.gz', hashlib.sha256(b'sets').hexdigest()) == b'sets'
    with pytest.raises(ValueError, match='checksum'):
        install_tools.download('https://x/sets.tar.gz', '0' * 64)
