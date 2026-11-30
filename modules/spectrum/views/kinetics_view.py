"""«Кинетика…» of the reaction diagram of Spectrum: the concentrations of its minima against time (kinetics.py) — the
curves on a logarithmic time axis, the half-life of the start, the time to 99 % of the end, the rate-determining
transition state and the span δG.

§4 SPECIFICATION
    KineticsWindow(parent, result, stages, temperature, pressure, molar): concentration (QDoubleSpinBox, mol/L, for the
    steps of order > 1); compute() -> kinetics.Run | None; plot (qe_plots.CurvesPlot), note; save(path) -> CSV.
§7 TESTS tests/gui/test_gui_spectrum.py::test_reaction_diagram_window.
"""

import math

from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel, QVBoxLayout

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.actions.qe_plots import CurvesPlot, ask_picture
from modules.spectrum.analysis import kinetics, reaction

COLOURS = ('#2a62b8', '#c0504d', '#59a14f', '#e0a030', '#b07aa1', '#76b7b2', '#9c755f', '#edc948')


class KineticsWindow(QDialog):
    def __init__(self, parent, result, stages, temperature, pressure, molar=False):
        super().__init__(parent)
        self.result, self.stages, self.molar = result, stages, molar
        self.temperature, self.pressure = temperature, pressure
        self.run = self.network = None
        self.setWindowTitle(tr('Кинетика механизма'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('c₀ партнёра (стадии порядка > 1):')))
        self.concentration = QDoubleSpinBox()
        self.concentration.setRange(1e-4, 100.0)
        self.concentration.setDecimals(4)
        self.concentration.setValue(1.0)
        self.concentration.setSuffix(tr(' моль/л'))
        self.concentration.valueChanged.connect(lambda _: self.compute())
        row.addWidget(self.concentration)
        row.addStretch(1)
        row.addWidget(help_button(tr(
            'Минимумы диаграммы — состояния, каждый барьер связывает соседние прямой и обратной константой по Эйрингу '
            '(при T диаграммы). Стадия порядка больше первого считается псевдопервой: партнёр в избытке с '
            'концентрацией c₀. Концентрации — точное решение dc/dt = Kc из начального минимума. Лимитирующее '
            'переходное состояние — с наибольшей G над самым низким минимумом перед ним (энергетический промежуток '
            'δG, Kozuch и Shaik).')))
        layout.addLayout(row)
        self.plot = CurvesPlot()
        self.plot.setMinimumSize(560, 320)
        layout.addWidget(self.plot, 1)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        bottom = QHBoxLayout()
        bottom.addWidget(action_button(tr('Сохранить данные…'), self.save, 'save'))
        picture = lambda: ask_picture(self, self.plot, 'kinetics.png', self.windowTitle())  # noqa: E731
        bottom.addWidget(action_button(tr('Сохранить рисунок…'), picture, 'image'))
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(720, 520)
        self.compute()

    def compute(self):
        try:
            self.network = kinetics.from_profile(self.result, self.stages, self.temperature, self.pressure, self.molar,
                                                 self.concentration.value())
            self.run = kinetics.run(self.network)
        except ValueError as exc:
            self.note.setText(str(exc))
            self.run = None
            return None
        r, labels = self.run, self.network.labels
        x = [math.log10(t) for t in r.times]
        self.plot.series = [(labels[k], COLOURS[k % len(COLOURS)], [], list(zip(x, map(float, r.c[:, k]))))
                            for k in range(len(labels))]
        self.plot.x_axis, self.plot.y_axis = tr('lg t, с'), tr('доля')
        self.plot.update()
        parts = [tr('T = {} K.').format(f'{self.temperature:g}')]
        if r.half_life is not None:
            parts.append(tr('{} убывает вдвое за {}.').format(labels[0], reaction.duration(r.half_life)))
        if r.t99 is not None:
            parts.append(tr('{} достигает 99 % конечной доли ({} %) за {}.').format(
                labels[-1], f'{100 * float(r.c[-1, -1]):.0f}', reaction.duration(r.t99)))
        if r.determining is not None:
            parts.append(tr('Лимитирует {}: δG = {} ккал/моль.').format(r.determining[0], f'{r.determining[1]:.2f}'))
        self.note.setText(' '.join(parts + list(self.network.notes)))
        return r

    def save(self, path=None):
        if self.run is None:
            return None
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, tr('Сохранить данные'), 'kinetics.csv', 'CSV (*.csv)')
        if not path:
            return None
        from azimuth.files import atomic_write

        header = ['t, s'] + list(self.network.labels)
        lines = [','.join(header)] + [','.join([f'{t:.6g}'] + [f'{v:.6g}' for v in row])
                                       for t, row in zip(self.run.times, self.run.c)]
        atomic_write(path, '\n'.join(lines) + '\n')
        return path
