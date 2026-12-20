"""«Кристалл → Межмолекулярные взаимодействия → Найти фрагмент…»: a group (COOH, amide, nitro, rings, water…) or the
atoms chosen on the model searched in the whole crystal (crystal_fragments.find) — a table of its places grouped by
the labels of their atoms with their number in the cell; the row chosen is selected on the model.

§4 SPECIFICATION
    show(studio) -> FragmentWindow | None; FragmentWindow(parent, crystal, studio): kind (QComboBox: 'chosen' — the atoms
    chosen on the model, 'smiles' — smiles (QLineEdit) and hydrogens (QCheckBox), or the number of a group of
    crystal_fragments.GROUPS); fragment() -> Fragment; search() ->
    rows | None; mark_chosen() -> the number of atoms selected on the model; near (QDoubleSpinBox, Å) and
    find_pairs() -> the pairs of places nearer than it (crystal_fragments.pairs), told in pairs_info.
§7 TESTS tests/gui/test_gui_crystal.py::test_a_fragment_searched_in_a_crystal.
"""

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import crystal_fragments as cf


class FragmentWindow(QDialog):
    def __init__(self, parent, crystal, studio=None):
        super().__init__(parent)
        self.crystal, self.studio, self.found, self.chosen = crystal, studio, None, None
        self.setWindowTitle(tr('Найти фрагмент · ') + (crystal.title or 'CIF'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItem(tr('Атомы, выделенные на модели'), 'chosen')
        self.kind.addItem(tr('По SMILES'), 'smiles')  # 0.317.0: a fragment drawn apart from the crystal
        for k, group in enumerate(cf.GROUPS):
            self.kind.addItem(tr(group.name), k)
        selected = self._selected()
        self.kind.setCurrentIndex(0 if len(selected) >= 2 else 2)
        row.addWidget(self.kind, 1)
        row.addWidget(help_button(tr(
            'Фрагмент ищется во всём кристалле — по элементам и связям, как связи нарисованы на модели. Выделите на '
            'модели связанные атомы (до 30) или возьмите группу из списка: у групп задано и число связей атомов '
            '(O гидроксила — две, O карбонила — одна). Места, одинаковые по симметрии, — одна строка с их числом в '
            'ячейке; выбранная строка выделяется на модели.')))
        row.addWidget(action_button(tr('Найти'), self.search, 'search'))
        layout.addLayout(row)
        drawn = QHBoxLayout()
        self.smiles = QLineEdit()
        self.smiles.setPlaceholderText(tr('SMILES фрагмента: CC(=O)O, c1ccncc1…'))
        self.smiles.returnPressed.connect(self.search)
        drawn.addWidget(self.smiles, 1)
        self.hydrogens = QCheckBox(tr('с атомами H'))
        self.hydrogens.setToolTip(tr('Без H — тяжёлые атомы и связи между ними, у атомов могут быть и другие связи '
                                     '(подструктура). С H — все атомы SMILES, у каждого ровно столько связей '
                                     '(молекула целиком; в CIF должны быть атомы водорода).'))
        drawn.addWidget(self.hydrogens)
        self.drawn = QWidget()
        self.drawn.setLayout(drawn)
        drawn.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.drawn)
        self.kind.currentIndexChanged.connect(lambda *_: self.drawn.setVisible(self.kind.currentData() == 'smiles'))
        self.drawn.setVisible(False)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Атомы'), tr('Молекула'), tr('Число в ячейке')])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self.mark_chosen)
        layout.addWidget(self.table, 1)
        # two places near each other — the carboxylic dimers, rings stacked (Mercury: a contact between fragments)
        near = QHBoxLayout()
        near.addWidget(QLabel(tr('Пары мест ближе')))
        self.near = QDoubleSpinBox()
        self.near.setRange(0.5, 6.0)
        self.near.setDecimals(2)
        self.near.setSingleStep(0.1)
        self.near.setSuffix(' Å')
        self.near.setValue(2.5)
        near.addWidget(self.near)
        near.addWidget(action_button(tr('Найти пары'), self.find_pairs, 'search'))
        near.addStretch(1)
        layout.addLayout(near)
        self.pairs_info = QLabel()
        self.pairs_info.setWordWrap(True)
        layout.addWidget(self.pairs_info)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(560, 400)

    def _viewer(self):
        return getattr(self.studio, 'viewer', None) if self.studio is not None else None

    def _selected(self):
        viewer = self._viewer()
        return sorted(getattr(viewer, 'selected', ()) or ()) if viewer is not None else []

    def fragment(self):
        key = self.kind.currentData()
        if key == 'chosen':
            viewer = self._viewer()
            molecule = getattr(viewer, 'molecule', None) if viewer is not None else None
            if molecule is None:
                raise ValueError(tr('Модели нет: откройте кристалл в Компасе.'))
            return cf.from_model(molecule, self._selected())
        if key == 'smiles':
            return cf.from_smiles(self.smiles.text(), self.hydrogens.isChecked())
        return cf.GROUPS[key]

    def search(self):
        try:
            fragment = self.fragment()
            found = cf.find(self.crystal, fragment)
        except ValueError as exc:
            self.info.setText(str(exc))
            self.table.setRowCount(0)
            return None
        self.found, self.chosen = found, fragment
        self.table.setRowCount(len(found.rows))
        for k, (text, n, formula) in enumerate(found.rows):
            for c, value in enumerate((text, formula or tr('каркас'), str(n))):
                self.table.setItem(k, c, QTableWidgetItem(value))
        total = sum(n for _, n, _ in found.rows)
        name = tr(fragment.name)
        if not found.rows:
            self.info.setText(tr('{}: в кристалле нет.').format(name))
        else:
            self.info.setText(tr('{}: {} в ячейке, {} разных по симметрии.').format(name, total, len(found.rows))
                              + (tr(' Поиск остановлен на {} местах.').format(cf.MAX_PLACES) if found.full else ''))
        return list(found.rows)

    def find_pairs(self):
        if self.found is None and self.search() is None:
            return None
        found = cf.pairs(self.crystal, self.found, self.near.value())
        if not found:
            self.pairs_info.setText(tr('Пар мест ближе {} Å нет.').format(f'{self.near.value():.2f}'))
            return ()
        from modules.compass.chemistry import crystal as cr

        cell = cr.unit_cell(self.crystal)
        first = found[0]
        self.pairs_info.setText(tr('Пар мест ближе {} Å: {} в ячейке; ближайшая — {} Å, {}···{}.').format(
            f'{self.near.value():.2f}', len(found), f'{first.distance:.3f}', cell[first.atoms[0]][4],
            cell[first.atoms[1]][4]))
        return found

    def mark_chosen(self):
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        viewer = self._viewer()
        if not rows or self.found is None or viewer is None or getattr(viewer, 'molecule', None) is None:
            return 0
        names = {self.found.rows[r][0] for r in rows if r < len(self.found.rows)}
        allowed = {r[0] for r in self.found.rows}
        places = cf.on_model(viewer.molecule, self.crystal, self.chosen, allowed)
        atoms = sorted({k for name in names for place in places.get(name, ()) for k in place})
        if not atoms:
            self.info.setText(tr('Этого места нет на модели целиком: постройте блок ячеек или целые молекулы.'))
            return 0
        viewer.set_selection(atoms)
        viewer.update()
        return len(atoms)


def show(studio):
    shown = getattr(studio, 'crystal', None)
    crystal = shown[0] if isinstance(shown, tuple) and shown else shown
    if crystal is None:
        studio.notify(tr('Откройте файл CIF: «Файл → Открыть…».'), 6000)
        return None
    window = FragmentWindow(studio if isinstance(studio, QWidget) else None, crystal, studio)
    studio._fragment_window = window
    window.show()
    return window
