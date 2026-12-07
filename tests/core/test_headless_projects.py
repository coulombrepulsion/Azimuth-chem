"""Projects and reactions without the window (azimuth/headless_projects.py, 0.355.0).

Oracles: the projects made here (their molecules, roles and results as the window keeps them —
project_reaction.role_of, Project.current); ΔG° and lg K of reaction_constant.evaluate on the same outputs of ORCA
(tests/data/equilibrium) — the tool must give what «Константа равновесия…» gives; a fake xtb that prints the output of
xtb 6.6.1 of the test data, so a project is calculated and recorded.
"""

import os
from pathlib import Path
import sys

import pytest

from azimuth import headless, projects
from azimuth import headless_projects as hp
from azimuth import project_reaction as pr
from azimuth.core import Calculation, read_xyz
from modules.spectrum.analysis import reaction
from modules.spectrum.analysis import reaction_constant as rc

DATA = Path(__file__).parents[1] / 'data'
EQ = DATA / 'equilibrium'
WATER = read_xyz('3\nwater\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\n')
POSIX = pytest.mark.skipif(os.name == 'nt', reason='the fake program is a POSIX script')


def test_the_constant_from_outputs_is_that_of_the_window():
    found = hp.reaction('2 NO2 ⇌ N2O4', {'NO2': str(EQ / 'NO2.out'), 'N2O4': str(EQ / 'N2O4.out')}, standard='gas',
                        measured=0.82, reference=[0.02, 0.82], table=True)
    species = [reaction.read_species(str(EQ / f'{n}.out'), n) for n in ('NO2', 'N2O4')]
    expected = rc.evaluate(rc.parse('2 NO2 ⇌ N2O4'), species, standard='gas')
    assert found['lg_K'] == pytest.approx(expected.lg_k, abs=1e-3) and found['unit'] == 'атм^-1'
    assert found['delta_kcal_mol']['G'] == pytest.approx(expected.delta['G'] * rc.KCAL, abs=1e-3)
    assert found['lg_K_corrected'] == pytest.approx(expected.lg_k + 0.80, abs=1e-3)
    assert [r['T_K'] for r in found['table']] == list(rc.TEMPERATURES) and 'Опыт' in found['report']
    solution = hp.reaction('2 NO2 ⇌ N2O4', {'NO2': str(EQ / 'NO2.out'), 'N2O4': str(EQ / 'N2O4.out')})
    assert solution['standard'] == '1M' and solution['lg_K'] > found['lg_K']  # Δn = −1
    with pytest.raises(ValueError, match='no output for: N2O4'):
        hp.reaction('2 NO2 ⇌ N2O4', {'NO2': str(EQ / 'NO2.out')})
    with pytest.raises(ValueError, match='settings'):
        hp.reaction('2 NO2 ⇌ N2O4', {'NO2': str(EQ / 'NO2.out')}, build=True, jobs=headless.Jobs())


