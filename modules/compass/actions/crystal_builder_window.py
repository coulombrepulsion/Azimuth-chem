"""«Компас · Кристалл → Построить → Новый кристалл…» (0.330.0): the space group, the cell and the atoms of the
asymmetric unit (crystal_builder.py) → the crystal in its own tab, as a CIF file opened. show(studio) as the windows of
COD and OPTIMADE.

0.375.0 — a molecular crystal (the owner: «создания своего кристалла молекулярного — делать молекулу и задавать
пространственную группу симметрии с параметрами ячейки»): «Молекула из вкладки…» puts a molecule of Compass into the
cell as the asymmetric unit (crystal_molecular.py), its centre at «Центр молекулы»; the rows of the table follow the
cell; the status says Z and the shortest contact between the molecules; «Подобрать ячейку» scales the free lengths
until the molecules no longer overlap. show(studio, molecule=(title, atoms)) — from «Построить → Молекулярный
кристалл…» of «Компас · Молекула» (the molecule of the tab shown)."""

from fractions import Fraction

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QCompleter, QDialog, QDoubleSpinBox, QFormLayout, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from azimuth.i18n import tr
from modules.compass.chemistry import crystal_builder as cb
from modules.compass.chemistry import crystal_molecular as cm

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
    def __init__(self, parent, build, molecules=None):
        """build(cif_text, name) — the crystal opened (crystal_tool.open_crystal_text); molecules() — [(title,
        [(symbol, x, y, z) Å])] of the tabs of molecules (0.375.0)."""
        super().__init__(parent)
        self.build_crystal = build
        self.molecules = molecules or (lambda: [])
        self.molecule = None  # (title, atoms) of a molecular crystal; None — the atoms typed in the table
        self.packed = None  # crystal_molecular.Packing of the molecular crystal checked last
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
        self.molecule_button = QPushButton(tr('Молекула из вкладки…'))
        self.molecule_button.setToolTip(tr('Молекула Компаса — асимметричная часть молекулярного кристалла'))
        self.fit_button = QPushButton(tr('Подобрать ячейку'))
        self.fit_button.setToolTip(tr('Увеличить или уменьшить свободные длины ячейки, пока молекулы не перестанут '
                                      'перекрываться (контакты ≥ 0,8 суммы ван-дер-ваальсовых радиусов)'))
        self.fit_button.setEnabled(False)
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        row.addStretch(1)
        row.addWidget(self.molecule_button)
        row.addWidget(self.fit_button)
        lay.addLayout(row)
        self.centre_row = QWidget()
        centre = QHBoxLayout(self.centre_row)
        centre.setContentsMargins(0, 0, 0, 0)
        centre.addWidget(QLabel(tr('Центр молекулы (дробные):')))
        self.centre = []
        for value in ('1/4', '1/4', '1/4'):  # a general position of most groups (an inversion centre at 0, 0, 0)
            field = QLineEdit(value)
            field.setMaximumWidth(80)
            field.editingFinished.connect(self.check)
            self.centre.append(field)
            centre.addWidget(field)
        centre.addStretch(1)
        self.centre_row.setVisible(False)
        lay.addWidget(self.centre_row)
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
        self.molecule_button.clicked.connect(self.choose_molecule)
        self.fit_button.clicked.connect(self.fit_cell)
        self.remove_button.clicked.connect(self.remove_atom)
        self.close_button.clicked.connect(self.close)
        self.build_button.clicked.connect(self.build)
        self.resize(560, 600)
        self.use_example(next(iter(cb.EXAMPLES)))

    # -- the fields --------------------------------------------------------------------------------------------------
    def use_example(self, name):
        if not name:
            return
        self.use_molecule(None)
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

    # -- a molecular crystal (0.375.0) -----------------------------------------------------------------------------
    def choose_molecule(self):
        """The molecule of a tab of «Компас · Молекула» (one asked when there are several)."""
        from PySide6.QtWidgets import QInputDialog, QMessageBox

        found = [(title, atoms) for title, atoms in self.molecules() if atoms]
        if not found:
            QMessageBox.information(self, tr('Новый кристалл'), tr('Нет вкладок с молекулами — постройте или откройте '
                                                                   'молекулу в «Компас · Молекула».'))
            return None
        names = [f'{k + 1}. {title}' for k, (title, _) in enumerate(found)]
        if len(found) > 1:
            name, ok = QInputDialog.getItem(self, tr('Молекула из вкладки'), tr('Молекула:'), names, 0, False)
            if not ok:
                return None
            found = [found[names.index(name)]]
        return self.use_molecule(found[0])

    def use_molecule(self, molecule):
        """molecule — (title, [(symbol, x, y, z) Å]); None — back to the atoms typed."""
        self.molecule = molecule
        self.centre_row.setVisible(molecule is not None)
        self.fit_button.setEnabled(molecule is not None)
        for button in (self.add_button, self.remove_button):
            button.setEnabled(molecule is None)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers if molecule is not None else
                                   QTableWidget.EditTrigger.AllEditTriggers)
        if molecule is not None:
            self.example.blockSignals(True)
            self.example.setCurrentIndex(0)
            self.example.blockSignals(False)
            self.name.setText(molecule[0] or tr('Кристалл'))
            if not self.group.text().strip() or self.group.text().strip() in [g for g, _, _ in cb.EXAMPLES.values()]:
                self.group.setText('P 21/c')  # the group of most molecular crystals
            self.check()
            if self.packed is None or self.packed.ratio < 0.7:  # the cell of the example is too small: a start fitted
                self.fit_cell()
        return molecule

    def centre_point(self):
        try:
            return tuple(fraction(field.text()) for field in self.centre)
        except (ValueError, ZeroDivisionError):
            raise ValueError(tr('Центр молекулы — числа или дроби (0.25, 1/4).')) from None

    def _molecule_rows(self, cell):
        """The rows of the table: the molecule in this cell."""
        atoms = cm.asymmetric_atoms(self.molecule[1], cell, self.centre_point())
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self.table.blockSignals(False)
        for atom in atoms:
            self.add_atom(atom.symbol, f'{atom.x:.5f}', f'{atom.y:.5f}', f'{atom.z:.5f}', check=False)
        return atoms

    def fit_cell(self):
        if self.molecule is None or self.entry is None:
            return None
        try:
            fitted = cm.fit_cell(self.entry, self.cell(), self.molecule[1], self.centre_point())
        except ValueError as exc:
            self.status.setText(str(exc))
            return None
        if fitted is None:
            self.status.setText(tr('Ячейку подобрать не удалось: молекулы перекрываются при любом размере — сдвиньте '
                                   'центр молекулы или выберите другую группу.'))
            return None
        for key in PARAMETERS:
            self.spins[key].blockSignals(True)
            self.spins[key].setValue(getattr(fitted, key))
            self.spins[key].blockSignals(False)
        return self.check()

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
        packed = self.packed = None
        try:
            if self.molecule is not None:
                atoms = self._molecule_rows(cell)
                packed = self.packed = cm.packing(self.entry, cell, atoms)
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
        said = tr('В ячейке: {} ({} атомов), объём {:.2f} Å³.').format(text, sum(counts.values()), cell.volume())
        if packed is not None:  # a molecular crystal: Z and the shortest contact between the molecules
            said += ' ' + tr('Молекул в ячейке Z = {}; ближайший контакт между молекулами {:.2f} Å ({}…{}).').format(
                packed.z, packed.shortest, *packed.pair)
            if packed.ratio < 0.7:
                said += ' ' + tr('Молекулы перекрываются — «Подобрать ячейку» или сдвиньте центр молекулы.')
        self.status.setText(said)
        self.build_button.setEnabled(True)
        return made

    def build(self):
        made = self.check()
        if made is None:
            return None
        name = self.name.text().strip() or tr('Кристалл')
        text = cb.cif(self.entry, self.cell(), self.atoms(), name)
        return self.build_crystal(text, name)


