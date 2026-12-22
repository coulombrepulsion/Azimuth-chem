"""Sorting and filtering of every table of the program by its column headers (the owner, 2026-11-28: «добавь
возможность фильтра и сортировки во всех таблицах по заголовкам»).

§1 PURPOSE
    A click on a column header sorts the rows by it: ascending, descending, back to the order of the program. A right
    click on the header opens a menu: the same sorting, «Фильтр по столбцу…» (a text the cells must contain, or a
    numeric condition), the reset of the filter of the column and of all. Numbers are compared as numbers («1,5»,
    «−3.2 Eh», «12 %»); text without case; empty cells and «—» last.
§2 HOW, WITHOUT BREAKING THE TABLE
    The code of the program reads its tables by the number of the row (the row of a mode, of a calculation of a
    queue). So the rows are never moved in the model: sorting changes only the order in which the vertical header
    shows them (QHeaderView.moveSection — the logical row stays, item(row, …) and currentRow() are as before), and a
    filter only hides rows (setRowHidden; a row hidden by the program itself is not shown again by a filter reset).
    When the program fills the table anew, the sorting and the filter are put on the new rows.
    Header clicks no longer select the whole column (that selection started the handlers of the selected row).
§3 WHERE
    install(app) — every QTableWidget of the application gets TableTools when it is polished; a table that sorts by
    itself (setSortingEnabled) or has the property 'azimuthNoSort' is left as it is.
§4 SPECIFICATION
    install(app) -> bool; attach(table) -> TableTools | None; TableTools: sort(column, order | None), set_filter(column,
    text) (ValueError: a condition not understood), clear_filters(), visible_rows() -> [logical rows in the order shown],
    apply(); key(text) -> (group, value); matches(text, condition) -> bool.
§7 TESTS tests/gui/test_table_tools.py.
"""

from __future__ import annotations

import re

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QTableWidget

from azimuth.i18n import tr

NUMBER = re.compile(r'^\s*([-+−]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?)')
CONDITION = re.compile(r'^\s*(<=|>=|<|>|=)\s*([-+−]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?)\s*$')
RANGE = re.compile(r'^\s*([-+−]?\d+(?:[.,]\d+)?)\s*\.\.\s*([-+−]?\d+(?:[.,]\d+)?)\s*$')
EMPTY = ('', '—', '-', '–')


def _float(text):
    return float(text.replace('−', '-').replace(',', '.'))


def number(text):
    """The number the cell starts with, or None."""
    found = NUMBER.match(text or '')
    if not found:
        return None
    try:
        return _float(found.group(1))
    except ValueError:
        return None


def key(text):
    """(0, number) for a number, (1, text) for a text, (2, '') for an empty cell: numbers first, empty last."""
    text = (text or '').strip()
    if text in EMPTY:
        return (2, 0.0, '')
    value = number(text)
    if value is not None:
        return (0, value, '')
    return (1, 0.0, text.casefold())


def matches(text, condition):
    """The cell against the filter: «> 1.5», «<= 0», «= 3», «2..5» (numbers), else the text contains it (no case)."""
    condition = (condition or '').strip()
    if not condition:
        return True
    text = (text or '').strip()
    found = CONDITION.match(condition)
    if found:
        value = number(text)
        if value is None:
            return False
        limit = _float(found.group(2))
        return {'<': value < limit, '>': value > limit, '<=': value <= limit, '>=': value >= limit,
                '=': abs(value - limit) <= 1e-9 * max(1.0, abs(limit))}[found.group(1)]
    found = RANGE.match(condition)
    if found:
        value = number(text)
        low, high = sorted((_float(found.group(1)), _float(found.group(2))))
        return value is not None and low <= value <= high
    return condition.casefold() in text.casefold()


