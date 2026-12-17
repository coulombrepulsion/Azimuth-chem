"""QTAIM of ORCA outputs for the MCP tool azimuth_qtaim (azimuth/headless_qtaim.py, headless.Jobs.start_qtaim).

Oracles: CsF B3LYP/def2-SVP of ORCA 6.0.1 (tests/data/multiwfn/csf_ecp), its Molden file made by orca_2mkl
(«[Pseudo] Cs 1 9» — 46 core electrons of def2-ECP), the topology Multiwfn 2026.7.15 found in it with the core
density of its EDF library («Cs( 1) Core electrons: 46»): 2 nuclei — the maximum on Cs too —, 1 bond critical point
Cs–F, n − b = 1; ρ = 0.0561, ∇²ρ = +0.266 a.u. as its CPprop.txt prints them. The charge 0 is that printed by ORCA.
"""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from azimuth import headless, headless_qtaim
from modules.sextant import runner
from modules.spectrum.wavefunction import multiwfn

DATA = Path(__file__).resolve().parents[1] / 'data' / 'multiwfn' / 'csf_ecp'
NAME = 'CsF_B3LYP_def2-SVP'
STDOUT = (DATA / 'topology_2026.7.15.txt').read_text(encoding='utf-8')
BASINS = (DATA / 'basins_lidi_2026.7.15.txt').read_text(encoding='utf-8')


def recorded_basins(calls=None):
    """multiwfn_populations.run_aim_bonds on the recorded output of Multiwfn for CsF (17 → … → 7 → 4)."""
    from modules.spectrum.analysis import delocalization
    from modules.spectrum.wavefunction import multiwfn_populations as mp

    def basins(program, path, nuclear, cores, step):
        if calls is not None:
            calls.append((tuple(nuclear), cores))
        results, _ = mp.parse_basins(BASINS, len(nuclear))
        lidi = delocalization.parse_aim_lidi(BASINS)
        charges = tuple(float(v) for v in np.asarray(nuclear, float) + mp.core_electrons(BASINS, len(nuclear)) - results[0])
        return charges, lidi['di'], lidi['li'], BASINS
    return basins


def recorded(text=STDOUT, calls=None):
    def measure(program, path, cores, step):
        if calls is not None:
            calls.append((Path(path).suffixes[-1], cores))
        return multiwfn.parse_cps((DATA / 'CPprop_2026.7.15.txt').read_text(encoding='utf-8')), text, '2026.7.15', []
    return measure


def copied(tmp_path, molden=True):
    folder = tmp_path / 'calc'
    folder.mkdir()
    shutil.copy(DATA / f'{NAME}.out', folder)
    if molden:
        shutil.copy(DATA / f'{NAME}.molden.input', folder)
    return folder / f'{NAME}.out'


def test_the_names_and_the_charge():
    assert headless_qtaim.base_of('/a/complex_t.out') == Path('/a/complex_t')
    assert headless_qtaim.charge_of((DATA / f'{NAME}.out').read_text(encoding='utf-8')) == 0
    assert headless_qtaim.charge_of('Total Charge           Charge          ....    2\n') == 2
    molden = (DATA / f'{NAME}.molden.input').read_text(encoding='utf-8')
    assert headless_qtaim.ecp_atoms(molden) == [(1, 'Cs')]  # F has all its electrons
    assert headless_qtaim.ecp_atoms('[Atoms] AU\nO 1 8 0 0 0\nH 2 1 0 0 1.8\n') == []
    assert headless_qtaim.ecp_atoms('[Atoms] AU\nSr 1 10 0 0 0\n') == [(1, 'Sr')]  # the valence in [Atoms]
    assert headless_qtaim.edf_loaded(STDOUT) and not headless_qtaim.edf_loaded('Loaded input.molden successfully!')