def molecule_tabs(studio):
    """[(title, [(symbol, x, y, z)])] of the tabs of «Компас · Молекула» (the one shown — its structure now)."""
    out = []
    shown = studio.document() if hasattr(studio, 'document') else None
    for document in studio.all_documents() if hasattr(studio, 'all_documents') else []:
        if getattr(document, 'kind', 'molecule') != 'molecule':
            continue
        molecule = studio.molecule if document is shown and getattr(studio, 'compass_mode', 'molecule') == 'molecule' \
            else document.molecule
        if molecule is None or not molecule.atoms:
            continue
        title = document.title or getattr(molecule, 'title', '') or tr('Молекула')
        out.append((title, [(a.symbol, a.x, a.y, a.z) for a in molecule.atoms]))
    return out


def show(studio, molecule=None):
    """The window (one at a time); molecule — (title, atoms) put in at once (a molecular crystal)."""
    old = getattr(studio, '_crystal_builder', None)
    if old is not None and old.isVisible():
        old.raise_()
        old.activateWindow()
        if molecule is not None:
            old.use_molecule(molecule)
        return old
    box = CrystalBuilder(studio, lambda text, name: studio.crystal_tool.open_crystal_text(text, name),
                         lambda: molecule_tabs(studio))
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.destroyed.connect(lambda *_: setattr(studio, '_crystal_builder', None))
    studio._crystal_builder = box
    if molecule is not None:
        box.use_molecule(molecule)
    box.show()
    return box
