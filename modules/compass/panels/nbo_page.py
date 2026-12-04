"""Compass: the page «NBO» of the left drawer — the natural bond orbitals of the result on the model, without Spectrum.

§1 PURPOSE
    The owner, 2026-12-04: «А как NBO в компасе посмотреть?» → «Сделай»; «все, что можно наложить на модель — должно
    быть в Компасе». The NBOs were drawn on the model only from the tab «NBO» of Spectrum («На модели»); here the same
    analysis (the NboPanel of Spectrum, modules/spectrum/views/nbo_view.py — read from the output of NBO or computed by
    Azimuth) is a page of the drawer, beside «Орбитали», «Поверхности» and «QTAIM».
§2 ALGORITHM
    update(studio) — after the result of the tab is read (or computed, or cleared): the page is offered when the tab
    «NBO» of Spectrum is (an analysis in the output, or orbitals to compute it from); the page shows:
    the summary (the Lewis structure, its share of the electrons); «Посчитать NBO» when there is no analysis yet
    (NboPanel.compute — the natural charges go to the result as in Spectrum); the spin (an open shell); «Орбитали NBO»
    (the Lewis ones, the non-Lewis ones of 0.01 e and more) or «Взаимодействия E(2)» (from the threshold); a row chosen
    marks its atoms (result_analyses.nbo_select), a double click or «На модели» draws the NBO (the donor of an
    interaction; «Акцептор на модели» — its acceptor) as a surface (result_analyses.nbo_on_model, the drawer stays on
    this page); «Заряды NBO на модели» — the natural charges at the atoms (the overlay 'npa' of «Атомы → Заряды»), and
    off again. The NBOs read from the output of the program NBO have no coefficients: their rows mark the atoms only.
§4 SPECIFICATION
    NboPage(studio): .summary, .compute_button, .spin, .kind (0 orbitals, 1 interactions), .threshold, .table,
    .model_button, .acceptor_button, .charges_button, .hint; refresh(); analysis(); part(); rows() -> [(texts, atoms,
    numbers)]; chosen(which='donor') -> the number of the NBO | None; show_on_model(which='donor') -> bool;
    set_charges(on) -> bool. update(studio) -> NboPage | None.
§7 TESTS
    tests/gui/test_nbo_compass.py.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr

SMALL = 0.01  # e: the non-Lewis orbitals emptier than this are left out (as in Spectrum)


class NboPage(QWidget):
    def __init__(self, studio):
        super().__init__()
        self.studio = studio
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        self.summary = QLabel()
        self.summary.setObjectName('subtitle')
        self.summary.setWordWrap(True)
        column.addWidget(self.summary)
        self.compute_button = QPushButton(tr('Посчитать NBO'))
        self.compute_button.setObjectName('primary')
        self.compute_button.setToolTip(tr('Натуральные орбитали атомов и связей, заряды NPA и взаимодействия E(2) — '
                                          'здесь, без программы NBO, по орбиталям результата'))
        self.compute_button.clicked.connect(lambda: self.compute())
        column.addWidget(self.compute_button)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.kind = QComboBox()
        self.kind.addItem(tr('Орбитали NBO'))
        self.kind.addItem(tr('Взаимодействия E(2)'))
        row.addWidget(self.kind, 1)
        self.spin = QComboBox()
        self.spin.setToolTip(tr('Спин открытой оболочки'))
        row.addWidget(self.spin)
        column.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.threshold_label = QLabel(tr('E(2) от:'))
        row.addWidget(self.threshold_label)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(0.0, 500.0)
        self.threshold.setDecimals(1)
        self.threshold.setSingleStep(0.5)
        self.threshold.setValue(1.0)
        self.threshold.setSuffix(tr(' ккал/моль'))
        row.addWidget(self.threshold, 1)
        column.addLayout(row)
        self.table = QTableWidget(0, 2)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        column.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.model_button = QPushButton(tr('На модели'))
        self.model_button.setToolTip(tr('Орбиталь NBO строки (у взаимодействия — донор) поверхностью на модели · '
                                        'двойной щелчок по строке'))
        self.model_button.clicked.connect(lambda: self.show_on_model('donor'))
        self.acceptor_button = QPushButton(tr('Акцептор'))
        self.acceptor_button.setToolTip(tr('Акцептор взаимодействия на модели — куда перетекает плотность'))
        self.acceptor_button.clicked.connect(lambda: self.show_on_model('acceptor'))
        row.addWidget(self.model_button)
        row.addWidget(self.acceptor_button)
        row.addStretch(1)
        column.addLayout(row)
        self.charges_button = QPushButton(tr('Заряды NBO на модели'))
        self.charges_button.setCheckable(True)
        self.charges_button.setToolTip(tr('Натуральные заряды у атомов (как «Атомы → Заряды → Заряды NBO»)'))
        self.charges_button.toggled.connect(self.set_charges)
        column.addWidget(self.charges_button)
        self.hint = QLabel()
        self.hint.setObjectName('subtitle')
        self.hint.setWordWrap(True)
        column.addWidget(self.hint)
        self.kind.currentIndexChanged.connect(lambda *_: self.refresh())
        self.spin.currentIndexChanged.connect(lambda *_: self.refresh())
        self.threshold.valueChanged.connect(lambda *_: self.refresh())
        self.table.itemSelectionChanged.connect(self._chosen)
        self.table.itemDoubleClicked.connect(lambda *_: self.show_on_model('donor'))
        self._numbers = []

    # -- the analysis of Spectrum -----------------------------------------------------------------
    def panel(self):
        return getattr(self.studio, 'nbo_panel', None)

    def analysis(self):
        panel = self.panel()
        return getattr(panel, 'analysis', None) if panel is not None else None

    def offered(self):
        """No analysis yet, but the orbitals of the result to compute it from."""
        panel = self.panel()
        return panel is not None and self.analysis() is None and panel.compute_button.isVisibleTo(panel)

    def part(self):
        analysis = self.analysis()
        if not analysis or not analysis.parts:
            return None
        return analysis.parts[max(0, min(self.spin.currentIndex(), len(analysis.parts) - 1))]

    def compute(self):
        panel = self.panel()
        if panel is None:
            return None
        found = panel.compute()  # the tables of Spectrum and the natural charges of the result too
        update(self.studio)
        if found is None:
            self.summary.setText(panel.summary.text())
        return found

    # -- the page ------------------------------------------------------------------------------
    def refresh(self):
        from modules.spectrum.analysis import nbo

        analysis = self.analysis()
        parts = analysis.parts if analysis else ()
        spins = [p.spin for p in parts]
        if [self.spin.itemData(i) for i in range(self.spin.count())] != spins:
            self.spin.blockSignals(True)
            self.spin.clear()
            for spin in spins:
                self.spin.addItem({'alpha': tr('α'), 'beta': tr('β')}.get(spin, tr('все')), spin)
            self.spin.blockSignals(False)
        self.spin.setVisible(len(parts) > 1)
        self.compute_button.setVisible(self.offered())
        shown = analysis is not None
        for item in (self.kind, self.table, self.charges_button):
            item.setVisible(shown)
        interactions = self.kind.currentIndex() == 1
        self.threshold.setVisible(shown and interactions)
        self.threshold_label.setVisible(shown and interactions)
        if not shown:
            self.summary.setText(tr('Анализа NBO у результата ещё нет — «Посчитать NBO» сделает его по орбиталям '
                                    'результата, без программы NBO.') if self.offered() else '')
            self._fill([], ())
            self._buttons()
            return
        part = self.part()
        lewis = sum(o.occupancy for o in part.orbitals.values() if nbo.lewis(o.kind)) if part else 0.0
        total = sum(o.occupancy for o in part.orbitals.values()) if part else 0.0
        source = tr('посчитано Азимутом') if analysis.version == 'Азимут' else 'NBO ' + (analysis.version or '?')
        self.summary.setText(tr('{}: льюисова структура несёт {:.2f}% электронов.').format(
            source, 100 * lewis / total if total else 0.0))
        self.table.setHorizontalHeaderLabels(
            [tr('Донор → акцептор'), tr('E(2)')] if interactions else [tr('NBO'), tr('Засел.')])
        self._fill(self.rows(), interactions)
        props = getattr(getattr(self.studio, 'output', None), 'properties', None)
        has_charges = props is not None and 'npa' in getattr(props, 'charges', {})
        self.charges_button.setEnabled(has_charges)
        self.charges_button.blockSignals(True)
        self.charges_button.setChecked(has_charges and self._overlay() == 'npa')
        self.charges_button.blockSignals(False)
        drawable = part is not None and part.vectors is not None
        self.hint.setText(tr('Строка выделяет свои атомы; двойной щелчок — орбиталь на модели.') if drawable else
                          tr('Орбитали NBO из вывода программы NBO без коэффициентов: строка выделяет атомы, '
                             'поверхность — у NBO, посчитанных Азимутом.'))
        self._buttons()

    def rows(self):
        """[(texts, atoms, numbers)] of the list chosen."""
        from modules.spectrum.analysis import nbo

        part = self.part()
        analysis = self.analysis()
        if part is None:
            return []
        symbols = analysis.symbols
        found = []
        if self.kind.currentIndex() == 1:
            for x in part.interactions:
                if x.e2 + 1e-9 < self.threshold.value():
                    continue
                donor, acceptor = part.orbitals.get(x.donor), part.orbitals.get(x.acceptor)
                if donor is None or acceptor is None:
                    continue
                found.append(((f'{nbo.label(donor, symbols)} → {nbo.label(acceptor, symbols)}', f'{x.e2:.2f}'),
                              tuple(dict.fromkeys(donor.atoms + acceptor.atoms)), (x.donor, x.acceptor)))
        else:
            for o in part.orbitals.values():
                if not nbo.lewis(o.kind) and o.occupancy < SMALL:
                    continue
                found.append(((f'{o.number}. {nbo.label(o, symbols)}', f'{o.occupancy:.4f}'), tuple(o.atoms),
                              (o.number, None)))
        return found

    def _fill(self, rows, interactions):
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setRowCount(len(rows))
        self._numbers = []
        for i, (texts, atoms, numbers) in enumerate(rows):
            for j, text in enumerate(texts):
                item = QTableWidgetItem(text)
                if j == 0:
                    item.setData(Qt.ItemDataRole.UserRole, atoms)
                    item.setToolTip(text)
                else:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(i, j, item)
            self._numbers.append(numbers)
        self.table.blockSignals(False)

    def _row(self):
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else None

    def _buttons(self):
        part = self.part()
        row = self._row()
        drawable = row is not None and part is not None and part.vectors is not None
        self.model_button.setVisible(self.analysis() is not None)
        self.model_button.setEnabled(drawable)
        self.acceptor_button.setVisible(self.analysis() is not None and self.kind.currentIndex() == 1)
        self.acceptor_button.setEnabled(drawable)

    def _chosen(self):
        self._buttons()
        row = self._row()
        if row is None:
            return
        atoms = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        if atoms and hasattr(self.studio, 'nbo_select'):
            self.studio.nbo_select(list(atoms))

    def chosen(self, which='donor'):
        row = self._row()
        if row is None or row >= len(self._numbers):
            return None
        donor, acceptor = self._numbers[row]
        return acceptor if which == 'acceptor' and acceptor is not None else donor

    def show_on_model(self, which='donor'):
        number = self.chosen(which)
        part = self.part()
        if number is None or part is None or part.vectors is None or not hasattr(self.studio, 'nbo_on_model'):
            return False
        return bool(self.studio.nbo_on_model(part, number, self.analysis().symbols, page='nbo'))

    # -- the natural charges at the atoms ------------------------------------------------------
    def _overlay(self):
        choice = getattr(self.studio, 'overlay_choice', None)
        return choice.get('atom') if isinstance(choice, dict) else None

    def set_charges(self, on):
        tool = getattr(self.studio, 'property_tool', None)
        if tool is None:
            return False
        tool.choose_overlay('atom', 'npa' if on else None)
        return self._overlay() == ('npa' if on else None)


def update(studio):
    """The page offered (and filled) when the tab «NBO» of Spectrum is; None when the window has no such drawer."""
    drawer = getattr(studio, 'drawer', None)
    if drawer is None or not hasattr(drawer, 'nbo_host'):
        return None
    page = getattr(studio, 'nbo_page', None)
    if page is None:
        page = studio.nbo_page = NboPage(studio)
        drawer.nbo_host.insertWidget(0, page, 1)
    panel = getattr(studio, 'nbo_panel', None)
    on = panel is not None and (panel.analysis is not None or panel.compute_button.isVisibleTo(panel))
    page.setVisible(on)
    drawer.nbo_message.setVisible(not on)
    drawer.set_nbo_on(on)
    if on:
        page.refresh()
    return page
