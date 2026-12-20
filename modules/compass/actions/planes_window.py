"""«Кристалл → Плоскости (hkl) в ячейке…»: the lattice planes of a reflection drawn in the block shown
(lattice_planes), their spacing and the line of the powder pattern — as the hkl planes of Mercury; below, the slice
of the crystal between two such planes (crystal_slice, as «Slicing» of Mercury).

§4 SPECIFICATION
    show(studio, cut=False) -> PlanesWindow | None (cut: the slice shown at once); PlanesWindow(parent, crystal,
    studio): hkl() -> (h, k, l); update_info() -> text; show_planes() / clear(); start, thickness (Å), whole;
    block() -> n of the block shown, at least 2 × 2 × 2; suggest() puts one spacing in the middle of the block;
    show_slice() -> crystal_slice.Slice | None.
§7 TESTS tests/gui/test_gui_crystal.py::test_lattice_planes_in_the_cell, ::test_a_slice_between_planes.
"""

from math import asin, degrees

from PySide6.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout,
                               QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import crystal_slice, lattice_planes, powder


class PlanesWindow(QDialog):
    def __init__(self, parent, crystal, studio=None, hkl=(1, 0, 0)):
        super().__init__(parent)
        self.crystal, self.studio = crystal, studio
        self.setWindowTitle(tr('Плоскости (hkl) · ') + (crystal.title or 'CIF'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('Индексы Миллера:')))
        self.boxes = []
        for name, value in zip('hkl', hkl):
            box = QSpinBox()
            box.setRange(-6, 6)
            box.setValue(value)
            box.setPrefix(name + ' = ')
            box.valueChanged.connect(lambda _: self.update_info())
            box.valueChanged.connect(lambda _: self.suggest())
            self.boxes.append(box)
            row.addWidget(box)
        row.addStretch(1)
        layout.addLayout(row)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        cut = QHBoxLayout()
        cut.addWidget(QLabel(tr('Срез: от')))
        self.start = QDoubleSpinBox()
        self.start.setRange(-500.0, 500.0)
        self.start.setDecimals(2)
        self.start.setSuffix(' Å')
        self.start.setToolTip(tr('Глубина первой плоскости среза от плоскости (hkl) через начало ячейки'))
        cut.addWidget(self.start)
        cut.addWidget(QLabel(tr('толщина')))
        self.thickness = QDoubleSpinBox()
        self.thickness.setRange(0.1, 50.0)
        self.thickness.setDecimals(2)
        self.thickness.setSingleStep(0.5)
        self.thickness.setSuffix(' Å')
        cut.addWidget(self.thickness)
        self.whole = QCheckBox(tr('целые молекулы'))
        self.whole.setToolTip(tr('Молекула попадает в срез целиком, если в нём её центр'))
        cut.addWidget(self.whole)
        cut.addStretch(1)
        cut.addWidget(action_button(tr('Показать срез'), self.show_slice, 'eye'))
        layout.addLayout(cut)
        try:
            self.lines = powder.pattern(crystal, powder.CU, 2.0, 170.0)
        except ValueError:
            self.lines = ()
        # the explanation behind «?» (help_button), not on the page
        note = tr('Плоскости h x + k y + l z = m (x, y, z — доли ячейки, m — целые) делят ячейку на |h|, |k|, |l| '
                  'частей вдоль a, b, c; расстояние между соседними — d отражения hkl в законе Брэгга '
                  'λ = 2d sin θ. Двойной щелчок по линии дифрактограммы показывает её плоскости здесь же. Срез оставляет на '
                  'модели атомы блока между двумя такими плоскостями на заданной глубине: слой слоистого кристалла, '
                  'лист молекул с водородными связями, грань (hkl) изнутри.')
        bottom = QHBoxLayout()
        bottom.addWidget(help_button(note))
        bottom.addWidget(action_button(tr('Показать на модели'), self.show_planes, 'eye'))
        bottom.addWidget(action_button(tr('Убрать плоскости'), self.clear, 'remove'))
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.update_info()
        self.suggest()
        self.resize(600, 250)

    def hkl(self):
        return tuple(box.value() for box in self.boxes)

    def update_info(self):
        hkl = self.hkl()
        if not any(hkl):
            self.info.setText(tr('Индексы Миллера (0 0 0) не задают плоскость.'))
            return self.info.text()
        d = lattice_planes.spacing(self.crystal.cell, hkl)
        text = tr('d = {} Å').format(f'{d:.4f}')
        q = powder.CU / (2 * d)
        if q < 1:
            text += ' · ' + tr('2θ (Cu Kα₁) = {}°').format(f'{2 * degrees(asin(q)):.3f}')
        line = next((x for x in self.lines if abs(x.d - d) < 1e-5), None)
        if line is not None:
            text += ' · ' + tr('линия дифрактограммы {}, I = {} %').format(
                ' '.join(str(x) for x in line.hkl), f'{line.intensity:.1f}')
        elif q < 1:
            text += ' · ' + tr('отражения нет: погасание группы или атомы гасят его (F = 0)')
        self.info.setText(text)
        return text

    def block(self):
        shown = getattr(self.studio, 'crystal', None)
        n = tuple(shown[1]) if isinstance(shown, tuple) and len(shown) > 1 and len(shown[1]) == 3 else (1, 1, 1)
        return tuple(max(2, int(k)) for k in n)

    def suggest(self):
        """0.9 d around the middle of the block: one layer between two neighbouring planes, its edges away from the
        atoms that sit on the planes themselves."""
        hkl = self.hkl()
        if not any(hkl):
            return
        d = min(50.0, lattice_planes.spacing(self.crystal.cell, hkl))
        least, greatest = crystal_slice.depths(self.crystal, hkl, self.block())
        self.thickness.setValue(round(0.9 * d, 2))
        self.start.setValue(round((least + greatest) / 2 - 0.45 * d, 2))

    def show_slice(self):
        if self.studio is None:
            return None
        return self.studio.crystal_tool.build_slice(self.crystal, self.hkl(), self.start.value(),
                                                    self.thickness.value(), self.block(), self.whole.isChecked())

    def show_planes(self):
        if self.studio is None:
            return None
        return self.studio.crystal_tool.show_lattice_planes(self.hkl())

    def clear(self):
        if self.studio is not None:
            self.studio.crystal_tool.show_lattice_planes(None)


def show(studio, cut=False):
    shown = getattr(studio, 'crystal', None)
    crystal = shown[0] if isinstance(shown, tuple) and shown else shown
    if crystal is None:
        studio.notify(tr('Откройте файл CIF: «Файл → Открыть…».'), 6000)
        return None
    window = PlanesWindow(studio if isinstance(studio, QWidget) else None, crystal, studio)
    studio._planes_window = window
    window.show()
    if cut:
        window.show_slice()
    else:
        window.show_planes()
    return window
