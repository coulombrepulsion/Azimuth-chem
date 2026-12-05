"""Spectrum: the tab «МД» — the series of a molecular dynamics run of GROMACS (readers/gromacs.py, Output.md_series).

§1 PURPOSE
    The owner, 2026-12-05: the energies, the temperature, the pressure, the density of a GROMACS run plotted in
    Spectrum (and the RMSD of the backbone of a protein), with their averages, exported like the other plots.
§2 ALGORITHM
    load(output): the columns of every Series of output.md_series — a table (quantity, mean, error of block averages,
    unit; modules/sextant/gromacs_results.summary) and a combo box of the quantities; the chosen one is drawn against
    the time (SeriesPlot: the line, its first and last time, its extremes, the mean dashed); the density in g/cm³.
    «Экспорт…» — the plot as SVG, PDF, PNG or the chosen series as CSV (spectrum_common._export_widget).
§4 SPECIFICATION
    MdPanel: load(output) -> bool (a series is there); quantity (QComboBox), table (QTableWidget), plot (SeriesPlot),
    curves {name: Series}; csv_rows() -> (rows, header); export(). SeriesPlot: set_series(time, values, title).
§7 TESTS tests/spectrum/test_gromacs_reader.py (the tab of a result of a run).
"""

from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr


class SeriesPlot(QWidget):
    """One quantity against the time: a line, the axes with the first and last values, the mean dashed."""

    def __init__(self):
        super().__init__()
        self.time, self.values, self.title = (), (), ''
        self.setMinimumSize(360, 170)

    def set_series(self, time_, values, title=''):
        self.time, self.values, self.title = tuple(time_), tuple(values), title
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        text = self.palette().windowText().color()
        if len(self.values) < 2:
            p.setPen(text)
            p.drawText(self.rect(), Qt.AlignCenter, tr('График появится после расчёта'))
            return
        left, right, top, bottom = 70, 12, 22, 26
        width, height = max(1, self.width() - left - right), max(1, self.height() - top - bottom)
        lo, hi = min(self.values), max(self.values)
        span = (hi - lo) or 1.0
        t0, t1 = self.time[0], self.time[-1]
        tspan = (t1 - t0) or 1.0

        def point(t, v):
            return QPointF(left + (t - t0) / tspan * width, top + (hi - v) / span * height)

        p.setPen(text)
        p.drawText(left, 0, width, top, Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.drawText(0, top - 8, left - 6, 16, Qt.AlignRight | Qt.AlignVCenter, f'{hi:.4g}')
        p.drawText(0, top + height - 8, left - 6, 16, Qt.AlignRight | Qt.AlignVCenter, f'{lo:.4g}')
        p.drawText(left, top + height + 4, width, 18, Qt.AlignLeft, f'{t0:g} {tr("пс")}')
        p.drawText(left, top + height + 4, width, 18, Qt.AlignRight, f'{t1:g} {tr("пс")}')
        frame = QColor(text)
        frame.setAlpha(90)
        p.setPen(QPen(frame, 1))
        p.drawRect(left, top, width, height)
        path = QPainterPath(point(self.time[0], self.values[0]))
        for t, v in zip(self.time[1:], self.values[1:]):
            path.lineTo(point(t, v))
        p.setPen(QPen(QColor('#6ea2f0'), 1.2))
        p.drawPath(path)
        mean = sum(self.values) / len(self.values)
        p.setPen(QPen(QColor('#ffb454'), 1.4, Qt.DashLine))
        p.drawLine(point(t0, mean), point(t1, mean))


class MdPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.curves = {}
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('Величина:')))
        self.quantity = QComboBox()
        self.quantity.currentIndexChanged.connect(lambda *_: self.draw())
        row.addWidget(self.quantity, 1)
        self.export_button = QPushButton(tr('Экспорт…'))
        self.export_button.clicked.connect(self.export)
        row.addWidget(self.export_button)
        lay.addLayout(row)
        self.plot = SeriesPlot()
        lay.addWidget(self.plot, 1)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr('Величина'), tr('Среднее'), tr('Погрешность'), tr('Единицы')])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMaximumHeight(220)
        lay.addWidget(self.table)

    def load(self, output):
        from modules.sextant import gromacs_results as gr

        self.curves = {}
        rows = []
        for series in getattr(output, 'md_series', ()) or ():
            for name, (mean, error, unit) in gr.summary(series).items():
                self.curves[name] = series
                if name == 'Density':
                    mean, error, unit = mean / 1000.0, error / 1000.0, 'g/cm³'
                rows.append((tr(gr.NAMES.get(name, name)), mean, error, unit))
        self.table.setRowCount(len(rows))
        for r, (name, mean, error, unit) in enumerate(rows):
            shown = (name, f'{mean:.4g}', '—' if error != error else f'{error:.2g}', unit)
            for c, text in enumerate(shown):
                self.table.setItem(r, c, QTableWidgetItem(text))
        self.quantity.blockSignals(True)
        self.quantity.clear()
        for name in self.curves:
            self.quantity.addItem(tr(gr.NAMES.get(name, name)), name)
        self.quantity.setCurrentIndex(max(0, self.quantity.findData('Density')))
        self.quantity.blockSignals(False)
        self.draw()
        return bool(self.curves)

    def chosen(self):
        """(time, values, unit) of the quantity chosen, the density in g/cm³; None without one."""
        name = self.quantity.currentData()
        series = self.curves.get(name)
        if series is None:
            return None
        values, unit = series.columns[name], series.units.get(name, '')
        if name == 'Density':
            values, unit = tuple(v / 1000.0 for v in values), 'g/cm³'
        return series.time, values, unit

    def draw(self):
        found = self.chosen()
        if found is None:
            self.plot.set_series((), ())
            return
        time_, values, unit = found
        self.plot.set_series(time_, values, f'{self.quantity.currentText()}, {unit}'.rstrip(', '))

    def csv_rows(self):
        found = self.chosen()
        if found is None:
            return [], []
        time_, values, unit = found
        return [[t, v] for t, v in zip(time_, values)], ['time_ps', f'{self.quantity.currentData()}_{unit}']

    def export(self):
        from modules.spectrum.views.spectrum_common import _export_widget

        if not self.curves:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr('Экспорт графика МД'), str(Path.home() / 'md.svg'),
                                              tr('SVG (*.svg);;PDF (*.pdf);;PNG (*.png);;CSV (*.csv)'))
        if not path:
            return
        rows, header = self.csv_rows()
        _export_widget(self.plot, Path(path), 'Azimuth · GROMACS', rows, header)
