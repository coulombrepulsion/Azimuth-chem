"""An equation typed as text → the molecules of the project with roles and coefficients (azimuth/reaction_input.py,
«Проект → Реакция из уравнения…», 0.351.0)."""

import pytest

from azimuth import projects
from azimuth import project_reaction as pr
from azimuth import reaction_input as ri
from azimuth.core import Calculation, read_xyz
from modules.spectrum.analysis.reaction_constant import parse
from tests.projects.test_projects import app, window  # noqa: F401 — shared isolated Qt fixtures
from tests.projects.test_project_navigation import empty, ions

WATER = read_xyz('3\nwater\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\n')
PUBCHEM = {'NO2': ('smiles', '[N](=O)=O'), 'N2O4': ('smiles', '[O-][N+](=O)[N+]([O-])=O')}


def lookup(name):
    return PUBCHEM.get(name)


def test_the_coefficients_become_whole_numbers():
    factor, terms = ri.whole(parse('H2 + 1/2 O2 ⇌ H2O'))
    assert factor == 2 and terms == [(2, 'H2', 'reactant'), (1, 'O2', 'reactant'), (2, 'H2O', 'product')]
    with pytest.raises(ValueError, match='больше'):
        ri.whole(parse('30 A ⇌ B'))


def test_the_charge_written_after_the_name():
    assert [ri.charge_of_name(n) for n in ('Sr2+', 'CH3COO-', 'H3O+', 'NO2', '2-butanol')] == [2, -1, 1, None, None]


def test_the_structures_from_the_library_a_smiles_and_pubchem():
    molecule, kind, charge, multiplicity = ri.structure('H2O', 'H2O', lookup)  # by formula in the library
    assert (kind, molecule.formula, charge, multiplicity) == ('library', 'H2O', 0, 1)
    molecule, kind, charge, multiplicity = ri.structure('CC(=O)[O-]', 'CH3COO-', lookup)
    assert (kind, molecule.formula, charge, multiplicity) == ('smiles', 'C2H3O2', -1, 1)
    molecule, kind, charge, multiplicity = ri.structure('NO2', 'NO2', lookup)  # a formula: PubChem before SMILES
    assert (kind, molecule.formula, charge, multiplicity, molecule.title) == ('pubchem', 'NO2', 0, 2, 'NO2')
    molecule, kind, charge, _ = ri.structure('[Sr+2]', 'Sr2+', lookup)
    assert (kind, molecule.formula, charge) == ('smiles', 'Sr', 2)
    with pytest.raises(ValueError, match='Не удалось построить'):
        ri.structure('XyZ', 'XyZ', lookup)


def test_the_rows_find_the_molecules_of_the_project(tmp_path):
    project = projects.Project.create(tmp_path / 'p')
    water = project.add(WATER, Calculation(), name='вода (опт.)')
    project.save()
    found, note = ri.rows(parse('2 NO2 + H2O ⇌ N2O4 + H2O2'), projects.Project.load(project.path))
    assert note == ''
    rows = {r.name: r for r in found}
    assert rows['H2O'].ident == water['id'] and rows['H2O'].kind == 'project'  # by the formula of its structure
    assert rows['NO2'].ident is None and rows['NO2'].coefficient == 2 and rows['N2O4'].role == 'product'
    with pytest.raises(ValueError, match='обеих сторонах'):
        ri.rows(parse('A + H2O ⇌ B + H2O'), project)
    found, note = ri.rows(parse('NO2 + NO2 ⇌ N2O4'), project)  # one name twice on a side: one row
    assert [(r.name, r.coefficient) for r in found] == [('NO2', 2), ('N2O4', 1)]
    _, note = ri.rows(parse('NO ⇌ 1/2 N2 + 1/2 O2'), project)
    assert 'умножены на 2' in note


