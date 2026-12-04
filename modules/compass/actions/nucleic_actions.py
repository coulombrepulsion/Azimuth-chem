"""Compass: «Правка → Геометрия → Построить нуклеиновую кислоту…» — DNA (B form) or RNA (A form) from a sequence,
one strand or the double helix (modules/compass/chemistry/nucleic.py). The structure replaces the one shown (after
confirm_replace, as the peptide); with charged phosphates their charge (−1 each) and multiplicity 1 go to the fields
of the tab, as the charge of a coordination centre."""

from dataclasses import dataclass
from typing import Callable

from PySide6.QtGui import QAction

from azimuth.i18n import tr


@dataclass(frozen=True)
class NucleicPort:
    parent: object  # of the action and the dialog
    error: Callable[[Exception], None]
    confirm_replace: Callable[[], bool]
    edit_structure: Callable[[object, str], None]
    set_state: Callable[[int, int], None]  # charge, multiplicity


class NucleicTool:
    def __init__(self, port):
        self.port = port
        self.action = QAction(tr('Построить нуклеиновую кислоту…'), port.parent)
        self.action.setToolTip(tr('ДНК (B-форма) или РНК (A-форма) по последовательности 5′ → 3′: одна цепь или '
                                  'двойная спираль с комплементарной цепью'))
        self.action.triggered.connect(lambda *_: self.dialog())

    def dialog(self, values=None):
        """values = (sequence, kind, double, neutral) without the window — the tests."""
        from modules.compass.chemistry import nucleic

        if values is None:
            values = self._ask(nucleic)
            if values is None:
                return None
        if not self.port.confirm_replace():
            return None
        try:
            built = nucleic.build(*values)
        except ValueError as exc:
            self.port.error(exc)
            return None
        molecule = built.molecule
        kind = tr(nucleic.KINDS[values[1]][3])
        shape = (tr('двойная спираль, пар оснований: {}').format(built.pairs) if built.pairs
                 else tr('одна цепь'))
        ends = (tr('фосфаты нейтральные (P–OH)') if values[3]
                else tr('фосфаты заряжены, заряд {}').format(built.charge))
        self.port.edit_structure(molecule, tr('{}: {}; {}; концы 5′-OH и 3′-OH. Геометрия — по кристаллическим '
                                             'структурам, её стоит оптимизировать.').format(kind, shape, ends))
        self.port.set_state(built.charge, 1)  # after the structure, as the coordination centre: an even count
        return built

    def _ask(self, nucleic):
        from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit

        box = QDialog(self.port.parent)
        box.setWindowTitle(tr('Построить нуклеиновую кислоту'))
        form = QFormLayout(box)
        sequence = QLineEdit('CGCGAATTCGCG')
        sequence.setToolTip(tr('Буквы A, C, G, T (ДНК) или A, C, G, U (РНК); пробелы и цифры пропускаются'))
        form.addRow(tr('Последовательность (5′ → 3′):'), sequence)
        kind = QComboBox()
        for key, (_, _, _, title) in nucleic.KINDS.items():
            kind.addItem(tr(title), key)
        form.addRow(tr('Тип:'), kind)
        double = QCheckBox(tr('Двойная спираль (с комплементарной цепью)'))
        double.setChecked(True)
        form.addRow(double)
        charged = QCheckBox(tr('Заряженные фосфаты (−1 каждый)'))
        charged.setToolTip(tr('Без флажка на каждом фосфате атом H — молекула нейтральна'))
        form.addRow(charged)
        note = QLabel(tr('Шаг спирали и сахарофосфатный остов — по кристаллам 1BNA (ДНК) и 1SDR (РНК), пары '
                         'Уотсона–Крика с водородными связями 2,9 Å. До {} оснований в цепи.').format(
            nucleic.MAX_LENGTH))
        note.setWordWrap(True)
        form.addRow(note)

        def follow():  # T and U swap when the kind changes
            text = sequence.text()
            sequence.setText(text.replace('T', 'U').replace('t', 'u') if kind.currentData() == 'rna'
                             else text.replace('U', 'T').replace('u', 't'))

        kind.currentIndexChanged.connect(lambda *_: follow())
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(box.accept)
        buttons.rejected.connect(box.reject)
        form.addRow(buttons)
        if box.exec() != QDialog.DialogCode.Accepted:
            return None
        return sequence.text(), kind.currentData(), double.isChecked(), not charged.isChecked()
