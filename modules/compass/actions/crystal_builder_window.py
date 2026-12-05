"""«Компас · Кристалл → Файл → Новый кристалл…» (0.330.0): the space group, the cell and the atoms of the asymmetric
unit (crystal_builder.py) → the crystal in its own tab, as a CIF file opened. show(studio) as the windows of COD and
OPTIMADE."""

from fractions import Fraction

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QCompleter, QDialog, QDoubleSpinBox, QFormLayout, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from azimuth.i18n import tr
from modules.compass.chemistry import crystal_builder as cb

COLUMNS = ('Элемент', 'x', 'y', 'z', 'Заселённость', 'Позиция')  # «4a»: multiplicity and Wyckoff letter (0.336.0)
PARAMETERS = ('a', 'b', 'c', 'alpha', 'beta', 'gamma')


def fraction(text):
    """«0.25», «0,25», «1/4», «-1/3» → a float; ValueError otherwise."""
    text = str(text).strip().replace(',', '.').replace('−', '-')
    if not text:
        raise ValueError(tr('пустая координата'))
    return float(Fraction(text)) if '/' in text else float(text)


def _symbols():
    """«225 · F m -3 m» for every setting, for the completer of the field of the group."""
    from modules.compass.chemistry import space_groups

    groups = space_groups._table()[0]
    out = []
    for g in groups:
        choice = f":{g['choice']}" if g['choice'] and sum(h['number'] == g['number'] for h in groups) > 1 else ''
        out.append(f"{g['number']}{choice} · {g['short'].replace('_', '')}")
    return out


