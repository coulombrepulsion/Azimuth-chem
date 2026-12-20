"""«Кристалл → Ячейка и решётка → Дефект в суперячейке…»: a vacancy, a substituted atom or an interstitial atom in a
supercell of the crystal shown (crystal_defects), opened as a crystal of its own for a calculation, and the formation
energy of the defect from the energies of the two calculations and the chemical potentials.

§4 SPECIFICATION
    show(studio) -> DefectsWindow | None; DefectsWindow(parent, crystal, studio): sizes (3 QSpinBox), kind (QComboBox
    of crystal_defects.KINDS), atom (QComboBox — the atoms of the cell), element (QLineEdit), position (3
    QDoubleSpinBox, fractions of the supercell); find_free() -> fractions; build() -> Defect | None (opened);
    e_defect, e_host, potentials (QLineEdit: «Na -1.30, K -1.03»), energy() -> eV | None.
§7 TESTS tests/gui/test_gui_crystal.py::test_a_defect_in_a_supercell.
"""

import re

from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QSpinBox, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_defects as cd

TITLES = {'vacancy': 'Вакансия', 'substitution': 'Замещение атома', 'interstitial': 'Атом в междоузлии'}


class DefectsWindow(QDialog):
    def __init__(self, parent, crystal, studio=None):
        super().__init__(parent)
        self.crystal, self.studio, self.made = crystal, studio, None
        self.setWindowTitle(tr('Дефект в суперячейке · ') + (crystal.title or 'CIF'))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        row = QHBoxLayout()
        self.sizes = []
        for name in 'abc':
            box = QSpinBox()
            box.setRange(1, 6)
            box.setValue(2)
            box.setPrefix(f'{name} × ')
            self.sizes.append(box)
            row.addWidget(box)
        row.addStretch(1)
        form.addRow(tr('Суперячейка:'), row)
        self.kind = QComboBox()
        for key in cd.KINDS:
            self.kind.addItem(tr(TITLES[key]), key)
        self.kind.currentIndexChanged.connect(lambda _: self.update_rows())
        form.addRow(tr('Дефект:'), self.kind)
        self.atom = QComboBox()
        self.cell = cr.unit_cell(crystal)
        for k, (symbol, fx, fy, fz, label) in enumerate(self.cell):
            self.atom.addItem(f'{k + 1}. {label} ({fx:.3f}, {fy:.3f}, {fz:.3f})', k)
        form.addRow(tr('Атом ячейки:'), self.atom)
        self.element = QLineEdit()
        self.element.setPlaceholderText('K')
        form.addRow(tr('Элемент:'), self.element)
        place = QHBoxLayout()
        self.position = []
        for _ in range(3):
            box = QDoubleSpinBox()
            box.setRange(0.0, 0.9999)
            box.setDecimals(4)
            box.setSingleStep(0.0125)
            self.position.append(box)
            place.addWidget(box)
        place.addWidget(action_button(tr('Самое свободное место'), self.find_free, 'search'))
        self.position_row = QWidget()
        self.position_row.setLayout(place)
        place.setContentsMargins(0, 0, 0, 0)
        form.addRow(tr('Положение (доли суперячейки):'), self.position_row)
        layout.addLayout(form)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        buttons = QHBoxLayout()
        buttons.addWidget(help_button(tr(
            'Дефект считают в суперячейке, достаточно большой, чтобы он не видел свои периодические копии (8–12 Å '
            'между ними; проверка — энергия перестаёт меняться с размером). Атом ячейки — его место в первой ячейке '
            'суперячейки. Кристалл с дефектом открывается отдельно, в группе P 1: его геометрию оптимизируют тем же '
            'методом, что и кристалл без дефекта.')))
        buttons.addWidget(action_button(tr('Открыть кристалл с дефектом'), self.build, 'file-open'))
        buttons.addStretch(1)
        layout.addLayout(buttons)
        energy = QGroupBox(tr('Энергия образования'))
        rows = QFormLayout(energy)
        self.e_defect, self.e_host, self.potentials = QLineEdit(), QLineEdit(), QLineEdit()
        self.e_defect.setPlaceholderText(tr('эВ, суперячейка с дефектом'))
        self.e_host.setPlaceholderText(tr('эВ, та же суперячейка без дефекта'))
        self.potentials.setPlaceholderText('Na -1.30, K -1.03')
        self.potentials.setToolTip(tr('Химический потенциал μ каждого добавленного или убранного элемента, эВ на атом: '
                                      'энергия атома в его простом веществе (металл, ½ O₂…) тем же методом'))
        rows.addRow(tr('E(с дефектом):'), self.e_defect)
        rows.addRow(tr('E(без дефекта):'), self.e_host)
        rows.addRow(tr('μ элементов:'), self.potentials)
        self.result = QLabel()
        self.result.setWordWrap(True)
        rows.addRow(self.result)
        for field in (self.e_defect, self.e_host, self.potentials):
            field.editingFinished.connect(self.energy)
        layout.addWidget(energy)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.update_rows()
        self.resize(620, 480)

    def n(self):
        return tuple(box.value() for box in self.sizes)

    def update_rows(self):
        key = self.kind.currentData()
        self.atom.setEnabled(key != 'interstitial')
        self.element.setEnabled(key != 'vacancy')
        self.position_row.setEnabled(key == 'interstitial')
        return key

    def find_free(self):
        point, gap = cd.free_point(self.crystal)
        n = self.n()
        for box, x, k in zip(self.position, point, n):
            box.setValue(round(x / k, 4))
        self.info.setText(tr('Самое свободное место ячейки: ({}), до ближайшего атома {} Å.').format(
            ', '.join(f'{x:.3f}' for x in point), f'{gap:.2f}'))
        return tuple(box.value() for box in self.position)

    def build(self):
        n = self.n()
        site = self.atom.currentData() * n[0] * n[1] * n[2]  # the atom in the first cell of the supercell
        try:
            self.made = cd.make(self.crystal, n, self.kind.currentData(), site, self.element.text(),
                                tuple(box.value() for box in self.position))
        except ValueError as exc:
            self.info.setText(str(exc))
            return None
        self.info.setText(tr('{}: {} атомов в суперячейке {}.').format(
            self.made.note, len(self.made.crystal.sites), '×'.join(map(str, n))))
        if self.studio is not None:
            from modules.compass.chemistry import surface

            name = re.sub(r'[^\w.-]+', '_', self.made.crystal.title) + '.cif'
            self.studio.crystal_tool.open_crystal_text(surface.write_cif(self.made.crystal), name)
        self.energy()
        return self.made

    def energy(self):
        if self.made is None:
            self.result.setText(tr('Сначала постройте кристалл с дефектом.'))
            return None
        try:
            e_defect = float(self.e_defect.text().replace(',', '.'))
            e_host = float(self.e_host.text().replace(',', '.'))
        except ValueError:
            self.result.setText(tr('Δn: {}. Впишите энергии двух расчётов в эВ.').format(self._changes()))
            return None
        potentials = {}
        for name, value in re.findall(r'([A-Z][a-z]?)\s*[=:]?\s*(-?\d+(?:[.,]\d+)?)', self.potentials.text()):
            potentials[name] = float(value.replace(',', '.'))
        try:
            found = cd.formation_energy(e_defect, e_host, self.made.changes, potentials)
        except ValueError as exc:
            self.result.setText(str(exc))
            return None
        self.result.setText(tr('E_f = E(дефект) − E(без дефекта) − Σ Δn·μ = {} эВ (Δn: {}).').format(
            f'{found:.3f}', self._changes()))
        return found

    def _changes(self):
        return ', '.join(f'{element} {dn:+d}' for element, dn in self.made.changes.items())


def show(studio):
    shown = getattr(studio, 'crystal', None)
    crystal = shown[0] if isinstance(shown, tuple) and shown else shown
    if crystal is None:
        studio.notify(tr('Откройте файл CIF: «Файл → Открыть…».'), 6000)
        return None
    window = DefectsWindow(studio if isinstance(studio, QWidget) else None, crystal, studio)
    studio._defects_window = window
    window.show()
    return window
