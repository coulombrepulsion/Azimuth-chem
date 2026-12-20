"""«Кристалл → Структура и упаковка → Каналы для ионов…»: the largest sphere in the crystal and the largest sphere
passing along a, b, c (crystal_channels.channels) — whether an ion of a given radius migrates and along which axes.

§4 SPECIFICATION
    show(studio) -> ChannelsWindow | None; ChannelsWindow(parent, crystal): ionic (QComboBox: van der Waals / Shannon),
    mobile (QComboBox: — or an element taken out of the framework), radius (QDoubleSpinBox, Å, the ion), step
    (QComboBox); find() -> Channels | None (the table filled, or the reason in info); show_on_model() -> bool — the
    places the centre of the ion reaches on its path, a surface over the model (crystal_channels.reachable).
§7 TESTS tests/gui/test_gui_crystal.py::test_the_channels_of_a_crystal.
"""

from types import SimpleNamespace

from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.actions.voids_window import STEPS
from modules.compass.chemistry import crystal_channels as ch


class ChannelsWindow(QDialog):
    def __init__(self, parent, crystal, studio=None):
        super().__init__(parent)
        self.crystal, self.studio, self.result = crystal, studio, None
        self.setWindowTitle(tr('Каналы для ионов · ') + (crystal.title or 'CIF'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('Подвижный ион:')))
        self.mobile = QComboBox()
        self.mobile.addItem('—', '')
        for symbol in sorted({site.symbol for site in crystal.sites}):
            self.mobile.addItem(symbol, symbol)
        self.mobile.setToolTip(tr('Атомы этого элемента убираются из каркаса: по каналам движутся они сами'))
        row.addWidget(self.mobile)
        row.addWidget(QLabel(tr('Радиусы:')))
        self.ionic = QComboBox()
        self.ionic.addItem(tr('ван-дер-ваальсовы'), False)
        self.ionic.addItem(tr('ионные (Шеннон)'), True)
        row.addWidget(self.ionic)
        row.addWidget(QLabel(tr('Радиус иона:')))
        self.radius = QDoubleSpinBox()
        self.radius.setRange(0.1, 4.0)
        self.radius.setDecimals(2)
        self.radius.setSingleStep(0.05)
        self.radius.setSuffix(' Å')
        self.radius.setValue(1.0)
        row.addWidget(self.radius)
        self.mobile.currentIndexChanged.connect(self._ion)
        self.ionic.currentIndexChanged.connect(self._ion)
        row.addStretch(1)
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('Сетка:')))
        self.step = QComboBox()
        for value, name in STEPS:
            self.step.addItem(tr(name) + f' · {value:g} Å'.replace('.', ','), value)
        self.step.setCurrentIndex(1)
        row.addWidget(self.step)
        row.addStretch(1)
        row.addWidget(help_button(tr(
            'Ион проходит сквозь кристалл там, где его шар помещается между шарами атомов каркаса. Di — диаметр '
            'самого большого шара, который где-то помещается (самая большая полость); Df вдоль оси — диаметр самого '
            'большого шара, который проходит сквозь весь кристалл вдоль неё: его ограничивает самое узкое место пути '
            '(«окно» между полостями). Ион радиуса r проходит вдоль оси, если r ≤ Df/2. Подвижный ион убирается из '
            'каркаса — например Li в катоде литий-ионного аккумулятора. Для ионных кристаллов берите ионные радиусы '
            'Шеннона, для молекулярных и пористых — ван-дер-ваальсовы. Это геометрия: барьер миграции она не даёт, '
            'но показывает, есть ли путь вообще.')))
        row.addWidget(action_button(tr('Найти каналы'), self.find, 'voids'))
        layout.addLayout(row)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Ось'), 'Df, Å', tr('Ион проходит')])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        bottom.addWidget(action_button(tr('Показать путь иона на модели'), self.show_on_model, 'voids'))
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(640, 360)

    def _ion(self):
        symbol = self.mobile.currentData()
        if symbol:
            r = ch.ion_radius(self.crystal, symbol)
            if r:
                self.radius.setValue(r)
                self.ionic.blockSignals(True)
                self.ionic.setCurrentIndex(1)
                self.ionic.blockSignals(False)

    def find(self):
        mobile = [self.mobile.currentData()] if self.mobile.currentData() else []
        try:
            found = ch.channels(self.crystal, mobile, bool(self.ionic.currentData()), float(self.step.currentData()))
        except ValueError as exc:
            self.table.setRowCount(0)
            self.info.setText(str(exc))
            self.result = None
            return None
        self.result = found
        r = self.radius.value()
        self.table.setRowCount(3)
        for k, axis in enumerate('abc'):
            d = found.df[axis]
            for c, value in enumerate((axis, '—' if d is None else f'{d:.2f}',
                                       tr('да') if d is not None and d / 2 >= r - 1e-9 else tr('нет'))):
                self.table.setItem(k, c, QTableWidgetItem(value))
        axes = ch.passes(found, r)
        x, y, z = found.at
        text = tr('Di = {} Å — самая большая полость, центр ({}, {}, {}). ').format(
            f'{found.di:.2f}', f'{x:.3f}', f'{y:.3f}', f'{z:.3f}')
        text += (tr('Ион радиуса {} Å проходит вдоль {}.').format(f'{r:.2f}', ', '.join(axes)) if axes else
                 tr('Ион радиуса {} Å не проходит ни вдоль одной оси.').format(f'{r:.2f}'))
        radii = ', '.join(f'{s} {v:.2f}' for s, v in sorted(found.radii.items()))
        text += ' ' + tr('Радиусы каркаса, Å: {}.').format(radii)
        self.info.setText(text)
        return found


    def show_on_model(self):
        """The surface of the places the centre of the ion reaches on its way through the crystal
        (crystal_channels.reachable) over the model, as the voids; False when it passes nowhere."""
        if self.result is None:
            self.find()
        if self.result is None:
            return False
        r = self.radius.value()
        shown = show_path(self.studio, self.crystal, self.result, r)
        if shown is None:
            self.info.setText(tr('Ион радиуса {} Å не проходит — показывать нечего.').format(f'{r:.2f}'))
        return bool(shown)


def show_path(studio, crystal, found, r):
    """The surface of the places the centre of an ion of radius r reaches on its way through the crystal over the
    model of studio (crystal_channels.reachable); None when it passes nowhere, False when the model is not there."""
    import numpy as np

    from modules.compass.chemistry import crystal as cr
    from modules.compass.chemistry import crystal_field

    molecule = getattr(studio, 'molecule', None)
    if molecule is None or not getattr(molecule, 'atoms', None):
        return False
    field = ch.reachable(found, r)
    if not field.any():
        return None
    smooth = np.zeros(field.shape)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                smooth += np.roll(field, (i, j, k), axis=(0, 1, 2))
    rows = np.array(cr.main_part(crystal).cell.vectors(), dtype=float)
    title = tr('Путь иона · r = {} Å').format(f'{r:.2f}'.replace('.', ','))
    cube = crystal_field.model_cube(smooth / 27.0, rows, molecule, title, '')
    return bool(studio.surface_tool.show_surface(cube, 'void', SimpleNamespace(molecule=molecule), title=title))


def show(studio):
    shown = getattr(studio, 'crystal', None)
    crystal = shown[0] if isinstance(shown, tuple) and shown else shown
    if crystal is None:
        studio.notify(tr('Откройте файл CIF: «Файл → Открыть…».'), 6000)
        return None
    window = ChannelsWindow(studio if isinstance(studio, QWidget) else None, crystal, studio)
    studio._channels_window = window
    window.show()
    return window
