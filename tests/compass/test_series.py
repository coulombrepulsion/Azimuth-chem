"""The table of a series (series.py): the rows of a project, the filter, CSV; the search of RDKit (descriptors.search)
where RDKit is on the computer."""

from pathlib import Path

import pytest

from azimuth.core import Atom, Calculation, Molecule
from azimuth.projects import Project
from modules.compass.chemistry import descriptors, embed3d, series
from modules.compass.chemistry.formats import read_sdf_records

DATA = Path(__file__).resolve().parents[1] / 'data' / 'stereo' / 'cip_rdkit.sdf'
WATER = Molecule('вода', (Atom('O', 0, 0, 0.117), Atom('H', 0, 0.757, -0.469), Atom('H', 0, -0.757, -0.469)))
PEROXIDE = Molecule('пероксид', (Atom('O', 0, 0.7, 0), Atom('O', 0, -0.7, 0), Atom('H', 0.9, 0.9, 0),
                                 Atom('H', -0.9, -0.9, 0)))


def project_of(tmp_path):
    project = Project.create(tmp_path / 'p')
    for k, (molecule, energy) in enumerate(((WATER, -76.4), (WATER, -76.39), (PEROXIDE, None))):
        entry = project.add(molecule, Calculation(), name=f'{molecule.title} {k + 1}')
        entry['props'] = {'pKa': f'{15.7 + k:.1f}', 'source': 'test'}
        if energy is not None:
            attempt = {'id': f'a{k}', 'state': 'done', 'energy': energy, 'input': project.structure(molecule,
                                                                                                    Calculation())}
            entry['attempts'].append(attempt)
            entry['current'] = attempt['id']
    project.save()
    return Project.view(project.path)


def test_rows_columns_and_energies(tmp_path):
    rows = series.rows(project_of(tmp_path))
    assert [r.name for r in rows] == ['вода 1', 'вода 2', 'пероксид 3']
    first, second, third = rows
    assert first.values[series.FORMULA] == 'H2O' and first.values[series.MASS] == pytest.approx(18.015, abs=0.01)
    assert first.values[series.DELTA] == 0.0 and second.values[series.DELTA] == pytest.approx(6.28, abs=0.01)
    assert series.DELTA not in third.values  # no result
    columns = series.columns(rows)
    assert columns[:3] == [series.NAME, series.FORMULA, series.MASS] and 'pKa' in columns and 'source' in columns
    assert columns.index(series.ENERGY) < columns.index('pKa')


@pytest.mark.parametrize('rule,names', [
    ('', ['вода 1', 'вода 2', 'пероксид 3']),
    ('M < 20', ['вода 1', 'вода 2']),
    ('формула = H2O2', ['пероксид 3']),
    ('pKa >= 16,7 и M > 20', ['пероксид 3']),
    ('ΔE < 1', ['вода 1']),  # a row without ΔE does not pass
    ('название ~ вод; pka ≠ 15.7', ['вода 2']),
])
def test_filter(tmp_path, rule, names):
    rows = series.rows(project_of(tmp_path))
    assert [r.name for r in series.select(rows, rule)] == names


@pytest.mark.parametrize('rule', ['M <', 'нет такого < 3', 'logP 3'])
def test_filter_not_understood(tmp_path, rule):
    with pytest.raises(ValueError):
        series.select(series.rows(project_of(tmp_path)), rule)


def test_csv(tmp_path):
    rows = series.rows(project_of(tmp_path))
    text = series.csv_text(rows, series.columns(rows))
    lines = text.splitlines()
    assert lines[0].startswith('Название,Формула,"M, г/моль"') and len(lines) == 4
    assert lines[3].startswith('пероксид 3,H2O2,34.01')


def test_search_of_rdkit_where_it_is():
    python = embed3d.find_python(None)
    if python is None:
        pytest.skip('no Python with RDKit on this computer')
    text = DATA.read_text(encoding='utf-8')
    molecules = read_sdf_records(text)
    names = [m.title for m in molecules]
    reference = names.index('ibuprofen')
    found = descriptors.search(python, molecules, smarts='c1ccccc1', reference=reference)
    assert all(isinstance(f, dict) for f in found)
    hits = {n for n, f in zip(names, found) if f['matches']}
    assert {'ibuprofen', 'naproxen', 'stilbene', 'ephedrine'} <= hits and 'cholesterol' not in hits
    similarity = {n: f['similarity'] for n, f in zip(names, found)}
    assert similarity['ibuprofen'] == pytest.approx(1.0)
    assert similarity['naproxen'] > similarity['cholesterol']
    assert found[reference]['smiles'] and found[reference]['descriptors'].weight == pytest.approx(206.28, abs=0.05)
    rows = [series.Row(str(k), n, m) for k, (n, m) in enumerate(zip(names, molecules))]
    series.add_search(rows, found)
    assert rows[reference].values[series.SIMILARITY] == 1.0 and rows[reference].values[series.MATCHES] == 1
    with pytest.raises(ValueError, match='образец'):
        descriptors.search(python, molecules[:2], smarts='c1ccc(')
