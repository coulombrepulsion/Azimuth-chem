"""The task «Своя» of Sextant (0.353.0): the main task and the properties computed with it, in one input file.

§1 PURPOSE
    The owner, 2026-12-07: «в задачи добавить вариант "Своя", где можно настроить под себя основные и дополнительные
    задачи». One calculation of ORCA does an optimization (or a transition state, or an energy) and, at its last
    geometry, the frequencies, NMR and the polarizability; with an energy also a TD-DFT spectrum and the stability of the
    SCF (azimuth/core.py CUSTOM_*, task_keywords, core_orca.orca_input).
§2 RULES
    1. The main task — a list (CUSTOM_MAINS); the extras — switches (CUSTOM_EXTRAS) in two columns.
    2. TD-DFT and the stability (CUSTOM_ENERGY_ONLY) are off and disabled unless the main task is the energy: ORCA
       would optimize the excited state, and checks the stability of a single point only.
    3. The row stands under «Задача» in the card (setup_rows: FIXED), shown only for «Своя»; the fields of its
       main task and extras show below it (inputs.custom_options).
§4 SPECIFICATION
    CustomTask(QWidget): main (QComboBox), boxes {key: QCheckBox}; changed — a signal; values() -> (main, 'a,b');
    set_values(main, extras); extras() -> tuple.
§7 TESTS tests/gui/test_gui_sextant_setup.py::test_the_custom_task_builds_its_input.
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QVBoxLayout, QWidget

from azimuth.core import CUSTOM_ENERGY_ONLY, CUSTOM_EXTRAS, CUSTOM_MAINS
from azimuth.i18n import tr

SHORT = {'freq': 'Частоты', 'nmr': 'ЯМР', 'polar': 'Поляризуемость', 'tddft': 'TD-DFT (UV-Vis)',
         'stability': 'Устойчивость SCF'}


class CustomTask(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(6)
        self.main = QComboBox()
        for key, title in CUSTOM_MAINS.items():
            self.main.addItem(tr(title), key)
        self.main.setCurrentIndex(self.main.findData('opt'))
        self.main.setToolTip(tr('Основная задача «Своей»: что делается с геометрией'))
        column.addWidget(self.main)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        self.boxes = {}
        for k, key in enumerate(CUSTOM_EXTRAS):
            box = QCheckBox(tr(SHORT[key]))
            box.setToolTip(tr(CUSTOM_EXTRAS[key]) + ('' if key not in CUSTOM_ENERGY_ONLY else
                                                     tr(' — только с основной задачей «Энергия»')))
            box.toggled.connect(lambda *_: self.changed.emit())
            grid.addWidget(box, k // 2, k % 2)
            self.boxes[key] = box
        self.boxes['freq'].setChecked(True)
        column.addLayout(grid)
        self.main.currentIndexChanged.connect(lambda *_: self._follow())
        self._follow()

    def _follow(self):
        energy = self.main.currentData() == 'energy'
        for key in CUSTOM_ENERGY_ONLY:
            box = self.boxes[key]
            box.setEnabled(energy)
            if not energy and box.isChecked():
                box.setChecked(False)
        self.changed.emit()

    def extras(self):
        return tuple(k for k, box in self.boxes.items() if box.isChecked())

    def values(self):
        return self.main.currentData() or 'opt', ','.join(self.extras())

    def set_values(self, main, extras):
        chosen = {k.strip() for k in str(extras or '').split(',')}
        blocked = [w.blockSignals(True) for w in (self, self.main, *self.boxes.values())]
        try:
            self.main.setCurrentIndex(max(0, self.main.findData(main)))
            energy = self.main.currentData() == 'energy'
            for key, box in self.boxes.items():
                box.setEnabled(energy or key not in CUSTOM_ENERGY_ONLY)
                box.setChecked(key in chosen and box.isEnabled())
        finally:
            for w, was in zip((self, self.main, *self.boxes.values()), blocked):
                w.blockSignals(was)
        return self.values()
