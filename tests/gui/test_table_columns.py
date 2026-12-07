"""Columns of every table the user can size (azimuth/table_columns.py, 0.365.0).

Oracle: the owner's request — «регулирование размеров столбцов по всем таблицам»; Qt lets the user drag only an
Interactive section; a Fixed column (the «№» of the molecules of a project) stays fixed on purpose.
"""

from PySide6.QtWidgets import QApplication, QHeaderView, QTableWidget, QTableWidgetItem

from azimuth import table_columns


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
    assert header.stretchLastSection() and header.sectionSize(1) > 20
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