class TableTools(QObject):
    def __init__(self, table):
        super().__init__(table)
        self.table = table
        self.column, self.order = -1, Qt.SortOrder.AscendingOrder
        self.filters = {}  # column -> condition
        self.hidden = set()  # the rows this hid (a row hidden by the program stays hidden)
        self.tips = {}  # column -> the tooltip of its header before a filter
        self._pending = False
        header = table.horizontalHeader()
        header.setSectionsClickable(True)
        # a click on the header sorts; it no longer selects the whole column. PySide6 warns (RuntimeWarning «Failed to
        # disconnect») when Qt made that connection itself, not from Python — the usual case; the warning said nothing
        # and filled the output of the tests (some 2300 per run)
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            try:
                header.sectionPressed.disconnect(table.selectColumn)
            except (RuntimeError, TypeError, SystemError):
                pass
        header.sectionClicked.connect(self.clicked)
        if header.contextMenuPolicy() == Qt.ContextMenuPolicy.DefaultContextMenu:
            header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            header.customContextMenuRequested.connect(self.menu)
        model = table.model()
        for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset, model.dataChanged,
                       model.layoutChanged):
            signal.connect(self.later)

    # -- what the user does --------------------------------------------------------------------------------------
    def clicked(self, column):
        if column != self.column:
            return self.sort(column, Qt.SortOrder.AscendingOrder)
        if self.order == Qt.SortOrder.AscendingOrder:
            return self.sort(column, Qt.SortOrder.DescendingOrder)
        return self.sort(-1, None)  # the third click: the order of the program

    def menu(self, point):
        from PySide6.QtWidgets import QMenu

        from azimuth.ui import rounded

        header = self.table.horizontalHeader()
        column = header.logicalIndexAt(point)
        if column < 0:
            return None
        title = self.title(column)
        menu = rounded(QMenu(header))
        menu.addAction(tr('По возрастанию'), lambda: self.sort(column, Qt.SortOrder.AscendingOrder))
        menu.addAction(tr('По убыванию'), lambda: self.sort(column, Qt.SortOrder.DescendingOrder))
        plain = menu.addAction(tr('Без сортировки'), lambda: self.sort(-1, None))
        plain.setEnabled(self.column >= 0)
        menu.addSeparator()
        menu.addAction(tr('Фильтр по «{}»…').format(title), lambda: self.ask_filter(column))
        one = menu.addAction(tr('Сбросить фильтр столбца'), lambda: self.set_filter(column, ''))
        one.setEnabled(column in self.filters)
        every = menu.addAction(tr('Сбросить все фильтры'), self.clear_filters)
        every.setEnabled(bool(self.filters))
        menu.popup(header.mapToGlobal(point))
        self._menu = menu
        return menu

    def ask_filter(self, column):
        from PySide6.QtWidgets import QInputDialog

        text, ok = QInputDialog.getText(
            self.table, tr('Фильтр'),
            tr('Строки, где «{}» содержит текст, или условие на число: > 1.5, <= 0, = 3, 2..5. Пусто — без фильтра.')
            .format(self.title(column)), text=self.filters.get(column, ''))
        if ok:
            self.set_filter(column, text)

    def title(self, column):
        item = self.table.horizontalHeaderItem(column)
        return item.text() if item is not None and item.text() else str(column + 1)

    # -- the state -----------------------------------------------------------------------------------------------
    def sort(self, column, order):
        self.column = column if column is not None and column >= 0 else -1
        if order is not None:
            self.order = order
        self.apply()

    def set_filter(self, column, text):
        text = (text or '').strip()
        if text:
            self.filters[column] = text
        else:
            self.filters.pop(column, None)
        self.mark(column)
        self.apply()

    def clear_filters(self):
        columns = list(self.filters)
        self.filters.clear()
        for column in columns:
            self.mark(column)
        self.apply()

    def mark(self, column):
        """The header of a filtered column underlined, its condition in the tooltip."""
        item = self.table.horizontalHeaderItem(column)
        if item is None:
            return
        if column not in self.tips:
            self.tips[column] = item.toolTip()
        font = item.font()
        font.setUnderline(column in self.filters)
        item.setFont(font)
        tip = self.tips.get(column, '')
        if column in self.filters:
            tip = (tip + '\n' if tip else '') + tr('Фильтр: {}').format(self.filters[column])
        item.setToolTip(tip)

    def later(self, *args):
        if not self._pending and (self.column >= 0 or self.filters):
            self._pending = True
            QTimer.singleShot(0, self.apply)

    def text(self, row, column):
        item = self.table.item(row, column)
        if item is not None:
            return item.text()
        widget = self.table.cellWidget(row, column)
        return widget.text() if widget is not None and hasattr(widget, 'text') else ''

    def apply(self):
        self._pending = False
        table = self.table
        try:
            rows = table.rowCount()
        except RuntimeError:  # the table is gone
            return
        rows_header = table.verticalHeader()
        for logical in range(rows):  # the order of the program first
            visual = rows_header.visualIndex(logical)
            if visual != logical:
                rows_header.moveSection(visual, logical)
        header = table.horizontalHeader()
        if 0 <= self.column < table.columnCount():
            keys = [key(self.text(r, self.column)) for r in range(rows)]
            descending = self.order == Qt.SortOrder.DescendingOrder
            # numbers, then texts, the empty cells last whatever the direction; equal keys keep their order
            numbers = sorted((r for r in range(rows) if keys[r][0] == 0), key=lambda r: keys[r][1], reverse=descending)
            texts = sorted((r for r in range(rows) if keys[r][0] == 1), key=lambda r: keys[r][2], reverse=descending)
            order = numbers + texts + [r for r in range(rows) if keys[r][0] == 2]
            for visual, logical in enumerate(order):
                now = rows_header.visualIndex(logical)
                if now != visual:
                    rows_header.moveSection(now, visual)
            header.setSortIndicatorShown(True)
            header.setSortIndicator(self.column, self.order)
        else:
            self.column = -1
            header.setSortIndicatorShown(False)
        for row in range(rows):
            keep = all(matches(self.text(row, c), condition) for c, condition in self.filters.items()
                       if c < table.columnCount())
            if not keep and not table.isRowHidden(row):
                table.setRowHidden(row, True)
                self.hidden.add(row)
            elif keep and row in self.hidden:
                table.setRowHidden(row, False)
                self.hidden.discard(row)
        self.hidden = {r for r in self.hidden if r < rows}

    def visible_rows(self):
        header = self.table.verticalHeader()
        shown = [header.logicalIndex(v) for v in range(self.table.rowCount())]
        return [r for r in shown if not self.table.isRowHidden(r)]


def attach(table):
    if not isinstance(table, QTableWidget) or table.property('azimuthNoSort') or table.isSortingEnabled():
        return None
    found = getattr(table, '_table_tools', None)
    if found is None:
        found = table._table_tools = TableTools(table)
    return found


class _Installer(QObject):
    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Polish and isinstance(watched, QTableWidget) \
                and getattr(watched, '_table_tools', None) is None:
            try:
                attach(watched)
            except RuntimeError:
                pass
        return False


_installer = None


def install(app):
    global _installer
    if app is None or _installer is not None:
        return False
    from azimuth import app_events

    _installer = _Installer(app)
    app_events.listen(app, _installer, (QEvent.Type.Polish,))
    return True
