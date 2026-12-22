"""Columns of every table the user can size (azimuth/table_columns.py, 0.365.0).

Oracle: the owner's request — «регулирование размеров столбцов по всем таблицам»; Qt lets the user drag only an
Interactive section; a Fixed column (the «№» of the molecules of a project) stays fixed on purpose.
"""

from PySide6.QtWidgets import QApplication, QHeaderView, QTableWidget, QTableWidgetItem

import pytest

from azimuth import table_columns


@pytest.fixture(autouse=True)
def app():
    """A QApplication even when this file runs alone (0.368.0: it aborted on the first QTableWidget then)."""
    return QApplication.instance() or QApplication([])


def _table(modes):
    table = QTableWidget(3, len(modes))
    table.setHorizontalHeaderLabels([f'column {k}' for k in range(len(modes))])
    for row in range(3):
        for column in range(len(modes)):
            table.setItem(row, column, QTableWidgetItem('x' * (4 + 3 * column)))
    for column, mode in enumerate(modes):
        table.horizontalHeader().setSectionResizeMode(column, mode)
    table.resize(600, 200)
    return table


def test_a_shown_table_gets_columns_the_user_can_size():
    table_columns.install(QApplication.instance())
    M = QHeaderView.ResizeMode
    table = _table([M.Fixed, M.ResizeToContents, M.Stretch])
    table.show()
    QApplication.processEvents()
    header = table.horizontalHeader()
    assert [header.sectionResizeMode(c) for c in range(3)] == [M.Fixed, M.Interactive, M.Interactive]
    assert header.sectionSize(1) > 20 and sum(header.sectionSize(c) for c in range(3)) == table.viewport().width()
    width = header.sectionSize(1)
    for row in range(3):  # new longer content fits the column again while the user has not sized it
        table.setItem(row, 1, QTableWidgetItem('y' * 60))
    QApplication.processEvents()
    QApplication.processEvents()
    assert header.sectionSize(1) > width
    table.close()


def test_a_table_its_code_stretches_again_is_sizeable_again_and_an_interactive_one_is_left():
    table_columns.install(QApplication.instance())
    M = QHeaderView.ResizeMode
    table = _table([M.Stretch, M.Stretch])
    table.show()
    QApplication.processEvents()
    header = table.horizontalHeader()
    header.setSectionResizeMode(0, M.Stretch)  # a refill by its code
    table.hide()
    table.show()
    QApplication.processEvents()
    assert header.sectionResizeMode(0) == M.Interactive
    plain = _table([M.Interactive, M.Interactive])
    plain.show()
    QApplication.processEvents()
    assert plain.horizontalHeader().property(table_columns.ADOPTED) is None
    table.close()
    plain.close()


def test_the_widths_are_kept_by_their_key():
    M = QHeaderView.ResizeMode
    one, two = _table([M.ResizeToContents, M.Stretch]), _table([M.ResizeToContents, M.Stretch])
    assert table_columns.key(one.horizontalHeader()) == table_columns.key(two.horizontalHeader())
    three = _table([M.ResizeToContents, M.Stretch, M.Stretch])
    assert table_columns.key(three.horizontalHeader()) != table_columns.key(one.horizontalHeader())


def _sum(header):
    return sum(header.sectionSize(c) for c in range(header.count()))


def test_the_columns_are_as_wide_as_the_panel_never_wider_never_narrower():
    # 0.368.0, the owner: «чтоб таблицы не уходили по ширине за границы панели при смещении столбцов … Чтоб таблица
    # не могла быть уже панели, но и шире тоже»
    table_columns.install(QApplication.instance())
    M = QHeaderView.ResizeMode
    table = _table([M.ResizeToContents, M.ResizeToContents, M.Stretch])
    table.show()
    QApplication.processEvents()
    QApplication.processEvents()
    header, room = table.horizontalHeader(), table.viewport().width
    assert _sum(header) == room()
    sizer = header.property('azimuthColumnsTable')
    sizer.pressed = True  # the user drags the first column far to the right
    header.resizeSection(0, room() + 300)
    sizer.pressed = False
    QApplication.processEvents()
    QApplication.processEvents()
    sizes = [header.sectionSize(c) for c in range(3)]
    assert sum(sizes) == room() and sizes[0] <= room() - 2 * table_columns.MIN_WIDTH, (sizes, room())
    assert all(header.sectionSize(c) >= table_columns.MIN_WIDTH for c in (1, 2))
    sizer.pressed = True  # narrower: the last column takes the room back to the edge
    header.resizeSection(0, 80)
    sizer.pressed = False
    QApplication.processEvents()
    assert _sum(header) == room()
    table.resize(380, 200)  # the panel narrower — the columns narrower with it
    QApplication.processEvents()
    QApplication.processEvents()
    assert _sum(header) == room()
    table.resize(900, 200)  # and wider — no gap at the right
    QApplication.processEvents()
    QApplication.processEvents()
    assert _sum(header) == room()
    table.close()


def test_an_interactive_table_is_as_wide_as_its_panel_and_its_edge_is_not_taken():
    # 0.368.1, the owner: «можно почему-то вот так таблицы смещать, то есть правая граница таблицы все еще не
    # зафиксирована» — the molecules of a project (Interactive columns) were left narrower than the panel
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    table_columns.install(QApplication.instance())
    M = QHeaderView.ResizeMode
    table = _table([M.Interactive, M.Interactive, M.Interactive])
    table.show()
    QApplication.processEvents()
    QApplication.processEvents()
    header = table.horizontalHeader()
    assert header.property(table_columns.ADOPTED) is None  # its modes kept …
    assert _sum(header) == table.viewport().width()  # … but as wide as the panel
    sizer = header.property('azimuthColumnsTable')
    sizer.pressed = True  # the user narrows the first column: the last one takes the room, no gap at the right
    header.resizeSection(0, 30)
    sizer.pressed = False
    QApplication.processEvents()
    QApplication.processEvents()
    assert _sum(header) == table.viewport().width()
    widths = [header.sectionSize(c) for c in range(3)]
    edge = QPoint(header.sectionViewportPosition(2) + header.sectionSize(2) - 2, header.height() // 2)
    QTest.mousePress(header.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, edge)
    QTest.mouseMove(header.viewport(), edge - QPoint(120, 0))
    QTest.mouseRelease(header.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       edge - QPoint(120, 0))
    QApplication.processEvents()
    assert [header.sectionSize(c) for c in range(3)] == widths  # the right edge of the table is not dragged
    table.close()


def test_the_last_events_of_a_deleted_table_are_let_through(app):
    # the header goes before the filter of its columns: «already deleted» was raised there, and surfaced elsewhere
    import shiboken6
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QHeaderView, QTableWidget

    from azimuth.table_columns import _Table

    table = QTableWidget(1, 2)
    header = table.horizontalHeader()
    columns = _Table(header, [QHeaderView.ResizeMode.Interactive] * 2)
    columns.setParent(None)  # outlives the header here
    shiboken6.delete(table)
    for kind in (QEvent.Type.Resize, QEvent.Type.Hide, QEvent.Type.MouseMove):
        assert columns.eventFilter(None, QEvent(kind)) is False
