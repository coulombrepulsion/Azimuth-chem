"""Spectrum: the tab «NBO» (the group «Волновая функция») — the natural bond orbitals of a result and their
donor–acceptor interactions E(2) (modules/spectrum/analysis/nbo.py).

Two tables side by side: the interactions (donor → acceptor, E(2) kcal/mol, E(j) − E(i) and F(i,j) a.u.), the largest
first, only those of E(2) not less than the threshold chosen; the orbitals (the Lewis ones, then the non-Lewis ones
with an occupancy of 0.01 and more, or all) with the occupancy, the energy and the hybrids of their centres (the
polarization of a bond, spⁿ). An open shell — the spin chosen (α or β). A row chosen marks the atoms of its orbitals
on the model of Compass (select, when the model is the structure of the result). The natural charges are shown on
the model by Compass («Атомы → Заряды → Заряды NBO»). «Копировать» — both tables as tab-separated text.
0.304.0: a result with orbitals and without the output of NBO shows the tab with «Посчитать NBO по орбиталям» — NAO,
NPA, NBO and E(2) computed here (analysis/natural.py, natural_bonds.py; loader — the orbitals of the result), the same
tables; the natural charges then go to the model too (computed).
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import numpy as np

from azimuth.i18n import tr
from azimuth.ui import card
from modules.spectrum.analysis import nbo

SMALL = 0.01  # e: a non-Lewis orbital emptier than this is left out of the list (unless «все»)


def centres(orbital):
    """'O sp5.01 59.9% · H s 40.1%'."""
    parts = []
    for c in orbital.centers:
        text = f'{c.symbol}{c.atom + 1} {c.hybrid or ""}'.strip()
        if c.share is not None:
            text += f' {c.share:.1f}%'
        parts.append(text)
    return ' · '.join(parts)


WIBERG_SHOWN = 0.05  # the smallest Wiberg index of the table


def wiberg_pairs(matrix, smallest=WIBERG_SHOWN):
    """[(a, b, W)] of the pairs a < b with W ≥ smallest, largest first."""
    n = len(matrix)
    pairs = [(a, b, float(matrix[a][b])) for a in range(n) for b in range(a + 1, n) if matrix[a][b] >= smallest]
    return sorted(pairs, key=lambda p: -p[2])


class NboPanel(QWidget):
    def __init__(self, select=None, loader=None, computed=None, on_model=None):
        super().__init__()
        self.analysis = None
        self.select = select  # (atoms from 0) -> None: marks them on the model
        self.loader = loader  # () -> (OrbitalSet, name) | None: the orbitals of the result
        self.computed = computed  # (nbo.Analysis) -> None: an analysis computed here
        self.on_model = on_model  # (part, number, symbols) -> bool: an NBO computed here drawn on the model
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 8, 0, 0)
        controls = QHBoxLayout()
        self.spin = QComboBox()
        self.spin_label = QLabel(tr('Спин:'))
        controls.addWidget(self.spin_label)
        controls.addWidget(self.spin)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(0.0, 500.0)
        self.threshold.setDecimals(2)
        self.threshold.setSingleStep(0.5)
        self.threshold.setValue(1.0)
        self.threshold.setSuffix(tr(' ккал/моль'))
        self.threshold.setToolTip(tr('Показывать взаимодействия с E(2) не меньше этого; программа NBO печатает только '
                                     'от 0,5 ккал/моль'))
        controls.addWidget(QLabel(tr('E(2) от:')))
        controls.addWidget(self.threshold)
        self.all_orbitals = QCheckBox(tr('Все орбитали (и почти пустые)'))
        controls.addWidget(self.all_orbitals)
        # 0.323.0: the NLMOs of the NBOs computed here (natural_nlmo.py) in the table of orbitals
        self.view = QComboBox()
        self.view.addItem('NBO', 'nbo')
        self.view.addItem('NLMO', 'nlmo')
        self.view.addItem(tr('Резонанс (NRT)'), 'nrt')  # 0.325.0: natural_resonance.py
        self.view.addItem(tr('Индексы Виберга'), 'wiberg')  # 0.374.0: natural.wiberg
        self.view.setToolTip(tr('NLMO — натуральные локализованные МО: каждая NBO льюисовой структуры со своим «хвостом» '
                                'делокализации, заселённая ровно (2 e); «% от NBO» — сколько в ней от родительской NBO'))
        self.view.currentIndexChanged.connect(lambda *_: self.refresh())
        self.view.setVisible(False)
        controls.addWidget(self.view)
        self._nlmos = {}
        self._nrt = {}
        self.positions = None  # the atoms of the result (Å): the neighbours of the resonance structures
        controls.addStretch()
        self.copy_button = QPushButton(tr('Копировать'))
        self.copy_button.clicked.connect(self.copy)
        self.compute_button = QPushButton(tr('Посчитать NBO по орбиталям'))
        self.compute_button.setToolTip(tr('Натуральные орбитали атомов и связей, заряды NPA и взаимодействия E(2) — '
                                          'здесь, без программы NBO, по орбиталям результата'))
        self.compute_button.clicked.connect(lambda: self.compute())
        self.compute_button.setVisible(False)
        controls.addWidget(self.compute_button)
        # an NBO computed here on the model, as an orbital: the one chosen in the table of orbitals or the donor of
        # the interaction chosen — and its acceptor (n → σ*, π → π*: where the density flows)
        self.model_button = QPushButton(tr('На модели'))
        self.model_button.setToolTip(tr('Орбиталь NBO, выбранная в таблице (у взаимодействия — донор), поверхностью '
                                        'на модели Компаса'))
        self.model_button.clicked.connect(lambda: self.show_on_model('donor'))
        self.acceptor_button = QPushButton(tr('Акцептор на модели'))
        self.acceptor_button.clicked.connect(lambda: self.show_on_model('acceptor'))
        for button in (self.model_button, self.acceptor_button):
            button.setVisible(False)
            controls.addWidget(button)
        controls.addWidget(self.copy_button)
        from azimuth.ui_windows import help_button

        # what E(2) means and where the charges are — behind «?», not a paragraph under the tables (0.365.0)
        self.notes = help_button(tr('E(2) = −q·F(i,j)²/(E(j) − E(i)) — энергия перетекания плотности с занятой орбитали '
                                 'льюисовой структуры (донор) на пустую (акцептор): σ → σ* 2–5 ккал/моль (гиперконъюгация), '
                                 'π → π* 15–30, n → π* амида 50 и больше. Натуральные заряды — на модели в Компасе: '
                                 '«Атомы → Заряды → Заряды NBO (натуральные)». Строка таблицы выделяет свои атомы на модели.'))
        controls.addWidget(self.notes)
        column.addLayout(controls)
        self.summary = QLabel()
        self.summary.setObjectName('subtitle')
        self.summary.setWordWrap(True)
        column.addWidget(self.summary)
        tables = QHBoxLayout()
        tables.setSpacing(12)
        self.interactions = self._table([tr('Донор'), tr('Акцептор'), tr('E(2), ккал/моль'), tr('ΔE, а. е.'),
                                         tr('F(i,j), а. е.')], (0, 1))
        self.orbitals = self._table([tr('№'), tr('NBO'), tr('Заселённость'), tr('Энергия, а. е.'),
                                     tr('Гибриды и поляризация')], (4,))
        for title, table, stretch in ((tr('Донорно-акцепторные взаимодействия E(2)'), self.interactions, 1),
                                      (tr('Натуральные орбитали связей'), self.orbitals, 1)):
            box_card, box = card(title)
            box.setContentsMargins(14, 12, 14, 14)
            box.addWidget(table, 1)
            tables.addWidget(box_card, stretch)
        column.addLayout(tables, 1)
        self.spin.currentIndexChanged.connect(lambda *_: self.refresh())
        self.threshold.valueChanged.connect(lambda *_: self.refresh())
        self.all_orbitals.toggled.connect(lambda *_: self.refresh())
        self.last_table = None
        self.interactions.itemSelectionChanged.connect(lambda: self._chosen(self.interactions))
        self.orbitals.itemSelectionChanged.connect(lambda: self._chosen(self.orbitals))

    @staticmethod
    def _table(headers, wide):
        """wide — the columns that share the width left (the names); the numbers keep to their contents."""
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        for column in wide:
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.verticalHeader().hide()
        return table

    def load(self, text, orbitals=False):
        """The NBO analysis of the output text; True when there is one or the result has orbitals to compute it from
        (orbitals: the tab is shown with «Посчитать NBO по орбиталям»)."""
        try:
            self.analysis = nbo.read(text or '') if text and 'N A T U R A L' in text else None
        except (ValueError, IndexError):  # a broken printout: no tab rather than wrong rows
            self.analysis = None
        offered = bool(orbitals) and self.analysis is None and self.loader is not None
        self.compute_button.setVisible(offered)
        self.show_analysis(self.analysis)
        if offered:
            self.summary.setText(tr('В выводе нет анализа NBO — его можно посчитать здесь по орбиталям результата '
                                    '(«Посчитать NBO по орбиталям»).'))
        return self.analysis is not None or offered

    def compute(self):
        """NAO, NPA, NBO and E(2) here, by the orbitals of the result (natural.py, natural_bonds.py)."""
        from PySide6.QtCore import Qt as _Qt

        from modules.spectrum.analysis import natural_bonds

        found = self.loader() if self.loader is not None else None
        if not found:
            self.summary.setText(tr('Орбитали результата не прочитаны: нужен файл Molden, fchk или .gbw рядом с '
                                    'выводом.'))
            return None
        QApplication.setOverrideCursor(_Qt.CursorShape.WaitCursor)
        try:
            analysis = natural_bonds.analyse(found[0])
        except (ValueError, np.linalg.LinAlgError) as exc:
            self.summary.setText(tr('NBO не посчитан: ') + str(exc))
            return None
        finally:
            QApplication.restoreOverrideCursor()
        self.compute_button.setVisible(False)
        self.show_analysis(analysis, [a.position for a in found[0].molecule.atoms])
        if self.computed is not None:
            self.computed(analysis)  # the natural charges onto the model
        return analysis

    def nlmos(self, part=None):
        """The NLMOs of a part computed here (once per part), None for NBOs read from the output of the NBO program."""
        from modules.spectrum.analysis import natural_nlmo

        part = part if part is not None else self.part()
        if part is None or getattr(part, 'nao', None) is None:
            return None
        if id(part) not in self._nlmos:
            try:
                self._nlmos[id(part)] = (part, natural_nlmo.compute(part))
            except (ValueError, np.linalg.LinAlgError):
                return None
        return self._nlmos[id(part)][1]

    def resonance(self, part=None):
        """The resonance structures of a part computed here (once per part), None for NBOs read from the output."""
        from modules.spectrum.analysis import natural_resonance

        part = part if part is not None else self.part()
        if part is None or getattr(part, 'core_columns', None) is None or self.positions is None:
            return None
        if id(part) not in self._nrt:
            try:
                self._nrt[id(part)] = (part, natural_resonance.analyse(part, self.analysis.symbols, self.positions))
            except (ValueError, np.linalg.LinAlgError):
                return None
        return self._nrt[id(part)][1]

    def show_analysis(self, analysis, positions=None):
        self.analysis = analysis
        if positions is not None:
            self.positions = positions
        self._nlmos = {}
        self._nrt = {}
        self.model_button.setVisible(False)
        self.acceptor_button.setVisible(False)
        self.last_table = None
        self.spin.blockSignals(True)
        self.spin.clear()
        parts = self.analysis.parts if self.analysis else ()
        for part in parts:
            self.spin.addItem({'alpha': tr('α'), 'beta': tr('β')}.get(part.spin, tr('все электроны')), part.spin)
        self.spin.blockSignals(False)
        open_shell = len(parts) > 1
        computed = any(getattr(p, 'nao', None) is not None for p in parts)
        self.view.setVisible(computed)
        if not computed:
            self.view.setCurrentIndex(0)
        self.spin.setVisible(open_shell)
        self.spin_label.setVisible(open_shell)
        self.refresh()
        return analysis is not None and bool(parts)

    def part(self):
        if not self.analysis or not self.analysis.parts:
            return None
        return self.analysis.parts[max(0, self.spin.currentIndex())]

    def refresh(self):
        part = self.part()
        symbols = self.analysis.symbols if self.analysis else ()
        rows, kept = [], []
        if part is not None:
            for x in part.interactions:
                if x.e2 + 1e-9 < self.threshold.value():
                    continue
                donor, acceptor = part.orbitals.get(x.donor), part.orbitals.get(x.acceptor)
                if donor is None or acceptor is None:
                    continue
                rows.append((f'{x.donor}. {nbo.label(donor, symbols)}', f'{x.acceptor}. {nbo.label(acceptor, symbols)}',
                             f'{x.e2:.2f}', f'{x.gap:.2f}', f'{x.fock:.3f}'))
                kept.append(tuple(dict.fromkeys(donor.atoms + acceptor.atoms)))
        self._fill(self.interactions, rows, kept)
        rows, kept = [], []
        nlmos = self.nlmos(part) if self.view.currentData() == 'nlmo' else None
        resonance = self.resonance(part) if self.view.currentData() == 'nrt' else None
        wiberg = self.analysis.wiberg if self.analysis is not None and self.view.currentData() == 'wiberg' else None
        self.orbitals.setHorizontalHeaderLabels(
            [tr('№'), tr('Связь'), tr('Индекс Виберга'), tr('Валентность атомов'), ''] if wiberg is not None else
            [tr('№'), 'NLMO', tr('Заселённость'), tr('% от NBO'), tr('Вклады атомов, %')] if nlmos is not None else
            [tr('№'), tr('Структура'), tr('Вес, %'), tr('Отличие от основной'), ''] if resonance is not None else
            [tr('№'), tr('NBO'), tr('Заселённость'), tr('Энергия, а. е.'), tr('Гибриды и поляризация')])
        if wiberg is not None:
            for k, (a, b, value) in enumerate(wiberg_pairs(wiberg), 1):
                valence = wiberg.sum(axis=1)
                rows.append((str(k), f'{symbols[a]}{a + 1}–{symbols[b]}{b + 1}', f'{value:.4f}',
                             f'{valence[a]:.3f} / {valence[b]:.3f}', ''))
                kept.append((a, b))
        elif resonance is not None:
            from modules.spectrum.analysis.natural_resonance import label_of

            for k, s in enumerate(resonance.structures, 1):
                rows.append((str(k), label_of(s, symbols), f'{s.weight * 100:.2f}', s.changes or tr('основная'), ''))
                kept.append(tuple(sorted({a for pair in s.bonds for a in pair if s.bonds[pair] > 1}
                                         | set(s.lone_pairs))))
        elif nlmos is not None:
            for n in nlmos.items:
                rows.append((str(n.number), nbo.label(n.parent, symbols), f'{n.occupancy:.5f}', f'{n.parent_share:.4f}',
                             ', '.join(f'{symbols[a]}{a + 1} {s:.2f}' for a, s in n.atoms if s >= 0.1)))
                kept.append(tuple(a for a, s in n.atoms if s >= 1.0))
        elif part is not None:
            for o in part.orbitals.values():
                if not self.all_orbitals.isChecked() and not nbo.lewis(o.kind) and o.occupancy < SMALL:
                    continue
                rows.append((str(o.number), nbo.label(o, symbols), f'{o.occupancy:.5f}',
                             '' if o.energy is None else f'{o.energy:.5f}', centres(o)))
                kept.append(o.atoms)
        self._fill(self.orbitals, rows, kept)
        extra = ''
        if nlmos is not None:
            extra = tr(' NLMO: наибольший внедиагональный элемент матрицы плотности {:.1e} (проходов {}).').format(
                nlmos.off_diagonal, nlmos.sweeps)
        elif wiberg is not None:
            extra = tr(' Индексы Виберга в базисе NAO (сумма квадратов элементов матрицы плотности между атомами; в '
                       'таблице — от {}); валентность атома — сумма его индексов.').format(WIBERG_SHOWN)
        elif resonance is not None:
            orders = ', '.join(f'{symbols[a]}{a + 1}–{symbols[b]}{b + 1} {v:.3f}'
                               for (a, b), v in sorted(resonance.bond_orders.items()))
            extra = tr(' NRT (приближённо): порядки связей — {}; улучшение по сравнению с одной структурой {:.1%}.').format(
                orders, resonance.fit)
        self.summary.setText(self._summary(part) + extra)

    def _summary(self, part):
        if part is None:
            return ''
        lewis = sum(o.occupancy for o in part.orbitals.values() if nbo.lewis(o.kind))
        total = sum(o.occupancy for o in part.orbitals.values())
        kinds = {}
        for o in part.orbitals.values():
            if nbo.lewis(o.kind):
                kinds[o.kind] = kinds.get(o.kind, 0) + 1
        version = self.analysis.version
        version = tr('посчитано Азимутом') if version == 'Азимут' else 'NBO ' + (version or '?')
        text = tr('{}: льюисова структура — {}; на ней {:.4f} e из {:.4f} ({:.2f}%), взаимодействий в таблице '
                  'программы: {}.').format(
            version, ', '.join(f'{k} {n}' for k, n in kinds.items()), lewis, total,
            100 * lewis / total if total else 0.0, len(part.interactions))
        return text

    def _fill(self, table, rows, atoms):
        table.blockSignals(True)
        table.clearSelection()
        table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                item = QTableWidgetItem(value)
                if j == 0:
                    item.setData(Qt.ItemDataRole.UserRole, atoms[i])
                if value and value[0] in '-0123456789' and j > 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(i, j, item)
        table.blockSignals(False)

    def _chosen(self, table):
        rows = table.selectionModel().selectedRows()
        if rows:
            self.last_table = table
        drawable = bool(rows) and self.part() is not None and self.part().vectors is not None \
            and self.on_model is not None and not (self.view.currentData() == 'nrt' and table is self.orbitals)
        self.model_button.setVisible(drawable)
        self.acceptor_button.setVisible(drawable and table is self.interactions)
        if not rows or self.select is None:
            return
        atoms = table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        if atoms:
            self.select(list(atoms))

    def chosen_number(self, which='donor'):
        """The number of the NBO of the row chosen (of an interaction: its donor or acceptor)."""
        table = self.last_table
        rows = table.selectionModel().selectedRows() if table is not None else []
        if not rows:
            return None
        row = rows[0].row()
        column = 1 if table is self.interactions and which == 'acceptor' else 0
        text = table.item(row, column).text()
        return int(text.split('.')[0]) if table is self.interactions else int(text)

    def show_on_model(self, which='donor'):
        number = self.chosen_number(which)
        if number is None or self.on_model is None or self.part() is None:
            return False
        if self.view.currentData() == 'nrt' and self.last_table is self.orbitals:
            return False  # a structure, not an orbital
        kind = 'nlmo' if self.view.currentData() == 'nlmo' and self.last_table is self.orbitals else 'nbo'
        if kind == 'nlmo':
            return self.on_model(self.part(), number, self.analysis.symbols, 'nlmo')
        return self.on_model(self.part(), number, self.analysis.symbols)

    def text(self):
        out = []
        for table in (self.interactions, self.orbitals):
            out.append('\t'.join(table.horizontalHeaderItem(j).text() for j in range(table.columnCount())))
            for i in range(table.rowCount()):
                out.append('\t'.join(table.item(i, j).text() if table.item(i, j) else ''
                                     for j in range(table.columnCount())))
            out.append('')
        return '\n'.join(out)

    def copy(self):
        QApplication.clipboard().setText(self.text())