def test_csf_with_the_core_of_caesium(tmp_path):
    output = copied(tmp_path)
    calls, lines, aim = [], [], []
    value = headless_qtaim.run([output], tmp_path / 'tables', 7, program='Multiwfn', log=lines.append,
                               measure=recorded(calls=calls), basins=recorded_basins(aim))
    assert calls == [('.input', 7)]  # one file, on 7 cores
    molecule = value['molecules'][0]
    assert molecule['ecp_atoms'] == ['Cs1'] and molecule['edf'] is True and not molecule['error']
    rows = value['tables']['summary']['rows']
    assert rows[0][:6] == [NAME, 2, 1, 0, 0, 1]  # the maximum on Cs: its core is there
    assert 'EDF' not in rows[0][-1]
    bonds = value['tables']['bonds']['rows']
    assert [(r[1], r[2]) for r in bonds] == [('b1', 'Cs1–F2')]
    # F⁻: a monoatomic ion, an anion by its AIM charge; |V|/G 1.02; DI of the AIM basins 0.551 (Multiwfn 17 → 4)
    assert bonds[0][3] == 'ионная Cs1–F2 (анион; частично ковалентная; DI 0.55)' and bonds[0][-1] == '0.551'
    assert aim == [((9.0, 9.0), 7)]  # the charges of the valence ([Pseudo] of orca_2mkl): 46 core electrons by EDF
    assert value['molecules'][0]['aim_charges'] == [0.8461, -0.8455]
    assert value['tables']['summary']['rows'][0][-2] == 'Cs1 +0.846'
    weak = value['tables']['contacts']
    row = weak['rows'][0]
    assert row[weak['header'].index('q(M), e')] == '+0.846' and row[weak['header'].index('Лиганд')] == 'анион'
    # 0.385.0: the donor atom named by itself, with its own AIM charge (F⁻: −0.8455 e, the second of aim_charges)
    assert row[weak['header'].index('Донорный атом')] == 'галогенид'
    assert row[weak['header'].index('q(донора), e')] in ('-0.845', '-0.846')
    # the tables of several jobs in one CSV: this folder twice (as two jobs) and one without a result
    import csv

    shutil.copytree(tmp_path / 'tables', tmp_path / 'more' / 'second')
    (tmp_path / 'empty').mkdir()
    found = headless_qtaim.collect([tmp_path / 'tables', tmp_path / 'more', tmp_path / 'empty'], tmp_path / 'all.csv')
    assert found['rows'] == 2 and found['missing'] == [str(tmp_path / 'empty')] and not found['skipped']
    assert found['sources'] == {str(tmp_path / 'tables'): 1, str(tmp_path / 'more' / 'second'): 1}
    text = (tmp_path / 'all.csv').read_text(encoding='utf-8-sig')
    gathered = list(csv.reader(text.splitlines(), delimiter=';' if ';' in text.splitlines()[0] else ','))
    assert gathered[0][0] == 'Папка' and gathered[0][1:] == ['Молекула'] + weak['header'][1:] and len(gathered) == 3
    assert gathered[1][0] == str(tmp_path / 'tables') and 'галогенид' in gathered[1] and gathered[2][0].endswith('second')
    assert headless_qtaim.collect([tmp_path / 'tables'], tmp_path / 'b.csv', table='bonds')['rows'] == len(bonds)
    with pytest.raises(ValueError, match='no table'):
        headless_qtaim.collect([tmp_path / 'empty'])
    with pytest.raises(ValueError, match='table'):
        headless_qtaim.collect([tmp_path / 'tables'], table='x')
    assert float(bonds[0][4]) == 0.056103 and float(bonds[0][5]) == 0.265989
    for name in ('summary', 'bonds', 'contacts'):
        assert (tmp_path / 'tables' / f'qtaim_{name}.csv').is_file()
    saved = json.loads((tmp_path / 'tables' / headless_qtaim.RESULT).read_text(encoding='utf-8'))
    assert saved['tables']['bonds']['rows'] == bonds
    assert lines[0] == f'[1/1] {NAME}.out' and lines[1].startswith('  заряды AIM')
    assert lines[2].startswith('  ✓ точек: 3') and 'ECP: Cs1, EDF: да' in lines[2]


def test_without_the_core_it_is_said(tmp_path):
    output = copied(tmp_path)
    plain = '\n'.join(line for line in STDOUT.splitlines() if 'EDF' not in line and 'Core electrons' not in line)
    value = headless_qtaim.run([output], tmp_path / 'tables', 7, program='Multiwfn', metals=False, log=lambda line: None,
                               measure=recorded(plain))
    assert value['molecules'][0]['edf'] is False
    assert 'EDF не загружена' in value['tables']['summary']['rows'][0][-1]


