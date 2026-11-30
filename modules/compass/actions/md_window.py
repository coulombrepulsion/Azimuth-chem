"""«Расчёт → Шаги расчёта → RDF и MSD траектории…»: the radial distribution function with the running coordination
number and the mean square displacement with the diffusion coefficient of a trajectory of GROMACS or LAMMPS
(md_analysis.py), drawn as curves; the data as CSV, the plot as a picture.

§4 SPECIFICATION
    MdWindow(parent, frames, boxes, times, unit): a, b (QComboBox of the elements), r_max (QDoubleSpinBox, Å);
    show_rdf() -> (r_peak, n_first) | None; show_msd() -> D Å² per unit | None; plot (qe_plots.CurvesPlot), note,
    rows/header (the data saved).
§7 TESTS tests/gui/test_gui_files.py::test_trajectories_of_gromacs_and_lammps.
"""

from PySide6.QtWidgets import QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel, QVBoxLayout

from azimuth.i18n import tr
from azimuth.ui import action_button
from modules.compass.actions.qe_plots import LINE, ZERO, CurvesPlot, ask_picture
from modules.compass.chemistry import md_analysis as ma


def first_shell(r, g, n):
    """(r of the highest peak, n at the first minimum after it) — the coordination number of the first shell."""
    peak = max(range(len(g)), key=lambda k: g[k])
    for k in range(peak + 1, len(g) - 1):
        if g[k] <= g[k - 1] and g[k] < g[k + 1]:
            return float(r[peak]), float(n[k])
    return float(r[peak]), None


class MdWindow(QDialog):
    def __init__(self, parent, frames, boxes, times=None, unit=''):
        super().__init__(parent)
        self.frames, self.boxes, self.times, self.unit = frames, boxes, times, unit
        self.rows, self.header, self.name = [], [], 'trajectory.csv'
        self.setWindowTitle(tr('RDF и MSD траектории'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        elements = sorted({a.symbol for a in frames[0].atoms})
        self.a, self.b = QComboBox(), QComboBox()
        for box in (self.a, self.b):
            box.addItems(elements)
        row.addWidget(QLabel(tr('Атомы A:')))
        row.addWidget(self.a)
        row.addWidget(QLabel(tr('B:')))
        row.addWidget(self.b)
        row.addWidget(QLabel(tr('до r:')))
        self.r_max = QDoubleSpinBox()
        self.r_max.setRange(1.0, 500.0)
        self.r_max.setDecimals(1)
        self.r_max.setSuffix(' Å')
        sides = [min(b) for b in boxes if b] or [20.0]
        self.r_max.setValue(round(min(sides) / 2, 1))
        row.addWidget(self.r_max)
        row.addStretch(1)
        row.addWidget(action_button(tr('g(r) A–B'), self.show_rdf, 'param-steps'))
        row.addWidget(action_button(tr('MSD атомов A'), self.show_msd, 'param-steps'))
        layout.addLayout(row)
        self.plot = CurvesPlot()
        self.plot.setMinimumSize(560, 340)
        layout.addWidget(self.plot, 1)
        self.note = QLabel(tr('{} кадров, {} атомов.').format(len(frames), len(frames[0].atoms)))
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        bottom = QHBoxLayout()
        bottom.addWidget(action_button(tr('Сохранить данные…'), self.save, 'save'))
        bottom.addWidget(action_button(tr('Сохранить рисунок…'),
                                       lambda: ask_picture(self, self.plot, 'trajectory.png', self.windowTitle()),
                                       'image'))
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(720, 520)

    def show_rdf(self):
        a, b = self.a.currentText(), self.b.currentText()
        try:
            r, g, n = ma.rdf(self.frames, self.boxes, a, b, self.r_max.value())
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        self.plot.series = [(f'g(r) {a}–{b}', LINE, [], list(zip(map(float, r), map(float, g))))]
        self.plot.x_axis, self.plot.y_axis = 'r, Å', f'g(r) {a}–{b}'
        self.plot.update()
        peak, count = first_shell(r, g, n)
        self.note.setText(tr('Первый пик {}–{}: {} Å; в первой сфере (до первого минимума) {} атомов {}. Кадров {}.')
                          .format(a, b, f'{peak:.2f}', '—' if count is None else f'{count:.2f}', b, len(self.frames)))
        self.rows = [(float(x), float(y), float(z)) for x, y, z in zip(r, g, n)]
        self.header, self.name = ['r, Å', f'g {a}-{b}', f'n {b}'], f'rdf_{a}_{b}.csv'
        return peak, count

    def show_msd(self):
        a = self.a.currentText()
        try:
            taus, values = ma.msd(self.frames, self.boxes, a, self.times)
            d = ma.diffusion(taus, values)
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        half = len(taus) // 2
        fit = [(taus[half], values[half]), (taus[-1], values[half] + 6 * d * (taus[-1] - taus[half]))]
        self.plot.series = [(f'MSD {a}', LINE, list(zip(taus, values)), list(zip(taus, values))),
                            (tr('прямая 6Dτ'), ZERO, [], fit)]
        unit = self.unit or tr('кадр')
        self.plot.x_axis, self.plot.y_axis = f'τ, {unit}', 'MSD, Å²'
        self.plot.update()
        text = tr('Коэффициент самодиффузии {}: D = {} Å²/{} (по второй половине τ).').format(a, f'{d:.4g}', unit)
        if self.unit == tr('пс'):
            text += ' ' + tr('= {} см²/с.').format(f'{d * 1e-4:.3g}')
        self.note.setText(text)
        self.rows = list(zip(taus, values))
        self.header, self.name = [f'tau, {unit}', 'MSD, A^2'], f'msd_{a}.csv'
        return d

    def save(self, path=None):
        if not self.rows:
            return None
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, tr('Сохранить данные'), self.name, 'CSV (*.csv)')
        if not path:
            return None
        from azimuth.files import atomic_write

        lines = [','.join(self.header)] + [','.join(f'{v:.6g}' for v in r) for r in self.rows]
        atomic_write(path, '\n'.join(lines) + '\n')
        return path
