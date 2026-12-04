"""«Файл → Экспорт» of Spectrum: the plot and the table of the tab shown, all the tables of the result (0.249.38, the
owner: «Сделай все» on the list of the menus — Spectrum had no export in its menus, only the buttons of the tabs).

§1 WHAT
    The plot of the tab — the largest plot shown on it (a widget of the program that draws a spectrum, a diagram or a
    curve: its class ends in Plot, Spectrum or Diagram), as PNG (twice the pixels of the screen) or SVG (drawn again
    as vectors). The table of the tab — the largest table shown with rows, as CSV in the order and with the filter the
    user set on its headers (azimuth/table_tools.py), hidden columns left out. All the tables — every table with rows
    of every tab the result has, each its own CSV in the folder chosen (<tab>_<n>.csv).
§4 SPECIFICATION
    plot_of(widget) -> QWidget | None; table_of(widget) -> QTableWidget | None; tables_of(widget) -> [QTableWidget];
    save_plot(owner, plot, path=None) -> path | None; save_table(owner, table, path=None, name='') -> path | None;
    save_all(owner, tabs, folder=None) -> [paths]; slug(text) -> str.
§7 TESTS tests/gui/test_gui_spectrum.py::test_the_export_of_the_tab_shown.
"""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QTableWidget, QWidget

from azimuth.i18n import tr

PLOT_ENDINGS = ('Plot', 'Spectrum', 'Diagram')


def _shown(widget):
    return widget.isVisible() and widget.width() > 0 and widget.height() > 0


def plot_of(widget):
    if widget is None:
        return None
    found = [w for w in widget.findChildren(QWidget) if type(w).__name__.endswith(PLOT_ENDINGS) and _shown(w)]
    return max(found, key=lambda w: w.width() * w.height(), default=None)


def tables_of(widget):
    if widget is None:
        return []
    return [t for t in widget.findChildren(QTableWidget) if t.rowCount() and t.columnCount()]


def table_of(widget):
    found = [t for t in tables_of(widget) if _shown(t)]
    return max(found, key=lambda t: t.width() * t.height(), default=None)


def slug(text):
    return re.sub(r'[^\w\-]+', '_', text or '', flags=re.UNICODE).strip('_') or 'table'


def _rows(table):
    """The rows in the order shown, those hidden left out; the columns shown."""
    columns = [c for c in range(table.columnCount()) if not table.isColumnHidden(c)]
    header = table.verticalHeader()
    order = [header.logicalIndex(v) for v in range(table.rowCount())]
    rows = [[table.item(r, c).text() if table.item(r, c) else '' for c in columns]
            for r in order if not table.isRowHidden(r)]
    head = [table.horizontalHeaderItem(c).text() if table.horizontalHeaderItem(c) else str(c + 1) for c in columns]
    return head, rows


def save_table(owner, table, path=None, name=''):
    from modules.spectrum.wavefunction import field_tables

    if table is None:
        return None
    if path is None:
        path, _ = QFileDialog.getSaveFileName(owner, tr('Сохранить таблицу'), (name or 'table') + '.csv', 'CSV (*.csv)')
        if not path:
            return None
    head, rows = _rows(table)
    return field_tables.write_csv(path, head, rows)


def save_plot(owner, plot, path=None):
    if plot is None:
        return None
    if path is None:
        path, chosen = QFileDialog.getSaveFileName(owner, tr('Сохранить график'), 'plot.svg',
                                                   'SVG (*.svg);;PDF (*.pdf);;PNG (*.png)')
        if not path:
            return None
        if not Path(path).suffix:
            path += '.pdf' if 'pdf' in chosen.lower() else '.png' if 'png' in chosen.lower() else '.svg'
    path = str(path)
    if path.lower().endswith('.pdf'):  # vectors on a page of its size (0.308.0)
        from azimuth import picture_export

        return str(picture_export.save(plot, path, type(plot).__name__))
    if path.lower().endswith('.svg'):
        from PySide6.QtCore import QPoint, QRect, QSize
        from PySide6.QtGui import QPainter
        from PySide6.QtSvg import QSvgGenerator

        generator = QSvgGenerator()
        generator.setFileName(path)
        generator.setSize(QSize(plot.width(), plot.height()))
        generator.setViewBox(QRect(0, 0, plot.width(), plot.height()))
        generator.setTitle(type(plot).__name__)
        painter = QPainter(generator)
        try:
            plot.render(painter, QPoint(0, 0))
        finally:
            painter.end()
        return path
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QPixmap

    ratio = 2.0
    picture = QPixmap(round(plot.width() * ratio), round(plot.height() * ratio))
    picture.setDevicePixelRatio(ratio)
    picture.fill(plot.palette().window().color())
    plot.render(picture, QPoint(0, 0))
    return path if picture.save(path, 'PNG') else None


def save_all(owner, tabs, folder=None):
    """Every table with rows of every tab the result has, each its own CSV in the folder."""
    if folder is None:
        folder = QFileDialog.getExistingDirectory(owner, tr('Папка для таблиц результата'))
        if not folder:
            return []
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for index in range(tabs.count()):
        if not tabs.isTabVisible(index):
            continue
        found = tables_of(tabs.widget(index))
        for k, table in enumerate(found):
            name = slug(tabs.tabText(index)) + (f'_{k + 1}' if len(found) > 1 else '')
            path = save_table(owner, table, folder / f'{name}.csv')
            if path:
                written.append(Path(path))
    return written
