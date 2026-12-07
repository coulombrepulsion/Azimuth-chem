"""Columns of every table of the program the user can widen and narrow (0.365.0).

§1 THEORY
    The owner, 2026-12-07: «Можно добавить регулирование размеров столбцов по всем таблицам в программе?» The tables
    were built with their columns «Stretch» or «ResizeToContents» (91 places): Qt does not let the user drag such a
    column. Rather than every table by hand, one filter of the application turns them into «Interactive» columns
    the first time a table is shown, at the widths their own modes gave; a «Fixed» column stays fixed (made so on
    purpose: the column «№» of the molecules of a project, as wide as its widest number with its tick).
§2 ALGORITHM
    ColumnSizer — an event filter of QApplication: at the Show of a horizontal QHeaderView not seen before, its own
    modes are remembered and the sizes they laid out kept; the sections become Interactive, the last stretches
    (setStretchLastSection). Until the user drags a section, a change of the content (rows inserted, model reset,
    layout changed) fits the columns that were ResizeToContents again and the last one keeps the rest. A drag (a
    sectionResized while the mouse button is down on the header) stops that for this table and saves the widths
    under its key — the class of its window, its object name and the labels of its columns — in the settings
    («columns/<key>»); the next table with that key opens at them. A double click on the border of a column fits it
    to its content (QTableView and QTreeView do it themselves for an Interactive column).
§4 SPECIFICATION install(app); ColumnSizer.adopt(header) (for a header shown before install); key(header) -> str.
§7 TESTS tests/gui/test_table_columns.py.
"""

import hashlib

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication, QHeaderView

ADOPTED = 'azimuthColumnsAdopted'
GROUP = 'columns'
FIT = (QHeaderView.ResizeMode.ResizeToContents,)
FREE = (QHeaderView.ResizeMode.Stretch, QHeaderView.ResizeMode.ResizeToContents)


def key(header):
    """The key of the widths of a table: its window, its own name and the labels of its columns."""
    view = header.parent()
    window = view.window() if view is not None else None
    model = header.model()
    labels = []
    if model is not None:
        for column in range(model.columnCount()):
            value = model.headerData(column, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
            labels.append('' if value is None else str(value))
    text = '|'.join([type(window).__name__ if window is not None else '', view.objectName() if view else '',
                     type(view).__name__ if view else ''] + labels)
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]


class _Table(QObject):
    """The state of one header: its modes of before, whether the user sized it, its model watched."""

    def __init__(self, header, modes):
        super().__init__(header)
        self.header, self.modes, self.user, self.pressed = header, modes, False, False
        self.timer = QTimer(self, singleShot=True, interval=0)
        self.timer.timeout.connect(self.fit)
        self.saver = QTimer(self, singleShot=True, interval=400)
        self.saver.timeout.connect(self.save)
        header.sectionResized.connect(self.resized)
        header.viewport().installEventFilter(self)
        self.watch(header.model())

    def watch(self, model):
        if model is None:
            return
        for signal in (model.modelReset, model.layoutChanged, model.rowsInserted, model.columnsInserted,
                       model.dataChanged):
            signal.connect(self.changed)

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress:
            self.pressed = True
        elif kind == QEvent.Type.MouseButtonRelease:
            self.pressed = False
        elif kind == QEvent.Type.MouseButtonDblClick:
            self.user = True  # a fit to the content by the user — kept as his choice
            self.saver.start()
        return False

    def resized(self, *_):
        if self.pressed:
            self.user = True
            self.saver.start()

    def changed(self, *_):
        if not self.user:
            self.timer.start()

    def fit(self):
        view = self.header.parent()
        if view is None or self.user:
            return
        for column, mode in enumerate(self.modes):
            if mode in FIT and column < self.header.count() and hasattr(view, 'sizeHintForColumn'):
                wanted = max(view.sizeHintForColumn(column), self.header.sectionSizeHint(column))
                if wanted > 0:
                    self.header.resizeSection(column, wanted)

    def save(self):
        from azimuth.settings import open_settings

        sizes = [self.header.sectionSize(c) for c in range(self.header.count())]
        try:
            open_settings().setValue(f'{GROUP}/{key(self.header)}', ','.join(str(s) for s in sizes))
        except Exception:  # noqa: BLE001 — the widths are a convenience
            pass


class ColumnSizer(QObject):
    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Show and isinstance(watched, QHeaderView):
            self.adopt(watched)
        return False

    @staticmethod
    def adopt(header):
        if header.orientation() != Qt.Orientation.Horizontal or header.count() == 0:
            return
        modes = [header.sectionResizeMode(c) for c in range(header.count())]
        if not any(mode in FREE for mode in modes):
            return  # Interactive and Fixed tables are as their authors made them (or adopted already)
        old = header.property('azimuthColumnsTable')
        if header.property(ADOPTED) and old is not None:  # its code set Stretch again (a refill): sizeable again
            old.modes = modes
            for column, mode in enumerate(modes):
                if mode in FREE:
                    size = header.sectionSize(column)
                    header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
                    header.resizeSection(column, size)
            return
        header.setProperty(ADOPTED, True)
        sizes = [header.sectionSize(c) for c in range(header.count())]
        stretch = header.stretchLastSection() or modes[-1] == QHeaderView.ResizeMode.Stretch
        for column, mode in enumerate(modes):
            if mode in FREE:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
                header.resizeSection(column, max(sizes[column], header.minimumSectionSize()))
        header.setStretchLastSection(stretch)
        table = _Table(header, modes)
        header.setProperty('azimuthColumnsTable', table)
        saved = _saved(header)
        if saved:
            for column, size in enumerate(saved):
                if column < header.count() and modes[column] != QHeaderView.ResizeMode.Fixed:
                    header.resizeSection(column, size)
            table.user = True


def _saved(header):
    from azimuth.settings import open_settings

    try:
        value = open_settings().value(f'{GROUP}/{key(header)}', '')
    except Exception:  # noqa: BLE001
        return None
    try:
        sizes = [int(s) for s in str(value).split(',') if s]
    except ValueError:
        return None
    return sizes if len(sizes) == header.count() else None


def install(app=None):
    """Once per application: every table shown from now on gets columns the user can size."""
    app = app or QApplication.instance()
    if app is None or app.property('azimuthColumnSizer'):
        return
    sizer = ColumnSizer(app)
    app.installEventFilter(sizer)
    app.setProperty('azimuthColumnSizer', True)
    app._azimuth_column_sizer = sizer  # kept alive
