"""«Инструменты → Объём и площадь поверхности…»: the volume and the areas of the molecule, and the area open to the
solvent atom by atom — how much of a metal its ligands leave open (molecular_size.py).

§2 ALGORITHM
    The radius of the probe (1.4 Å — water) is chosen in the window; the areas of the atoms are counted again at once,
    the volume does not depend on it. Rows of the table chosen — the atoms are selected on the model, and atoms selected
    on the model — in the table; the line under it sums the chosen ones. The window follows the model: another
    molecule or a geometry changed is counted again when the window is entered or an atom is picked.
§4 SPECIFICATION
    show_molecular_size(self) -> SizeWindow | None (one at a time; a method of StructureTool); text_of(molecule, size,
    probe) -> text;
    SizeWindow: probe, table, summary, total; count(), chosen() -> [index of atoms], chosen_text(), save_csv(target).
§7 TESTS tests/gui/test_gui_compass_tools.py::test_the_open_area_of_the_atoms.
"""

from math import pi

from PySide6.QtCore import QEvent, QItemSelectionModel, Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from azimuth.i18n import tr
from azimuth.ui_windows import help_button
from modules.compass.chemistry import molecular_size

MANY = 150  # atoms: above it the counting takes long enough to be seen and goes in a thread
HEADERS = ('Атом', 'Радиус, Å', 'SASA, Å²', 'Открыто, %')


def _doubts(molecule):
    lines = []
    unknown, rough = molecular_size.missing(molecule), molecular_size.rough(molecule)
    if unknown:
        lines.append(tr('Радиуса нет, взято 1,8 Å: {}.').format(', '.join(unknown)))
    if rough:
        lines.append(tr('Радиус — грубая оценка: {}.').format(', '.join(rough)))
    return lines


def _note():
    return tr('Радиусы Ван-дер-Ваальса — Бонди (1964); f-элементов и тех, кого у него нет, — Альвареса (2013). Объём — '
              'по сетке 0,1 Å, площади — 960 точек на атом (Шрейк — Рапли).')


def text_of(molecule, size, probe):
    shown = f'{probe:g}'.replace('.', ',')
    return '\n'.join([
        tr('Ван-дер-ваальсов объём: ') + f'{size["volume"]:.1f} Å³',
        tr('Площадь ван-дер-ваальсовой поверхности: ') + f'{size["area"]:.1f} Å²',
        tr('Площадь, доступная растворителю (зонд {} Å): ').format(shown) + f'{size["sasa"]:.1f} Å²',
        tr('Эффективный диаметр (шар того же объёма): ') + f'{size["diameter"]:.2f} Å', *_doubts(molecule), '',
        _note()])


def show_molecular_size(self):
    old = getattr(self, '_size_box', None)
    if old is not None:
        old.show()
        old.raise_()
        old.follow()
        return old
    if not self.w.molecule.atoms:
        return None
    box = SizeWindow(self.w)
    self._size_box = box
    box.finished.connect(lambda *_: setattr(self, '_size_box', None))
    box.show()
    return box


class _Number(QTableWidgetItem):
    def __init__(self, value, text):
        super().__init__(text)
        self.value = value
        self.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def __lt__(self, other):
        return self.value < other.value


