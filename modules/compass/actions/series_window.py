"""«Инструменты → Таблица соединений проекта…» (0.329.0): the molecules of the project as rows (series.py) — sorted by a
click on a column, filtered by conditions, searched by a substructure (SMARTS) and by similarity, with the descriptors of
RDKit, a plot of a column against another, CSV; a double click opens the molecule (its substructure selected).
Functions of StructureTool (self — the tool: self.w is its port)."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from modules.compass.chemistry import series


class _Item(QTableWidgetItem):
    """A cell sorted as a number when both are numbers."""

    def __lt__(self, other):
        a, b = series.number(self.data(Qt.ItemDataRole.UserRole)), series.number(other.data(Qt.ItemDataRole.UserRole))
        if a is not None and b is not None:
            return a < b
        if a is not None or b is not None:
            return a is not None  # numbers before the empty cells and text
        return self.text().lower() < other.text().lower()


def _shown(value, column=''):
    if value is None:
        return ''
    if isinstance(value, float):
        return f'{value:.6f}' if column in (series.ENERGY, series.GIBBS) else f'{value:.10g}'
    return str(value)


def _ticks(low, high, count=6):
    """Round values between low and high: a step of 1, 2 or 5 × 10ⁿ, about count of them."""
    span = high - low
    if span <= 0:
        return [low]
    raw = span / count
    power = 10 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 5, 10) if m * power >= raw)
    first = math.ceil(low / step) * step
    out, k = [], 0
    while first + k * step <= high + 1e-12 * span and k < 50:
        out.append(round(first + k * step, 12))
        k += 1
    return out


class ScatterPlot(QWidget):
    """Points of two columns; a click picks the row of the nearest point."""

    picked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.points, self.chosen, self.titles = [], None, ('', '')
        self.setMinimumHeight(220)
        self.setMouseTracking(True)

    def set_points(self, points, titles, chosen=None):
        self.points, self.titles, self.chosen = points, titles, chosen
        self.update()

    def _frame(self):
        return QRectF(56, 12, max(10, self.width() - 72), max(10, self.height() - 52))

    def _scale(self):
        xs = [p[0] for p in self.points] or [0.0, 1.0]
        ys = [p[1] for p in self.points] or [0.0, 1.0]
        lo_x, hi_x, lo_y, hi_y = min(xs), max(xs), min(ys), max(ys)
        if hi_x - lo_x < 1e-12:
            lo_x, hi_x = lo_x - 1, hi_x + 1
        if hi_y - lo_y < 1e-12:
            lo_y, hi_y = lo_y - 1, hi_y + 1
        pad_x, pad_y = (hi_x - lo_x) * 0.06, (hi_y - lo_y) * 0.08
        return lo_x - pad_x, hi_x + pad_x, lo_y - pad_y, hi_y + pad_y

    def _place(self, x, y, scale):
        box = self._frame()
        lo_x, hi_x, lo_y, hi_y = scale
        return QPointF(box.left() + (x - lo_x) / (hi_x - lo_x) * box.width(),
                       box.bottom() - (y - lo_y) / (hi_y - lo_y) * box.height())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ink = self.palette().color(self.foregroundRole())
        box = self._frame()
        faint = QColor(ink)
        faint.setAlpha(60)
        p.setPen(QPen(faint, 1))
        p.drawRect(box)
        if not self.points:
            p.setPen(ink)
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, tr('Выберите два числовых столбца'))
            return
        scale = self._scale()
        p.setPen(ink)
        for fx in _ticks(scale[0], scale[1]):  # round values
            at = self._place(fx, scale[2], scale)
            p.drawText(QRectF(at.x() - 40, box.bottom() + 2, 80, 16), Qt.AlignmentFlag.AlignCenter, f'{fx:g}')
        for fy in _ticks(scale[2], scale[3]):
            at = self._place(scale[0], fy, scale)
            p.drawText(QRectF(0, at.y() - 8, box.left() - 4, 16),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f'{fy:g}')
        p.drawText(QRectF(box.left(), box.bottom() + 18, box.width(), 18), Qt.AlignmentFlag.AlignCenter,
                   self.titles[0])
        p.save()
        p.translate(12, box.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-box.height() / 2, -8, box.height(), 16), Qt.AlignmentFlag.AlignCenter, self.titles[1])
        p.restore()
        dot = QColor(43, 108, 176)
        for x, y, row in self.points:
            at = self._place(x, y, scale)
            on = row == self.chosen
            p.setPen(QPen(QColor(230, 80, 40) if on else dot, 1.5))
            p.setBrush(QColor(230, 80, 40, 200) if on else QColor(43, 108, 176, 150))
            r = 5.5 if on else 4.0
            p.drawEllipse(at, r, r)

    def mousePressEvent(self, event):
        if not self.points:
            return
        scale = self._scale()
        best = min(self.points, key=lambda t: (self._place(t[0], t[1], scale) - event.position()).manhattanLength())
        if (self._place(best[0], best[1], scale) - event.position()).manhattanLength() < 14:
            self.picked.emit(best[2])


def show_series(self):
    """The window of the table of the project (one at a time: shown again if open). -> the window | None."""
    old = getattr(self, '_series_box', None)
    if old is not None:
        old.show()
        old.raise_()
        old.refresh()
        return old
    path = self.w.research_path() if self.w.has('research_path') else None
    if path is None:
        self.w.notify(tr('Таблица соединений — для молекул проекта: откройте или создайте проект.'), 8000)
        return None
    box = SeriesWindow(self.w.widget, path, lambda: self.w.opening_tool.rdkit_python(), self.w.open_project_molecule,
                       self.w.viewer.set_selection)
    box.finished.connect(lambda *_: setattr(self, '_series_box', None))
    self._series_box = box
    box.show()
    return box


class SeriesWindow(QDialog):
    def __init__(self, parent, path, rdkit_python, open_molecule, select_atoms):
        """rdkit_python() -> the Python with RDKit | None; open_molecule(ident) — the molecule of the project into
        Compass; select_atoms([atoms]) — its selection."""
        super().__init__(parent)
        self.path = path
        self.rdkit_python, self.open_molecule, self.select_atoms = rdkit_python, open_molecule, select_atoms
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(tr('Таблица соединений'))
        self.rows, self.shown, self.found, self.order = [], [], {}, []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        line = QHBoxLayout()
        line.addWidget(QLabel(tr('Отбор:')))
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(tr('logP < 3 и M < 500; TPSA ≤ 140'))
        self.filter.setToolTip(tr('Условия «столбец оператор значение» (< ≤ > ≥ = ≠; ~ — содержит), через «и» или «;»'))
        line.addWidget(self.filter, 1)
        self.count = QLabel('')
        line.addWidget(self.count)
        lay.addLayout(line)
        line = QHBoxLayout()
        line.addWidget(QLabel(tr('Подструктура:')))
        self.pattern = QLineEdit()
        self.pattern.setPlaceholderText(tr('SMARTS или SMILES: c1ccccc1, C(=O)N, [OX2H]'))
        line.addWidget(self.pattern, 1)
        self.search_button = QPushButton(tr('Найти'))
        self.similar_button = QPushButton(tr('Похожие на выбранную'))
        self.descriptors_button = QPushButton(tr('Дескрипторы (RDKit)'))
        self.surface_button = QPushButton('SASA')
        self.surface_button.setToolTip(tr('Площадь, доступная растворителю (зонд 1,4 Å), по геометрии каждой молекулы'))
        for b in (self.search_button, self.similar_button, self.descriptors_button, self.surface_button):
            line.addWidget(b)
        lay.addLayout(line)
        split = QSplitter(Qt.Orientation.Vertical)
        self.table = QTableWidget()
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.verticalHeader().setVisible(False)
        split.addWidget(self.table)
        bottom = QWidget()
        low = QVBoxLayout(bottom)
        low.setContentsMargins(0, 0, 0, 0)
        axes = QHBoxLayout()
        axes.addWidget(QLabel(tr('График: X')))
        self.x_axis = QComboBox()
        axes.addWidget(self.x_axis, 1)
        axes.addWidget(QLabel('Y'))
        self.y_axis = QComboBox()
        axes.addWidget(self.y_axis, 1)
        low.addLayout(axes)
        self.plot = ScatterPlot()
        low.addWidget(self.plot, 1)
        split.addWidget(bottom)
        split.setSizes([360, 260])
        lay.addWidget(split, 1)
        line = QHBoxLayout()
        self.note = QLabel(tr('Двойной щелчок по строке — открыть молекулу (найденная подструктура выделится).'))
        self.note.setWordWrap(True)
        line.addWidget(self.note, 1)
        csv = QPushButton(tr('Сохранить CSV…'))
        close = QPushButton(tr('Закрыть'))
        line.addWidget(csv)
        line.addWidget(close)
        lay.addLayout(line)
        self.filter.textChanged.connect(self.apply_filter)
        self.search_button.clicked.connect(lambda: self.search())
        self.pattern.returnPressed.connect(lambda: self.search())
        self.similar_button.clicked.connect(lambda: self.search(similar=True))
        self.descriptors_button.clicked.connect(lambda: self.search(pattern=False))
        self.surface_button.clicked.connect(lambda: self.surface())
        self.table.cellDoubleClicked.connect(lambda r, c: self.open_row(r))
        self.table.itemSelectionChanged.connect(self.update_plot)
        self.x_axis.currentIndexChanged.connect(self.update_plot)
        self.y_axis.currentIndexChanged.connect(self.update_plot)
        self.picked_axes = set()  # the axes chosen by hand keep their column; the others follow the defaults
        self.x_axis.activated.connect(lambda *_: self.picked_axes.add('x'))
        self.y_axis.activated.connect(lambda *_: self.picked_axes.add('y'))
        self.plot.picked.connect(self.pick)
        csv.clicked.connect(self.save_csv)
        close.clicked.connect(self.close)
        self.resize(920, 680)
        self.refresh()

    # -- the rows ----------------------------------------------------------------------------------------------------
    def refresh(self):
        from azimuth.projects import Project

        try:
            project = Project.view(self.path)
            fresh = series.rows(project)
        except (OSError, ValueError) as exc:
            self.note.setText(tr('Проект не читается: {}').format(exc))
            return
        series.carry(self.rows, fresh)
        self.rows = fresh
        self.apply_filter()

    def apply_filter(self):
        try:
            self.shown = series.select(self.rows, self.filter.text())
            self.filter.setStyleSheet('')
            self.filter.setToolTip(tr('Условия «столбец оператор значение» (< ≤ > ≥ = ≠; ~ — содержит), через «и» или «;»'))
        except ValueError as exc:
            self.shown = list(self.rows)
            self.filter.setStyleSheet('color: #c0392b;')
            self.filter.setToolTip(str(exc))
        self.fill()

    def fill(self):
        self.order = series.columns(self.rows)
        self.table.setSortingEnabled(False)
        self.table.clear()
        self.table.setColumnCount(len(self.order))
        self.table.setHorizontalHeaderLabels([tr(c) for c in self.order])
        self.table.setRowCount(len(self.shown))
        for r, row in enumerate(self.shown):
            for c, column in enumerate(self.order):
                value = row.values.get(column)
                item = _Item(_shown(value, column))
                item.setData(Qt.ItemDataRole.UserRole, value)
                if c == 0:
                    item.setData(Qt.ItemDataRole.UserRole + 1, row.ident)
                if series.number(value) is not None:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r, c, item)
        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()
        self.count.setText(tr('{} из {}').format(len(self.shown), len(self.rows)))
        numeric = [c for c in self.order if sum(series.number(r.values.get(c)) is not None for r in self.rows) >= 2]
        y_default = next((c for c in (series.SIMILARITY, series.LOGP, series.DELTA) if c in numeric), series.MASS)
        for key, combo, default in (('x', self.x_axis, series.MASS), ('y', self.y_axis, y_default)):
            now = (combo.currentData() if key in self.picked_axes else None) or default
            combo.blockSignals(True)
            combo.clear()
            for c in numeric:
                combo.addItem(tr(c), c)
            k = combo.findData(now)
            combo.setCurrentIndex(k if k >= 0 else 0)
            combo.blockSignals(False)
        self.update_plot()

    def row_of(self, table_row):
        item = self.table.item(table_row, 0)
        ident = item.data(Qt.ItemDataRole.UserRole + 1) if item is not None else None
        return next((r for r in self.rows if r.ident == ident), None)

    def chosen_row(self):
        picked = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return self.row_of(picked[0].row()) if picked else None

    # -- RDKit -------------------------------------------------------------------------------------------------------
    def search(self, similar=False, pattern=True):
        """Descriptors always; the substructure of the field (pattern=True and the field not empty); the similarity
        to the chosen row (similar=True)."""
        from azimuth.tasks import run_waiting
        from modules.compass.chemistry import descriptors

        if not self.rows:
            return None
        reference = None
        if similar:
            row = self.chosen_row()
            if row is None:
                self.note.setText(tr('Выберите строку — молекулу, с которой сравнивать.'))
                return None
            reference = self.rows.index(row)
        smarts = self.pattern.text().strip() if pattern else ''
        python = self.rdkit_python()
        if python is None:
            return None
        molecules = [r.molecule for r in self.rows]
        try:
            found = run_waiting(self, tr('RDKit: {} молекул…').format(len(molecules)),
                                lambda step: descriptors.search(python, molecules, None, smarts, reference))
        except InterruptedError:
            return None
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        series.add_descriptors(self.rows, [f['descriptors'] if isinstance(f, dict) else f for f in found])
        if smarts or similar:
            series.add_search(self.rows, found)
        else:
            for row, f in zip(self.rows, found):
                if isinstance(f, dict) and f.get('smiles'):
                    row.values[series.SMILES] = f['smiles']
        self.found = {r.ident: f.get('matches') for r, f in zip(self.rows, found) if isinstance(f, dict)}
        failed = sum(isinstance(f, str) for f in found)
        said = []
        if smarts:
            hits = sum(bool(f.get('matches')) for f in found if isinstance(f, dict))
            said.append(tr('Подструктура найдена в {} из {}.').format(hits, len(found)))
            if not self.filter.text().strip():
                self.filter.setText(tr('Подструктура > 0'))
        if similar:
            said.append(tr('Сходство (Танимото, Morgan r = 2) — с «{}».').format(self.rows[reference].name))
        if failed:
            said.append(tr('RDKit не разобрал: {}.').format(failed))
        self.apply_filter()
        if similar and series.SIMILARITY in self.order:
            self.table.sortItems(self.order.index(series.SIMILARITY), Qt.SortOrder.DescendingOrder)
        self.note.setText(' '.join(said) or tr('Дескрипторы посчитаны.'))
        return found

    def surface(self):
        """The column SASA: of every molecule of the table, in a thread (≈0.1 s for 100 atoms)."""
        from azimuth.tasks import run_waiting

        if not self.rows:
            return None
        try:
            unknown = run_waiting(self, tr('SASA: {} молекул…').format(len(self.rows)),
                                  lambda step: series.add_surface(self.rows, step))
        except InterruptedError:
            return None
        self.apply_filter()
        said = tr('SASA посчитана: зонд 1,4 Å, геометрия — из проекта.')
        if unknown:
            said += ' ' + tr('Радиуса нет, взято 1,8 Å: {}.').format(', '.join(unknown))
        self.note.setText(said)
        return unknown

    # -- the plot, opening, CSV ----------------------------------------------------------------------------------------
    def update_plot(self):
        x, y = self.x_axis.currentData(), self.y_axis.currentData()
        chosen = self.chosen_row()
        points = []
        if x and y:
            for k, row in enumerate(self.shown):
                a, b = series.number(row.values.get(x)), series.number(row.values.get(y))
                if a is not None and b is not None and math.isfinite(a) and math.isfinite(b):
                    points.append((a, b, self.rows.index(row)))
        self.plot.set_points(points, (tr(x or ''), tr(y or '')),
                             self.rows.index(chosen) if chosen is not None else None)

    def pick(self, index):
        ident = self.rows[index].ident
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 0)
            if item is not None and item.data(Qt.ItemDataRole.UserRole + 1) == ident:
                self.table.selectRow(r)
                self.table.scrollToItem(item)
                return

    def open_row(self, table_row):
        row = self.row_of(table_row)
        if row is None:
            return None
        try:
            self.open_molecule(row.ident)
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        matches = self.found.get(row.ident)
        if matches:
            self.select_atoms(sorted({k for m in matches for k in m}))
        return row

    def save_csv(self):
        from pathlib import Path

        target, _ = QFileDialog.getSaveFileName(self, tr('Сохранить таблицу'), str(Path.home() / 'series.csv'),
                                                'CSV (*.csv)')
        if not target:
            return None
        if not target.lower().endswith('.csv'):
            target += '.csv'
        Path(target).write_text(series.csv_text(self.shown, self.order), encoding='utf-8-sig')
        self.note.setText(tr('Сохранено: {}').format(target))
        return target
