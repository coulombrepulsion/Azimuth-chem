"""«Проект → Реакция из уравнения…» (0.351.0): the window of azimuth/reaction_input.py — the equation, a row per
species (its coefficient, side, the source of its structure, what was found: the kind, the formula, the charge and
the multiplicity), «Добавить в проект и отметить для расчёта».

§4 SPECIFICATION
    EquationWindow(parent, project_path, apply, lookup=None): equation (QLineEdit), table (QTableWidget: the column
    SOURCE is edited — the row is built again), note; analyse() -> [Row] | None; built: {name: (Molecule, kind, charge,
    multiplicity)}; accept_rows() -> what apply(rows, built) returns (the window of the project adds the molecules,
    sets the roles and the queue — project_menus.project_reaction_input).
§7 TESTS tests/projects/test_reaction_input.py::test_the_window_of_the_equation_fills_the_project.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QHeaderView, QLineEdit, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from azimuth import projects
from azimuth import reaction_input as ri
from azimuth.i18n import tr
from azimuth.ui import button, help_button, label

NAME, COEFF, SIDE, SOURCE, FOUND = range(5)
HELP = ('Напишите уравнение реакции: «2 NO2 ⇌ N2O4», «CH3COOH + H2O ⇌ CH3COO- + H3O+» (стрелки ⇌, →, -> или = с '
        'пробелами; коэффициент — перед веществом через пробел). Каждое вещество ищется среди молекул проекта по '
        'имени или формуле; если его нет, структура строится из столбца «Структура»: молекула из «Файл → Примеры» '
        '(по названию или формуле), SMILES или название в PubChem (нужна сеть). Формулу вроде CO программа сначала '
        'ищет как название — в SMILES «CO» это метанол; при сомнении впишите SMILES: [C-]#[O+], [N](=O)=O. Заряд — '
        'из [скобок] SMILES или из записи в уравнении (Sr2+, CH3COO-), мультиплетность — по числу электронов; '
        'проверьте их в столбце «Найдено». «Добавить в проект» добавит недостающие молекулы, задаст роли и '
        'коэффициенты и отметит в пакетном режиме те, у которых ещё нет результата. Затем выберите в Секстанте '
        'один метод для всех — «Оптимизация + частоты» — и запустите очередь; когда расчёты закончатся, '
        '«Проект → Константа равновесия…» даст ΔG° и lg K.')


HELP_AQUA = ('Голый ион металла в континуальном растворителе (CPCM, SMD) даёт ошибку энергии сольватации в десятки '
             'ккал/моль, и lg K выходит бессмысленным. Надёжнее схема обмена лигандов: ион берётся аквакомплексом, '
             'а вытесненная вода — продуктом: Sr2+ + L ⇌ SrL2+ превращается в [Sr(H2O)6]2+ + L ⇌ SrL2+ + 6 H2O. '
             'Если в комплексе с лигандом остаётся вода, впишите её в имя и формулу комплекса и уменьшите число '
             'H2O справа. Аквакомплекс строится идеальным многогранником (4 — тетраэдр, 5 — бипирамида, 6 — '
             'октаэдр, 7 — пентагональная бипирамида) с длинами M–O по ковалентным радиусам — его нужно '
             'оптимизировать. Вода в «Константе равновесия» считается чистой жидкостью (55,34 моль/л).')


class EquationWindow(QDialog):
    def __init__(self, parent, project_path, apply, lookup=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Реакция из уравнения'))
        self.project_path, self.apply, self.lookup = project_path, apply, lookup
        self.rows, self.built, self._filling = [], {}, False
        lay = QVBoxLayout(self)
        head = QHBoxLayout()
        head.addWidget(label(tr('Уравнение:'), 'subtitle'))
        self.equation = QLineEdit()
        self.equation.setPlaceholderText('2 NO2 ⇌ N2O4')
        self.equation.returnPressed.connect(self.analyse)
        head.addWidget(self.equation, 1)
        # «clicked» passes its «checked» (False): not a text (0.365.0, the report of 2026-12-07 — «setText(bool)»)
        head.addWidget(button(tr('Разобрать'), lambda *_: self.analyse()))
        head.addWidget(help_button(tr(HELP)))
        lay.addLayout(head)
        exchange = QHBoxLayout()  # 0.352.0: a bare ion of a metal → its aqua complex and the waters it gives up
        self.waters = QSpinBox()
        self.waters.setRange(4, 7)
        self.waters.setValue(6)
        self.waters.setPrefix(tr('воды: '))
        exchange.addWidget(button(tr('Ион металла → аквакомплекс'), self.to_aqua))
        exchange.addWidget(self.waters)
        exchange.addWidget(help_button(tr(HELP_AQUA)))
        exchange.addStretch(1)
        lay.addLayout(exchange)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([tr('Вещество'), 'ν', tr('Сторона'), tr('Структура'), tr('Найдено')])
        self.table.horizontalHeader().setSectionResizeMode(FOUND, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(self._edited)
        lay.addWidget(self.table, 1)
        self.note = label('', 'subtitle')
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        row = QHBoxLayout()
        self.add = button(tr('Добавить в проект и отметить для расчёта'), self.accept_rows)
        self.add.setEnabled(False)
        row.addWidget(self.add)
        row.addStretch(1)
        row.addWidget(button(tr('Закрыть'), self.close))
        lay.addLayout(row)
        self.resize(760, 420)

    def analyse(self, text=None):
        from modules.spectrum.analysis.reaction_constant import parse

        if isinstance(text, str):
            self.equation.setText(text)
        self.built = {}
        try:
            equation = parse(self.equation.text())
            self.rows, note = ri.rows(equation, projects.Project.view(self.project_path))
        except ValueError as exc:
            self.rows = []
            self._fill()
            self.note.setText(str(exc))
            return None
        for row in self.rows:
            self._build(row)
        self._fill()
        self.note.setText(note)
        return self.rows

    def to_aqua(self):
        """The equation rewritten for ligand exchange (reaction_input.aqua) and analysed again."""
        from modules.spectrum.analysis.reaction_constant import parse

        try:
            text = ri.aqua(parse(self.equation.text()), self.waters.value())
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        self.analyse(text)
        return text

    def _build(self, row):
        self.built.pop(row.name, None)
        if row.ident is not None:
            return
        try:
            self.built[row.name] = ri.structure(row.source, row.name, self.lookup)
            row.kind, row.note = self.built[row.name][1], ''
        except ValueError as exc:
            row.kind, row.note = '', str(exc)

    def _found(self, row):
        if row.ident is not None:
            return row.note
        if row.name not in self.built:
            return '✗ ' + row.note
        molecule, kind, charge, multiplicity = self.built[row.name]
        return tr('{}: {}, заряд {:+d}, мультиплетность {}').format(
            tr(ri.KINDS[kind]), molecule.formula, charge, multiplicity)

    def _fill(self):
        self._filling = True
        try:
            self.table.setRowCount(len(self.rows))
            for k, row in enumerate(self.rows):
                cells = (row.name, str(row.coefficient), tr('реагент') if row.role == 'reactant' else tr('продукт'),
                         row.source if row.ident is None else '', self._found(row))
                for column, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    if column != SOURCE or row.ident is not None:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.table.setItem(k, column, item)
            self.table.resizeColumnsToContents()
        finally:
            self._filling = False
        self.add.setEnabled(bool(self.rows) and all(r.ident is not None or r.name in self.built for r in self.rows))

    def _edited(self, item):
        if self._filling or item.column() != SOURCE or item.row() >= len(self.rows):
            return
        row = self.rows[item.row()]
        row.source = item.text().strip()
        self._build(row)
        self._fill()

    def accept_rows(self):
        if not self.add.isEnabled():
            return None
        done = self.apply(self.rows, dict(self.built))
        if done is not None:
            self.close()
        return done