class SizeWindow(QDialog):
    def __init__(self, port):
        super().__init__(port.widget)
        self.port, self.molecule, self.size, self.areas = port, None, None, []
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(tr('Объём и площадь поверхности'))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)
        line = QHBoxLayout()
        line.addWidget(QLabel(tr('Радиус зонда, Å')))
        self.probe = QDoubleSpinBox()
        self.probe.setRange(0.0, 6.0)
        self.probe.setSingleStep(0.1)
        self.probe.setDecimals(2)
        self.probe.setValue(molecular_size.WATER)
        self.probe.setKeyboardTracking(False)
        line.addWidget(self.probe)
        line.addWidget(help_button(tr(
            'Зонд — шар, которым обкатывают молекулу: 1,4 Å — вода. Для другого растворителя возьмите радиус его '
            'молекулы: чем он больше, тем меньше щелей ему доступно.\n\n«Открыто» — доля сферы атома (его радиус '
            'плюс зонд), до которой зонд достаёт: 0 % — атом закрыт соседями, 100 % — атом без соседей.\n\n')
            + _note(), tr('Как считается площадь')))
        line.addStretch(1)
        lay.addLayout(line)
        self.summary = QLabel('')
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.summary)
        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels([tr(h) for h in HEADERS])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        lay.addWidget(self.table, 1)
        self.total = QLabel('')
        self.total.setWordWrap(True)
        lay.addWidget(self.total)
        line = QHBoxLayout()
        line.addStretch(1)
        save, close = QPushButton(tr('Сохранить CSV…')), QPushButton(tr('Закрыть'))
        line.addWidget(save)
        line.addWidget(close)
        lay.addLayout(line)
        self.probe.valueChanged.connect(lambda *_: self.count())
        self.table.itemSelectionChanged.connect(self._to_model)
        port.viewer.selectionChanged.connect(self._from_model)
        save.clicked.connect(lambda: self.save_csv())
        close.clicked.connect(self.close)
        self.resize(460, 560)
        self.count()

    # -- the counting ------------------------------------------------------------------------------------------------
    def follow(self):
        """Count again when the model is another one. -> whether it was."""
        now = self.port.molecule
        if self.molecule is not None and now.atoms == self.molecule.atoms:
            return False
        self.count()
        return True

    def count(self):
        molecule, probe = self.port.molecule, self.probe.value()
        self.areas = []
        if not any(a.symbol != 'X' for a in molecule.atoms):
            self.molecule, self.size = molecule, None
            self.fill()
            return
        same = self.size is not None and self.molecule is not None and molecule.atoms == self.molecule.atoms

        def work(step=None):
            areas = molecular_size.atom_areas(molecule, probe)
            size = dict(self.size) if same else molecular_size.size(molecule, probe=probe)
            size['sasa'] = sum(a.area for a in areas)
            return areas, size

        self.molecule = molecule
        if len(molecule.atoms) > MANY:
            from azimuth.tasks import run_waiting

            try:
                self.areas, self.size = run_waiting(self, tr('Объём и площадь поверхности'), work)
            except InterruptedError:
                self.size = None
        else:
            self.areas, self.size = work()
        self.fill()

    def fill(self):
        self.summary.setText(text_of(self.molecule, self.size, self.probe.value()).rpartition('\n\n')[0]
                             if self.size else '')
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(self.areas))
        for r, a in enumerate(self.areas):
            cells = ((a.index, f'{a.symbol}{a.index + 1}'), (a.radius, f'{a.radius:.2f}'), (a.area, f'{a.area:.1f}'),
                     (a.share, f'{100 * a.share:.1f}'))
            for c, (value, text) in enumerate(cells):
                self.table.setItem(r, c, _Number(value, text))
        self.table.setSortingEnabled(True)
        self.table.blockSignals(False)
        self._from_model(self.port.viewer.selected)

    # -- the chosen atoms ----------------------------------------------------------------------------------------------
    def chosen(self):
        return sorted(self.table.item(i.row(), 0).value for i in self.table.selectionModel().selectedRows())

    def chosen_text(self):
        wanted = set(self.chosen())
        areas = [a for a in self.areas if a.index in wanted]
        if not areas:
            return tr('Выберите атомы здесь или на модели — покажу их общую площадь.')
        whole = sum(4 * pi * (a.radius + self.probe.value()) ** 2 for a in areas)
        area = sum(a.area for a in areas)
        everything = self.size['sasa']
        return tr('Выбрано атомов: {}. SASA {} Å² — {} % всей площади, открыто {} %.').format(
            len(areas), f'{area:.1f}', f'{100 * area / everything if everything else 0:.1f}',
            f'{100 * area / whole if whole else 0:.1f}')

    def _to_model(self):
        self.total.setText(self.chosen_text())
        if self.port.molecule.atoms == self.molecule.atoms and set(self.chosen()) != set(self.port.viewer.selected):
            self.port.viewer.set_selection(self.chosen())

    def _from_model(self, picked):
        if self.port.molecule.atoms != self.molecule.atoms:
            self.follow()  # fill() comes back here
            return
        wanted = set(picked or ())
        if wanted != set(self.chosen()):
            model = self.table.selectionModel()
            self.table.blockSignals(True)
            model.clearSelection()
            for r in range(self.table.rowCount()):
                if self.table.item(r, 0).value in wanted:
                    model.select(self.table.model().index(r, 0), QItemSelectionModel.SelectionFlag.Select
                                 | QItemSelectionModel.SelectionFlag.Rows)
                    if len(wanted) == 1:
                        self.table.scrollToItem(self.table.item(r, 0))
            self.table.blockSignals(False)
        self.total.setText(self.chosen_text())

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and self.molecule is not None:
            self.follow()

    def save_csv(self, target=None):
        from pathlib import Path

        if target is None:
            target, _ = QFileDialog.getSaveFileName(self, tr('Сохранить таблицу'), str(Path.home() / 'sasa.csv'),
                                                    'CSV (*.csv)')
        if not target:
            return None
        target = Path(target)
        if target.suffix.lower() != '.csv':
            target = target.with_name(target.name + '.csv')
        lines = ['atom,element,radius_A,probe_A,sasa_A2,open_percent']
        lines += [f'{a.index + 1},{a.symbol},{a.radius:.2f},{self.probe.value():g},{a.area:.2f},{100 * a.share:.2f}'
                  for a in self.areas]
        target.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return target
