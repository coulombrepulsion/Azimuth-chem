"""«Инструменты → Таблица соединений проекта…» (0.329.0): the molecules of a project opened from an SDF as rows, the
filter, the plot, opening a row; the search of RDKit where it is on the computer."""

import shutil
from pathlib import Path

import pytest

from azimuth.core import Molecule
from tests.projects.test_projects import app, window, source_queue  # noqa: F401 — shared isolated Qt fixtures

DATA = Path(__file__).resolve().parents[1] / 'data' / 'stereo' / 'cip_rdkit.sdf'


def test_the_table_of_a_series(window, tmp_path, monkeypatch):
    from modules.compass.chemistry import embed3d, series

    window.load_molecule(Molecule('', (), ()), record=False)
    window.dirty = False
    assert window.structure_tool.show_series() is None  # no project yet
    source = tmp_path / 'series.sdf'
    shutil.copy(DATA, source)
    window.opening_tool.open_path(source)
    assert window.chem_actions['series'].text() == 'Таблица соединений проекта…'
    box = window.structure_tool.show_series()
    assert box.table.rowCount() == 39 and box.count.text() == '39 из 39'
    headers = [box.table.horizontalHeaderItem(c).text() for c in range(box.table.columnCount())]
    assert headers[:3] == ['Название', 'Формула', 'M, г/моль'] and 'CIP_ATOMS' in headers
    box.filter.setText('M > 300 и формула ~ N')
    names = {box.table.item(r, 0).text() for r in range(box.table.rowCount())}
    assert 'quinine' in names and 'cholesterol' not in names  # C20H24N2O2, 324 g/mol; C27H46O
    assert all('N' in box.table.item(r, 1).text() for r in range(box.table.rowCount()))
    assert all(series.number(box.table.item(r, 2).text()) > 300 for r in range(box.table.rowCount()))
    box.filter.setText('M <')  # not understood: all the rows, the field red
    assert box.table.rowCount() == 39 and 'color' in box.filter.styleSheet()
    box.filter.setText('')
    assert box.x_axis.currentData() == series.MASS and box.plot.points
    box.table.sortItems(2)  # by mass, as numbers
    masses = [series.number(box.table.item(r, 2).text()) for r in range(box.table.rowCount())]
    assert masses == sorted(masses)
    assert box.surface() == [] and series.SASA in box.order  # the area open to the solvent
    box.filter.setText('SASA < 400')
    assert 0 < box.table.rowCount() < 39
    box.filter.setText('')
    row = box.open_row(0)
    assert window.molecule.formula == row.molecule.formula
    python = embed3d.find_python(None)
    if python is not None:
        monkeypatch.setattr(window.opening_tool, 'rdkit_python', lambda: python)
        box.pattern.setText('c1ccccc1')
        found = box.search()
        assert found and series.MATCHES in box.order and series.LOGP in box.order
        assert box.filter.text() == 'Подструктура > 0' and 0 < box.table.rowCount() < 39
        hit = next(r for r in range(box.table.rowCount()) if box.table.item(r, 0).text() == 'ibuprofen')
        box.open_row(hit)
        assert len(window.viewer.selected) == 6  # the benzene ring of ibuprofen selected
    box.close()
