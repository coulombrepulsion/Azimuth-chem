"""«Кристалл → Ячейка и решётка → Адсорбция на поверхности…»: the adsorption sites of the slab shown
(crystal_adsorption) — top, bridge, the hollows fcc, hcp and four-fold — an atom or a small molecule put over the one
chosen and opened as a crystal for a calculation, and the adsorption energy from the energies of three calculations.

§4 SPECIFICATION
    show(studio) -> AdsorptionWindow | None (a slab: the one built by «Поверхность (hkl)» or a crystal whose cell is a
    slab); AdsorptionWindow(parent, slab, studio): site (QComboBox of crystal_adsorption.sites), adsorbate (editable
    QComboBox), height (QDoubleSpinBox, 0 — by the covalent radii); build() -> Crystal | None (opened); e_total, e_slab,
    e_adsorbate (QLineEdit, eV), energy() -> eV | None.
§7 TESTS tests/gui/test_gui_files.py::test_adsorption_on_a_slab.
"""

import re

from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import crystal_adsorption as ca

KINDS = {'top': 'над атомом (top)', 'bridge': 'мостик (bridge)', 'hollow-fcc': 'ямка fcc', 'hollow-hcp': 'ямка hcp',
         'hollow-4': 'ямка из четырёх атомов'}


class AdsorptionWindow(QDialog):
    def __init__(self, parent, slab, studio=None):
        super().__init__(parent)
        self.slab, self.studio, self.made = slab, studio, None
        self.setWindowTitle(tr('Адсорбция на поверхности · ') + (slab.title or 'CIF'))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.site = QComboBox()
        self.sites = ca.sites(slab)
        for k, s in enumerate(self.sites):
            self.site.addItem(f'{tr(KINDS[s.kind])} · {s.label.split(" ", 1)[1]}', k)
        form.addRow(tr('Место:'), self.site)
        self.adsorbate = QComboBox()
        self.adsorbate.setEditable(True)
        self.adsorbate.addItems(['CO', 'O', 'H', 'N', 'OH', 'H2O', 'NO', 'NH3'])
        self.adsorbate.setToolTip(tr('Атом (символ элемента) или молекула: {}').format(', '.join(ca.ADSORBATES)))
        form.addRow(tr('Адсорбат:'), self.adsorbate)
        self.height = QDoubleSpinBox()
        self.height.setRange(0.0, 5.0)
        self.height.setDecimals(2)
        self.height.setSingleStep(0.1)
        self.height.setSuffix(' Å')
        self.height.setSpecialValueText(tr('по радиусам'))
        form.addRow(tr('Высота над плоскостью:'), self.height)
        layout.addLayout(form)
        self.info = QLabel(tr('Мест: {}.').format(len(self.sites)))
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        buttons = QHBoxLayout()
        buttons.addWidget(help_button(tr(
            'Места ищутся на верхней грани пластины: над атомом, между двумя, в ямке из трёх (fcc — под ней нет атома '
            'второго слоя, hcp — есть) или четырёх атомов. Атом адсорбата, который связывается, ставится на сумму '
            'ковалентных радиусов от атомов места, молекула — вертикально. Пластина с адсорбатом открывается отдельно '
            '(P 1): её оптимизируют, закрепив нижние слои. Чтобы копии адсорбата не видели друг друга, берите ячейку '
            'пластины 2 × 2 или больше («Поверхность (hkl)»).')))
        buttons.addWidget(action_button(tr('Открыть пластину с адсорбатом'), self.build, 'file-open'))
        buttons.addStretch(1)
        layout.addLayout(buttons)
        energy = QGroupBox(tr('Энергия адсорбции'))
        rows = QFormLayout(energy)
        self.e_total, self.e_slab, self.e_adsorbate = QLineEdit(), QLineEdit(), QLineEdit()
        for field, place in ((self.e_total, 'эВ, пластина с адсорбатом'), (self.e_slab, 'эВ, та же пластина'),
                             (self.e_adsorbate, 'эВ, адсорбат в такой же ячейке')):
            field.setPlaceholderText(tr(place))
            field.editingFinished.connect(self.energy)
        rows.addRow(tr('E(пластина + адсорбат):'), self.e_total)
        rows.addRow(tr('E(пластина):'), self.e_slab)
        rows.addRow(tr('E(адсорбат):'), self.e_adsorbate)
        self.result = QLabel()
        self.result.setWordWrap(True)
        rows.addRow(self.result)
        layout.addWidget(energy)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(600, 440)

    def build(self):
        if not self.sites:
            self.info.setText(tr('На грани не нашлось мест.'))
            return None
        site = self.sites[self.site.currentData()]
        try:
            self.made, distance = ca.place(self.slab, site, self.adsorbate.currentText(), self.height.value() or None)
        except ValueError as exc:
            self.info.setText(str(exc))
            return None
        self.info.setText(tr('{}: до атомов места {} Å, атомов в ячейке {}.').format(
            self.made.title, f'{distance:.2f}', len(self.made.sites)))
        if self.studio is not None:
            from modules.compass.chemistry import surface

            name = re.sub(r'[^\w.-]+', '_', self.made.title) + '.cif'
            self.studio.crystal_tool.open_crystal_text(surface.write_cif(self.made), name)
        return self.made

    def energy(self):
        try:
            values = [float(f.text().replace(',', '.')) for f in (self.e_total, self.e_slab, self.e_adsorbate)]
        except ValueError:
            self.result.setText(tr('Впишите энергии трёх расчётов в эВ.'))
            return None
        found = ca.adsorption_energy(*values)
        self.result.setText(tr('E_ads = E(пластина + адсорбат) − E(пластина) − E(адсорбат) = {} эВ ({}).').format(
            f'{found:.3f}', tr('связывается') if found < 0 else tr('не связывается')))
        return found


def show(studio):
    slab = getattr(studio, 'slab', None)
    if slab is None:
        shown = getattr(studio, 'crystal', None)
        slab = shown[0] if isinstance(shown, tuple) and shown else shown
    if slab is None:
        studio.notify(tr('Постройте пластину: «Поверхность (hkl)» в панели «Кристалл».'), 6000)
        return None
    try:
        ca.sites(slab)
    except ValueError as exc:
        studio.notify(str(exc), 8000)
        return None
    window = AdsorptionWindow(studio if isinstance(studio, QWidget) else None, slab, studio)
    studio._adsorption_window = window
    window.show()
    return window