def test_the_roles_of_the_reaction_replace_the_old_ones(tmp_path):
    project = projects.Project.create(tmp_path / 'p')
    a, b, c = (project.add(WATER, Calculation(), name=n)['id'] for n in 'ABC')
    project.save()
    pr.set_role(project.path, [a], 'reactant', 3)
    ri.assign(project.path, {b: ('reactant', 2), c: ('product', 1)})
    roles = {e['id']: pr.role_of(e) for e in projects.Project.load(project.path).molecules}
    assert roles[a][0] is None and roles[b] == ('reactant', 2) and roles[c] == ('product', 1)


def test_the_window_of_the_equation_fills_the_project(window, tmp_path):  # noqa: F811
    empty(window)
    window.opening_tool.open_path(ions(tmp_path))
    path = window.research_path()
    before = len(projects.Project.load(path).molecules)
    shown = window.project_reaction_input(lookup)
    try:
        assert shown.analyse('2 NO2 ⇌ XyZ') is not None and not shown.add.isEnabled()  # XyZ is not built
        assert '✗' in shown.table.item(1, 4).text()
        shown.table.item(1, 3).setText('[O-][N+](=O)[N+]([O-])=O')  # its SMILES written by hand: built again
        assert shown.add.isEnabled() and 'N2O4' in shown.table.item(1, 4).text()
        assert 'мультиплетность 2' in shown.table.item(0, 4).text()
        ids = shown.accept_rows()
    finally:
        shown.close()
    project = projects.Project.load(path)
    assert len(project.molecules) == before + 2
    roles = {e['name']: pr.role_of(e) for e in project.molecules if e['id'] in ids.values()}
    assert roles == {'NO2': ('reactant', 2), 'XyZ': ('product', 1)}
    entry = project.entry(ids['NO2'])
    _, calc = project.read_structure(entry['structure'])
    assert (calc.charge, calc.multiplicity) == (0, 2)
    assert window.project_batch_mode()
    assert sorted(e['id'] for e in projects.queueable(project) if e['id'] not in project.data['excluded']) == \
        sorted(ids.values())


def test_a_bare_metal_ion_becomes_its_aqua_complex():
    """0.352.0: the scheme of ligand exchange — the waters given up go to the other side, one net term of water."""
    assert ri.aqua(parse('Sr2+ + L ⇌ SrL2+')) == '[Sr(H2O)6]2+ + L ⇌ SrL2+ + 6 H2O'
    assert ri.aqua(parse('Cs+ + H2O + L ⇌ CsL+')) == '[Cs(H2O)6]+ + L ⇌ CsL+ + 5 H2O'
    assert ri.aqua(parse('Sr2+ + 2 L ⇌ SrL2 + 2 H2O'), 7) == '[Sr(H2O)7]2+ + 2 L ⇌ SrL2 + 9 H2O'
    with pytest.raises(ValueError, match='голого иона'):
        ri.aqua(parse('NH4+ + OH- ⇌ NH3 + H2O'))
    molecule, kind, charge, multiplicity = ri.structure('[Sr(H2O)6]2+', '[Sr(H2O)6]2+')
    assert (kind, molecule.formula, charge, multiplicity) == ('aqua', 'H12O6Sr', 2, 1)
    _, _, charge, multiplicity = ri.structure('[Cu(H2O)4]2+')
    assert (charge, multiplicity) == (2, 2)  # d9
    with pytest.raises(ValueError, match='4–7'):
        ri.structure('[Sr(H2O)8]2+')


def test_the_window_writes_the_aqua_complex(window, tmp_path):  # noqa: F811
    empty(window)
    window.opening_tool.open_path(ions(tmp_path))
    shown = window.project_reaction_input(lookup)
    try:
        shown.equation.setText('Sr2+ + 2 NO2 ⇌ Sr(NO2)2')
        assert shown.to_aqua() == '[Sr(H2O)6]2+ + 2 NO2 ⇌ Sr(NO2)2 + 6 H2O'
        assert shown.table.rowCount() == 4 and 'H12O6Sr' in shown.table.item(0, 4).text()
        shown.equation.setText('A ⇌ B')
        assert shown.to_aqua() is None and 'голого иона' in shown.note.text()
    finally:
        shown.close()