def test_the_molden_file_made_from_the_gbw(tmp_path, monkeypatch):
    output = copied(tmp_path, molden=False)
    (output.with_suffix('.gbw')).write_bytes(b'gbw')
    made = []

    def orca_2mkl(gbw, configured=None, timeout=120):
        made.append((Path(gbw).name, configured))
        target = Path(gbw).with_name(Path(gbw).stem + '.molden.input')
        shutil.copy(DATA / f'{NAME}.molden.input', target)
        return target

    monkeypatch.setattr(runner, 'molden_from_gbw', orca_2mkl)
    value = headless_qtaim.run([output], tmp_path / 'tables', 7, orca='/opt/orca/orca', program='Multiwfn', metals=False,
                               log=lambda line: None, measure=recorded())
    assert made == [(f'{NAME}.gbw', '/opt/orca/orca')]
    assert value['molecules'][0]['molden'].endswith(f'{NAME}.molden.input')
    headless_qtaim.run([output], tmp_path / 'again', 7, program='Multiwfn', metals=False, log=lambda line: None,
                       measure=recorded())
    assert len(made) == 1  # it is there now: not made again


def test_what_cannot_be_done(tmp_path, monkeypatch):
    def no_gbw(gbw, configured=None, timeout=120):
        raise ValueError('нет файла ' + Path(gbw).name)

    monkeypatch.setattr(runner, 'molden_from_gbw', no_gbw)
    output = copied(tmp_path, molden=False)
    value = headless_qtaim.run([output, tmp_path / 'none.out'], tmp_path / 'tables', program='Multiwfn', metals=False,
                               log=lambda line: None, measure=recorded())
    assert [m['error'] for m in value['molecules']] == [f'нет файла {NAME}.gbw', 'нет такого файла']
    assert value['tables']['summary']['rows'][0][0] == NAME
    with pytest.raises(ValueError, match='Multiwfn'):
        headless_qtaim.run([output], tmp_path / 'x', program=None)


def test_the_job(tmp_path):
    jobs = headless.Jobs()
    with pytest.raises(ValueError, match='no such file'):
        jobs.start_qtaim([str(tmp_path / 'none.out')], str(tmp_path / 'out'))
    with pytest.raises(ValueError, match='out_folder'):
        jobs.start_qtaim([str(copied(tmp_path))], '')
    import importlib.util

    spec = importlib.util.spec_from_file_location('azimuth_mcp_tools', Path(headless.__file__).parents[1] / 'tools'
                                                  / 'azimuth_mcp.py')
    azimuth_mcp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(azimuth_mcp)
    tool = next(t for t in azimuth_mcp.TOOLS if t['name'] == 'azimuth_qtaim')
    assert tool['inputSchema']['required'] == ['paths', 'out_folder']
    assert tool['inputSchema']['properties']['cores']['default'] == 7


def test_the_state_of_the_job(tmp_path):
    class Done:
        def __init__(self, code):
            self.code = code

        def poll(self):
            return self.code

    log = tmp_path / 'q.log'
    log.write_text('[1/2] a.out\n  заряды AIM…\n  ✓ точек: 5\n[2/2] b.out\n  заряды AIM…\n', encoding='utf-8')
    jobs = headless.Jobs()
    jobs.jobs['q1'] = {'kind': 'qtaim', 'process': Done(None), 'log': log, 'out': tmp_path / 'out',
                       'paths': ['a.out', 'b.out'], 'started': 0}
    state = jobs.status('q1')
    assert state['state'] == 'running' and state['progress'] == '1/2' and 'result' not in state
    (tmp_path / 'out').mkdir()
    (tmp_path / 'out' / headless_qtaim.RESULT).write_text('{"files": {}}', encoding='utf-8')
    jobs.jobs['q1']['process'] = Done(0)
    state = jobs.status('q1')
    assert state['state'] == 'done' and state['result'] == {'files': {}}


def test_the_valence_under_an_ecp_and_the_di_of_the_basins():
    from modules.spectrum.analysis import delocalization
    from modules.spectrum.readers.orbital_files import read_orbitals

    # [Pseudo] «Cs 1 9» of orca_2mkl: the charge of the nucleus in the file is that of the valence (Z 55 − 46)
    orbitals = read_orbitals((DATA / f'{NAME}.molden.input').read_text(encoding='utf-8'))
    assert orbitals.charges == (9, 9) and [a.symbol for a in orbitals.molecule.atoms] == ['Cs', 'F']
    lidi = delocalization.parse_aim_lidi(BASINS)
    assert lidi['di'][0, 1] == pytest.approx(0.55122875) and list(lidi['li']) == [7.87857, 9.56903]
    assert lidi['li'].sum() + lidi['di'][0, 1] == pytest.approx(18.0, abs=5e-3)  # the 18 electrons of the valence (integration ±0.002)
    assert delocalization.parse_aim_lidi('no matrix') is None