def test_a_project_its_molecules_roles_and_constant(tmp_path):
    project = projects.Project.create(tmp_path / 'Проекты' / 'NO2')
    ids = hp.add_molecules(project.path, [{'molecule': {'path': str(EQ / 'NO2.out')}, 'name': 'NO2'},
                                          {'molecule': {'smiles': '[O-][N+](=O)[N+]([O-])=O'}, 'name': 'N2O4'}],
                           {'task': 'Оптимизация + частоты', 'method': 'B3LYP', 'basis': 'def2-TZVP'})
    shown = hp.project(project.path)
    rows = {m['name']: m for m in shown['molecules']}
    assert rows['NO2']['multiplicity'] == 2 and rows['N2O4']['multiplicity'] == 1 and rows['NO2']['formula'] == 'NO2'
    assert hp.projects(tmp_path / 'Проекты')[0]['molecules'] == 2
    with pytest.raises(ValueError, match='not in the project: H2O'):
        hp.set_roles(project.path, equation='2 NO2 + H2O ⇌ N2O4')
    hp.set_roles(project.path, equation='2 NO2 ⇌ N2O4')
    roles = {e['name']: pr.role_of(e) for e in projects.Project.load(project.path).molecules}
    assert roles == {'NO2': ('reactant', 2), 'N2O4': ('product', 1)}
    hp.set_roles(project.path, roles={'N2O4': ['reactant', 1], ids[0]: 'product'})
    roles = {e['name']: pr.role_of(e) for e in projects.Project.load(project.path).molecules}
    assert roles == {'NO2': ('product', 1), 'N2O4': ('reactant', 1)}
    hp.set_roles(project.path, equation='2 NO2 ⇌ N2O4')
    # their results: the outputs of ORCA copied into the project, recorded as the window records them
    with projects.edit(project.path) as editing:
        for ident, name in zip(ids, ('NO2', 'N2O4')):
            folder = editing.root / 'calculations' / name
            folder.mkdir(parents=True)
            output = folder / f'{name}.out'
            output.write_bytes((EQ / f'{name}.out').read_bytes())
            molecule, calc = editing.read_structure(editing.entry(ident)['structure'])
            editing.record(ident, 'a-' + name, molecule, calc, 'orca', 'done', folder, output)
    shown = hp.project(project.path)
    assert all(m['result']['state'] == 'done' and m['result']['output'].endswith('.out') for m in shown['molecules'])
    found = hp.reaction(project=str(project.path.parent), standard='gas')
    assert found['equation'] == '2 NO2 ⇌ N2O4' and found['lg_K'] == pytest.approx(0.02, abs=0.01)
    again = hp.reaction('2 NO2 ⇌ N2O4', project=str(project.path), standard='gas')
    assert again['lg_K'] == found['lg_K']


def _fake_xtb(tmp_path):
    fake = tmp_path / 'bin' / 'xtb'
    fake.parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / 'printed.out').write_text((DATA / 'xtb' / 'dvb_sp' / 'dvb_sp.out').read_text(encoding='utf-8'),
                                          encoding='utf-8')
    fake.write_text(f'#!{sys.executable}\nimport sys, time\ntime.sleep(0.2)\n'
                    f'sys.stdout.write(open({str(tmp_path / "printed.out")!r}, encoding="utf-8").read())\n')
    fake.chmod(0o755)
    return fake


@POSIX
def test_a_project_calculated_by_one_protocol_is_recorded(tmp_path):
    fake = _fake_xtb(tmp_path)
    project = projects.Project.create(tmp_path / 'p')
    with projects.edit(project.path) as editing:
        first = editing.add(WATER, Calculation(), 'xtb', 'вода')['id']
        editing.add(WATER, Calculation(), 'xtb', 'вода 2')
    jobs = headless.Jobs()
    started = hp.run_project(jobs, project.path, 'xtb', {'task': 'Энергия'}, cores=1, configured={'xtb': str(fake)})
    assert started['molecules'] == ['вода', 'вода 2']
    done = jobs.wait(started['job'], 60)
    assert done['state'] == 'done' and 'after_errors' not in done
    shown = {m['name']: m for m in hp.project(project.path)['molecules']}
    recorded = shown['вода'].get('result') or shown['вода']['last_attempt']  # an energy of xtb: no geometry to adopt
    assert recorded['state'] == 'done' and '/calculations/' in recorded['output'] and shown['вода']['attempts'] == 1
    again = hp.run_project(jobs, project.path, 'xtb', {'task': 'Энергия'}, ids=[first], cores=1,
                           configured={'xtb': str(fake)})
    assert again['molecules'] == ['вода']
    jobs.wait(again['job'], 60)
    # the species without an output built and queued by one protocol
    built = hp.reaction('2 H2O ⇌ CH4', {}, build=True, program='xtb', settings={'task': 'Энергия'}, jobs=jobs,
                        configured={'xtb': str(fake)}, lookup=lambda name: None)
    assert {b['name'] for b in built['building']} == {'H2O', 'CH4'} and built['queue'] in jobs.jobs
    assert jobs.wait(built['queue'], 60)['state'] == 'done'
