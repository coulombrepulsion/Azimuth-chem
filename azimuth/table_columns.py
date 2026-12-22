"""Columns of every table of the program the user can widen and narrow (0.365.0).

§1 THEORY
    The owner, 2026-12-07: «Можно добавить регулирование размеров столбцов по всем таблицам в программе?» The tables
    were built with their columns «Stretch» or «ResizeToContents» (91 places): Qt does not let the user drag such a
    column. Rather than every table by hand, one filter of the application turns them into «Interactive» columns
    the first time a table is shown, at the widths their own modes gave; a «Fixed» column stays fixed (made so on
    purpose: the column «№» of the molecules of a project, as wide as its widest number with its tick).
§2 ALGORITHM
    ColumnSizer — an event filter of QApplication: at the Show of a horizontal QHeaderView not seen before, its own
    modes are remembered and the sizes they laid out kept; the sections become Interactive, the last one
    given the rest of the width by squeeze (0.368.0; Qt's stretch of the last section before). Until the user drags a section, a change of the content (rows inserted, model reset,
    layout changed) fits the columns that were ResizeToContents again and the last one keeps the rest. A drag (a
    sectionResized while the mouse button is down on the header) stops that for this table and saves the widths
    under its key — the class of its window, its object name and the labels of its columns — in the settings
    («columns/<key>»); the next table with that key opens at them. A double click on the border of a column fits it
    to its content (QTableView and QTreeView do it themselves for an Interactive column).
    The width of the table is that of its panel (0.368.0, the owner: «чтоб таблицы не уходили по ширине за границы
    панели при смещении столбцов … Чтоб таблица не могла быть уже панели, но и шире тоже»): the last column stretches
    to the edge, no horizontal scroll bar; a column widened takes its room from the columns to its right (the nearest
    first, down to MIN_WIDTH), then from those to its left, and is held back when there is no more; a narrower panel
    narrows the columns in proportion (squeeze). The right edge of the last column is not to be dragged (the owner,
    0.368.0: «убрать возможность захвата границ таблицы, только внутри таблицы между столбцами»): a press there is not
    let through to the header (at_the_edge, 0.368.1 — a Fixed last column of 0.368.0 missed tables whose columns were
    hidden or Interactive); the borders between the columns are. Interactive tables are as wide as their panel too.
§4 SPECIFICATION install(app); ColumnSizer.adopt(header) (for a header shown before install); key(header) -> str;
    MIN_WIDTH; _Table.squeeze(keep=None).
§7 TESTS tests/gui/test_table_columns.py.
"""

import hashlib

import shiboken6
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QAbstractItemView, QApplication, QHeaderView

