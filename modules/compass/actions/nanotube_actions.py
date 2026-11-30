"""Compass: «Правка → Геометрия → Нанотрубка…» — a single-walled carbon nanotube by (n, m)
(modules/compass/chemistry/nanotube.py): an open tube with hydrogens on its ends as the structure shown (after
confirm_replace, as the peptide), or the periodic tube opened as a crystal (P 1, vacuum around it) for Quantum
ESPRESSO and CP2K.

§4 SPECIFICATION
    NanotubePort(parent, error, confirm_replace, edit_structure, open_crystal(text, name)); NanotubeTool(port).action;
    dialog(values=None) -> Molecule | Crystal | None, values = (n, m, cells, periodic) without the window — the tests.
§7 TESTS tests/gui/test_gui_compass.py::test_nanotube_builder.
"""

from dataclasses import dataclass
from typing import Callable

from PySide6.QtGui import QAction

from azimuth.i18n import tr

KINDS = {'armchair': 'кресло', 'zigzag': 'зигзаг', 'chiral': 'хиральная'}


@dataclass(frozen=True)
class NanotubePort:
    parent: object
    error: Callable[[Exception], None]
    confirm_replace: Callable[[], bool]
    edit_structure: Callable[[object, str], None]
    open_crystal: Callable[[str, str], object]


def describe(n, m):
    """«(10, 0): зигзаг, D = 7,83 Å, полупроводник; период 4,26 Å, 40 атомов, угол 0,0°»."""
    from modules.compass.chemistry import nanotube

    i = nanotube.info(n, m)
    return tr('({}, {}): {}, D = {} Å, {}; период {} Å, {} атомов, хиральный угол {}°').format(
        n, m, tr(KINDS[i.kind]), f'{i.diameter:.2f}', tr('металл') if i.metallic else tr('полупроводник'),
        f'{i.period:.2f}', i.atoms, f'{i.angle:.1f}')


class NanotubeTool:
    def __init__(self, port):
        self.port = port
        self.action = QAction(tr('Нанотрубка…'), port.parent)
        self.action.setToolTip(tr('Одностенная углеродная нанотрубка по индексам (n, m): открытая, с водородами на '
                                  'концах, или периодическая — как кристалл'))
        self.action.triggered.connect(lambda *_: self.dialog())

    def dialog(self, values=None):
        from modules.compass.chemistry import nanotube, surface

        if values is None:
            values = self._ask()
            if values is None:
                return None
        n, m, cells, periodic = values
        try:
            if periodic:
                crystal = nanotube.periodic(n, m, cells)
            else:
                if not self.port.confirm_replace():
                    return None
                molecule = nanotube.build(n, m, cells)
        except ValueError as exc:
            self.port.error(exc)
            return None
        if periodic:
            self.port.open_crystal(surface.write_cif(crystal), f'CNT_{n}_{m}.cif')
            return crystal
        self.port.edit_structure(molecule, describe(n, m) + '. ' + tr(
            'Концы — водороды на атомах с двумя соседями; геометрию стоит оптимизировать (UFF или xtb).'))
        return molecule

    def _ask(self):
        from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QSpinBox

        box = QDialog(self.port.parent)
        box.setWindowTitle(tr('Нанотрубка'))
        form = QFormLayout(box)
        n, m, cells = QSpinBox(), QSpinBox(), QSpinBox()
        n.setRange(3, 30)
        n.setValue(6)
        m.setRange(0, 30)
        m.setValue(6)
        cells.setRange(1, 40)
        cells.setValue(4)
        form.addRow('n:', n)
        form.addRow('m:', m)
        form.addRow(tr('Периодов вдоль оси:'), cells)
        periodic = QCheckBox(tr('Периодическая — открыть как кристалл'))
        periodic.setToolTip(tr('Ячейка вдоль оси трубки, вокруг — 10 Å вакуума: для Quantum ESPRESSO и CP2K'))
        form.addRow(periodic)
        info = QLabel()
        info.setWordWrap(True)
        form.addRow(info)

        def update():
            m.setMaximum(n.value())
            info.setText(describe(n.value(), m.value()))

        n.valueChanged.connect(lambda _: update())
        m.valueChanged.connect(lambda _: update())
        update()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(box.accept)
        buttons.rejected.connect(box.reject)
        form.addRow(buttons)
        if box.exec() != QDialog.DialogCode.Accepted:
            return None
        return n.value(), m.value(), cells.value(), periodic.isChecked()
