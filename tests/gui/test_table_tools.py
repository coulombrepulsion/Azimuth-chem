"""Sorting and filtering of the tables by their headers (azimuth/table_tools.py, 0.249.34): the rows are never moved
in the model — the code reads them by their numbers — only shown in another order or hidden."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidget, QTableWidgetItem

from azimuth import table_tools
from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def _table(rows):
    table = QTableWidget(len(rows), 2)
    table.setHorizontalHeaderLabels(['Имя', 'E'])
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            table.setItem(r, c, QTableWidgetItem(text))
    return table


def test_keys_and_conditions():
    assert table_tools.key('−3,5 Eh') == (0, -3.5, '') and table_tools.key('—')[0] == 2
    assert table_tools.key('Бензол') == (1, 0.0, 'бензол')
    assert table_tools.matches('12.5', '> 10') and not table_tools.matches('9', '>= 10')
    assert table_tools.matches('4', '2..5') and not table_tools.matches('абв', '< 3')
    assert table_tools.matches('Этанол', 'тан') and table_tools.matches('x', '')


def test_sorting_and_filtering_keep_the_rows_of_the_program(app):
    table = _table([('вода', '-76.4'), ('этанол', '-155,0'), ('метан', '—'), ('аммиак', '-56.5')])
    tools = table_tools.attach(table)
    assert tools is not None and table_tools.attach(table) is tools
    table.horizontalHeader().sectionClicked.emit(1)  # a click on «E»: ascending, the empty cell last
    assert tools.visible_rows() == [1, 0, 3, 2]
    assert table.item(0, 0).text() == 'вода'  # the model is as the program filled it
    table.horizontalHeader().sectionClicked.emit(1)  # again: descending
    assert tools.visible_rows() == [3, 0, 1, 2]
    table.horizontalHeader().sectionClicked.emit(1)  # the third time: the order of the program
    assert tools.visible_rows() == [0, 1, 2, 3] and not table.horizontalHeader().isSortIndicatorShown()
    tools.set_filter(1, '< -60')
    assert tools.visible_rows() == [0, 1] and table.horizontalHeaderItem(1).font().underline()
    assert 'Фильтр: < -60' in table.horizontalHeaderItem(1).toolTip()
    table.setRowHidden(0, True)  # hidden by the program itself — a reset does not show it
    tools.clear_filters()
    assert tools.visible_rows() == [1, 2, 3] and not table.horizontalHeaderItem(1).font().underline()
    tools.sort(0, Qt.SortOrder.AscendingOrder)
    table.setRowCount(0)  # the program fills the table anew: the sorting stays
    for name in ('б', 'в', 'а'):
        r = table.rowCount()
        table.insertRow(r)
        table.setItem(r, 0, QTableWidgetItem(name))
    app.processEvents()
    table.setRowHidden(0, False)
    assert tools.visible_rows() == [2, 0, 1]


def test_tables_that_sort_themselves_are_left(app):
    table = _table([('a', '1')])
    table.setSortingEnabled(True)
    assert table_tools.attach(table) is None
    other = _table([('a', '1')])
    other.setProperty('azimuthNoSort', True)
    assert table_tools.attach(other) is None