ADOPTED = 'azimuthColumnsAdopted'
GROUP = 'columns'
FIT = (QHeaderView.ResizeMode.ResizeToContents,)
FREE = (QHeaderView.ResizeMode.Stretch, QHeaderView.ResizeMode.ResizeToContents)
MIN_WIDTH = 40  # px: the narrowest a column is made to give room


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

    EDGE = 6  # px about the right edge of the last column where a press is not taken (no handle there)

    def __init__(self, header, modes):
        super().__init__(header)
        self.header, self.modes, self.user, self.pressed = header, modes, False, False
        self.busy = False
        self.timer = QTimer(self, singleShot=True, interval=0)
        self.timer.timeout.connect(self.fit)
        self.saver = QTimer(self, singleShot=True, interval=400)
        self.saver.timeout.connect(self.save)
        header.sectionResized.connect(self.resized)
        header.viewport().installEventFilter(self)
        view = header.parent()
        if view is not None and hasattr(view, 'viewport'):  # the panel narrower or wider — the columns follow it
            view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            view.viewport().installEventFilter(self)
        self.watch(header.model())

    def watch(self, model):
        if model is None:
            return
        for signal in (model.modelReset, model.layoutChanged, model.rowsInserted, model.columnsInserted,
                       model.dataChanged):
            signal.connect(self.changed)

    def at_the_edge(self, event):
        """The mouse at the right edge of the last shown column — the edge of the table, not a border between two."""
        header = self.header
        shown = [c for c in range(header.count()) if not header.isSectionHidden(c)]
        if not shown or not hasattr(event, 'position'):
            return False
        edge = header.sectionViewportPosition(shown[-1]) + header.sectionSize(shown[-1])
        return abs(event.position().x() - edge) <= self.EDGE

    HEARD = frozenset((QEvent.Type.Resize, QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick,
                       QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease))

    def eventFilter(self, watched, event):
        kind = event.type()
        # the last events of a table being deleted come after its header is gone: this asked it for its viewport, and
        # the error surfaced in whatever Python code Qt called next
        if kind not in self.HEARD or not shiboken6.isValid(self.header):
            return False
        if kind == QEvent.Type.Resize and watched is not self.header.viewport():
            QTimer.singleShot(0, self.squeeze)
            return False
        if watched is self.header.viewport() and kind in (
                QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseMove) \
                and not self.pressed and self.at_the_edge(event):
            # the right edge of the table is not dragged (0.368.1, the owner: «правая граница таблицы все еще не
            # зафиксирована»): no press, no double click, no cursor of a border there
            self.header.unsetCursor()
            return True
        if kind == QEvent.Type.MouseButtonPress:
            self.pressed = True
        elif kind == QEvent.Type.MouseButtonRelease:
            self.pressed = False
        elif kind == QEvent.Type.MouseButtonDblClick:
            self.user = True  # a fit to the content by the user — kept as his choice
            self.saver.start()
        return False

    def resized(self, index, *_):
        if self.busy:
            return
        if self.pressed:
            self.user = True
            # after Qt has stretched the last column to the new size (its sectionResized comes later): at once the
            # last one would still count as wide and the sum seem to fit
            QTimer.singleShot(0, lambda: self.squeeze(keep=index))
            self.saver.start()

    def squeeze(self, keep=None):
        """The columns exactly as wide in all as the panel (rule 3): the last one takes what the others leave (at least
        MIN_WIDTH); when they leave less, keep — the column the user widens — takes its room from the others (to its
        right first) and is held back when there is no more; without keep all of them are narrowed in proportion."""
        header, view = self.header, self.header.parent()
        if self.busy or view is None or not hasattr(view, 'viewport'):
            return
        room = view.viewport().width()
        shown = [c for c in range(header.count()) if not header.isSectionHidden(c)]
        if room <= 0 or not shown:
            return
        last = shown[-1]
        others = shown[:-1]
        sizes = {c: header.sectionSize(c) for c in others}
        over = sum(sizes.values()) + MIN_WIDTH - room
        free = [c for c in others if header.sectionResizeMode(c) != QHeaderView.ResizeMode.Fixed]
        self.busy = True
        try:
            if over > 0:
                if keep is None or keep not in sizes:
                    spare = sum(max(0, sizes[c] - MIN_WIDTH) for c in free)
                    share = min(1.0, over / spare) if spare else 0.0
                    for c in free:
                        sizes[c] = round(sizes[c] - max(0, sizes[c] - MIN_WIDTH) * share)
                else:
                    order = [c for c in free if c > keep] + [c for c in reversed(free) if c < keep]
                    for c in order:
                        if over <= 0:
                            break
                        give = min(over, max(0, sizes[c] - MIN_WIDTH))
                        sizes[c] -= give
                        over -= give
                    if over > 0:  # no room left: the widened column is held back
                        sizes[keep] = max(MIN_WIDTH, sizes[keep] - over)
                for c in others:
                    if header.sectionSize(c) != sizes[c]:
                        header.resizeSection(c, sizes[c])
            rest = max(MIN_WIDTH, room - sum(sizes.values()))
            if header.sectionSize(last) != rest:
                header.resizeSection(last, rest)
        finally:
            self.busy = False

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
        self.squeeze()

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
        old = header.property('azimuthColumnsTable')
        if not any(mode in FREE for mode in modes):
            # Interactive and Fixed tables keep their modes and their own widths, but are as wide as their panel too
            # (0.368.1: the molecules of a project were narrower than it after a drag)
            if old is None and isinstance(header.parent(), QAbstractItemView):
                header.setStretchLastSection(False)
                table = _Table(header, modes)
                header.setProperty('azimuthColumnsTable', table)
                QTimer.singleShot(0, table.squeeze)
            return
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
        for column, mode in enumerate(modes):
            if mode in FREE:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
                header.resizeSection(column, max(sizes[column], header.minimumSectionSize()))
        header.setStretchLastSection(False)  # the last column sized by squeeze (rule 3): Qt's stretch let it overflow
        table = _Table(header, modes)
        header.setProperty('azimuthColumnsTable', table)
        saved = _saved(header)
        if saved:
            for column, size in enumerate(saved):
                if column < header.count() and modes[column] != QHeaderView.ResizeMode.Fixed:
                    header.resizeSection(column, size)
            table.user = True
        QTimer.singleShot(0, table.squeeze)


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
    from azimuth import app_events

    sizer = ColumnSizer(app)
    app_events.listen(app, sizer, (QEvent.Type.Show,))
    app.setProperty('azimuthColumnSizer', True)
    app._azimuth_column_sizer = sizer  # kept alive