class CrystalBuilder(QDialog):
    def __init__(self, parent, build):
        """build(cif_text, name) — the crystal opened (crystal_tool.open_crystal_text)."""
        super().__init__(parent)
        self.build_crystal = build
        self.setWindowTitle(tr('Новый кристалл'))
        self.entry = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)
        form = QFormLayout()
        self.example = QComboBox()
        self.example.addItem(tr('— пример —'), '')
        for name in cb.EXAMPLES:
            self.example.addItem(tr(name), name)
        form.addRow(tr('Пример:'), self.example)
        self.name = QLineEdit(tr('Кристалл'))
        form.addRow(tr('Название:'), self.name)
        self.group = QLineEdit()
        self.group.setPlaceholderText(tr('номер или символ: 225, F m -3 m, P 21/c, 166:R'))
        completer = QCompleter(_symbols(), self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.group.setCompleter(completer)
        form.addRow(tr('Пространственная группа:'), self.group)
        self.about = QLabel(' ')
        self.about.setWordWrap(True)
        form.addRow('', self.about)
        lay.addLayout(form)
        grid = QGridLayout()
        self.spins = {}
        for k, key in enumerate(PARAMETERS):
            spin = QDoubleSpinBox()
            if k < 3:
                spin.setRange(0.1, 1000.0)
                spin.setDecimals(4)
                spin.setSuffix(' Å')
                spin.setValue(5.0)
            else:
                spin.setRange(1.0, 179.0)
                spin.setDecimals(3)
                spin.setSuffix('°')
                spin.setValue(90.0)
            spin.setKeyboardTracking(False)
            self.spins[key] = spin
            grid.addWidget(QLabel({'alpha': 'α', 'beta': 'β', 'gamma': 'γ'}.get(key, key)), k // 3, (k % 3) * 2)
            grid.addWidget(spin, k // 3, (k % 3) * 2 + 1)
        lay.addLayout(grid)
        lay.addWidget(QLabel(tr('Атомы асимметричной части (дробные координаты; можно 1/3):')))
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([tr(c) for c in COLUMNS])
        header = self.table.horizontalHeader()
        for c in range(len(COLUMNS)):  # the coordinates share the width; the others as wide as their titles
            header.setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch if 1 <= c <= 3 else
                                        QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.add_button = QPushButton(tr('Добавить атом'))
        self.remove_button = QPushButton(tr('Удалить атом'))
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        row.addStretch(1)
        lay.addLayout(row)
        self.status = QLabel(' ')
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        row.addStretch(1)
        self.close_button = QPushButton(tr('Закрыть'))
        self.build_button = QPushButton(tr('Построить кристалл'))
        self.build_button.setDefault(True)
        row.addWidget(self.close_button)
        row.addWidget(self.build_button)
        lay.addLayout(row)
        self.example.currentIndexChanged.connect(lambda *_: self.use_example(self.example.currentData()))
        self.group.editingFinished.connect(self.check)
        self.group.textChanged.connect(lambda *_: self.check())
        for spin in self.spins.values():
            spin.valueChanged.connect(lambda *_: self.check())
        self.table.itemChanged.connect(lambda *_: self.check())
        self.add_button.clicked.connect(lambda: self.add_atom('C', '0', '0', '0'))
        self.remove_button.clicked.connect(self.remove_atom)
        self.close_button.clicked.connect(self.close)
        self.build_button.clicked.connect(self.build)
        self.resize(560, 600)
        self.use_example(next(iter(cb.EXAMPLES)))

    # -- the fields --------------------------------------------------------------------------------------------------
    def use_example(self, name):
        if not name:
            return
        group, cell, atoms = cb.EXAMPLES[name]
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for symbol, x, y, z in atoms:
            self.add_atom(symbol, f'{x:g}', f'{y:g}', f'{z:g}', check=False)
        self.table.blockSignals(False)
        for key, value in zip(PARAMETERS, cell):
            self.spins[key].blockSignals(True)
            self.spins[key].setValue(value)
            self.spins[key].blockSignals(False)
        self.name.setText(tr(name).split(' — ')[0])
        self.group.setText(group)
        self.check()

    def add_atom(self, symbol, x, y, z, occupancy='1', check=True):
        r = self.table.rowCount()
        self.table.blockSignals(True)
        self.table.insertRow(r)
        for c, text in enumerate((symbol, x, y, z, occupancy, '')):
            item = QTableWidgetItem(text)
            if c == 5:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(r, c, item)
        self.table.blockSignals(False)
        if check:
            self.check()

    def remove_atom(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True) or [self.table.rowCount() - 1]
        for r in rows:
            if r >= 0:
                self.table.removeRow(r)
        self.check()

    def atoms(self):
        out = []
        for r in range(self.table.rowCount()):
            cells = [(self.table.item(r, c).text() if self.table.item(r, c) else '').strip() for c in range(5)]
            if not any(cells[:4]):
                continue
            symbol = cells[0][:1].upper() + cells[0][1:].lower()
            try:
                x, y, z = (fraction(v) for v in cells[1:4])
                occupancy = fraction(cells[4] or '1')
            except (ValueError, ZeroDivisionError):
                raise ValueError(tr('Строка {}: координаты — числа или дроби (0.25, 1/3).').format(r + 1)) from None
            out.append(cb.Atom(symbol, x, y, z, occupancy=occupancy))
        return out

    def cell(self):
        v = {key: self.spins[key].value() for key in PARAMETERS}
        return cb.cell(self.entry, v['a'], v['b'], v['c'], v['alpha'], v['beta'], v['gamma'])

    def check(self):
        """The group described, the parameters the system fixes greyed (their values put in), the multiplicities.
        -> the crystal, or None (the reason in the status line)."""
        try:
            self.entry = cb.group(self.group.text())
        except ValueError as exc:
            self.entry = None
            self.about.setText(str(exc))
            self.status.setText(' ')
            self.build_button.setEnabled(False)
            return None
        system = cb.system(self.entry)
        from modules.compass.chemistry import space_groups

        self.about.setText(tr('{} — {} сингония, операций: {}').format(
            space_groups.describe(self.entry), tr(cb.NAMES[system]), len(space_groups.operations(self.entry))))
        free = cb.free(self.entry)
        try:
            cell = self.cell()
        except ValueError as exc:
            cell = None
            self.status.setText(str(exc))
        for key in PARAMETERS:
            spin = self.spins[key]
            spin.setEnabled(key in free)
            if cell is not None and key not in free:
                spin.blockSignals(True)
                spin.setValue(getattr(cell, key))
                spin.blockSignals(False)
        if cell is None:
            self.build_button.setEnabled(False)
            return None
        try:
            made = cb.crystal(self.entry, cell, self.atoms(), self.name.text().strip() or tr('Кристалл'))
            counts = cb.multiplicities(made)
        except ValueError as exc:
            self.status.setText(str(exc))
            self.build_button.setEnabled(False)
            return None
        letters = cb.wyckoff(self.entry, made)  # '' in a setting other than the standard one
        self.table.blockSignals(True)
        for r, site in enumerate(made.sites):
            if r < self.table.rowCount() and self.table.item(r, 5) is not None:
                self.table.item(r, 5).setText(letters.get(site.label) or str(counts.get(site.label, 0)))
        self.table.blockSignals(False)
        formula = {}
        for site in made.sites:
            formula[site.symbol] = formula.get(site.symbol, 0) + counts.get(site.label, 0) * site.occupancy
        text = ' '.join(f'{s}{n:g}' if n != 1 else s for s, n in formula.items())
        self.status.setText(tr('В ячейке: {} ({} атомов), объём {:.2f} Å³.').format(
            text, sum(counts.values()), cell.volume()))
        self.build_button.setEnabled(True)
        return made

    def build(self):
        made = self.check()
        if made is None:
            return None
        name = self.name.text().strip() or tr('Кристалл')
        text = cb.cif(self.entry, self.cell(), self.atoms(), name)
        return self.build_crystal(text, name)


def show(studio):
    """The window (one at a time)."""
    old = getattr(studio, '_crystal_builder', None)
    if old is not None and old.isVisible():
        old.raise_()
        old.activateWindow()
        return old
    box = CrystalBuilder(studio, lambda text, name: studio.crystal_tool.open_crystal_text(text, name))
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.destroyed.connect(lambda *_: setattr(studio, '_crystal_builder', None))
    studio._crystal_builder = box
    box.show()
    return box
