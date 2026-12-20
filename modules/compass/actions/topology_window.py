"""«Кристалл → Структура и упаковка → Топология сетки…»: the net of a framework crystal (crystal_topology.topology) —
its RCSR name, period and point symbol above, a row per kind of node: element, number in the cell, coordination
number, coordination sequence N₁…N₁₀, td10, point symbol.

§4 SPECIFICATION
    show(studio) -> TopologyWindow | None; TopologyWindow(parent, crystal): hetero, simplify (QCheckBox), skip
    (QLineEdit, elements that are not nodes), nodes (QComboBox: crystal_topology.NODES); find() -> Topology | None
    (the table filled, or the reason in info).
§7 TESTS tests/gui/test_gui_crystal.py::test_the_net_of_a_crystal.
"""

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import crystal_topology as ct

PERIODS = {1: 'цепочка (1D)', 2: 'слой (2D)', 3: 'каркас (3D)'}


class TopologyWindow(QDialog):
    def __init__(self, parent, crystal, studio=None):
        super().__init__(parent)
        self.crystal, self.studio = crystal, studio
        self.setWindowTitle(tr('Топология сетки · ') + (crystal.title or 'CIF'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.hetero = QCheckBox(tr('Только связи между разными элементами'))
        self.hetero.setToolTip(tr('Для солей: NaCl — связи Na–Cl, без Na–Na; CsCl — восемь соседей'))
        self.simplify = QCheckBox(tr('Базовая сетка'))
        self.simplify.setChecked(True)
        self.simplify.setToolTip(tr('Убрать атомы с одной связью и заменить связью атомы с двумя (O в SiO₂)'))
        self.skip = QLineEdit('H')
        self.skip.setMaximumWidth(90)
        self.skip.setToolTip(tr('Элементы через пробел, которые не будут узлами сетки'))
        self.nodes = QComboBox()
        for key, text in (('atoms', 'Узлы — атомы'), ('ligands', 'Лиганды — узлы'),
                          ('clusters', 'Лиганды и кластеры — узлы'), ('chosen', 'Выделенные атомы — узел')):
            self.nodes.addItem(tr(text), key)
        self.nodes.setToolTip(tr('Для металл-органических каркасов: органический лиганд или неорганический кластер '
                                 '(атомы металла с мостиковыми O, OH, галогенами) сворачивается в один узел'))
        row.addWidget(self.hetero)
        row.addWidget(self.simplify)
        row.addWidget(self.nodes)
        row.addWidget(QLabel(tr('Не узлы:')))
        row.addWidget(self.skip)
        row.addStretch(1)
        row.addWidget(help_button(tr(
            'Атомы каркаса — узлы, связи — рёбра бесконечной сетки; её вид не зависит от длин и углов. '
            'Координационная последовательность N₁, N₂, … — сколько узлов в 1, 2, … связях от узла, td10 — их сумма до '
            'десятой с самим узлом. Точечный символ: для каждой пары связей узла — самый короткий цикл через обе, '
            '{6⁶} — шесть пар, все в шестичленных циклах. По ним сетка получает имя из базы RCSR (dia — алмаз, '
            'qtz — кварц, pcu — примитивная кубическая …). «Базовая сетка» — как в ToposPro: атомы с одной связью '
            'убираются, с двумя заменяются связью их соседей (мостиковый O между двумя Si). Для металл-органических '
            'каркасов: «Лиганды — узлы» сворачивает каждый органический лиганд в точку, «Лиганды и кластеры — узлы» — '
            'ещё и каждый неорганический кластер (металлы с мостиковыми O, OH, галогенами): так MOF сводится к '
            'базовой сетке, как в ToposPro. «Выделенные атомы — узел»: группа атомов, выделенная на модели (кластер, '
            'вторичная структурная единица), и все такие же группы кристалла становятся узлами, лиганды — тоже.')))
        row.addWidget(action_button(tr('Найти'), self.find, 'search'))
        layout.addLayout(row)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([tr('Узел'), tr('Элемент'), tr('В ячейке'), tr('КЧ'),
                                              tr('Координационная последовательность'), 'td10', tr('Точечный символ')])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(760, 360)

    def chosen_groups(self):
        return chosen_groups_of(self.studio, self.crystal)

    def find(self):
        try:
            skip = self.skip.text().replace(',', ' ').split()
            nodes = self.nodes.currentData()
            found = ct.topology(self.crystal, hetero=self.hetero.isChecked(), skip=skip,
                                simplify=self.simplify.isChecked(), nodes=nodes,
                                chosen=self.chosen_groups() if nodes == 'chosen' else ())
        except ValueError as exc:
            self.table.setRowCount(0)
            self.info.setText(str(exc))
            return None
        self.table.setRowCount(len(found.kinds))
        for k, kind in enumerate(found.kinds):
            for c, value in enumerate((kind.label, kind.symbol, str(kind.count), str(kind.cn),
                                       ', '.join(map(str, kind.cs)), str(kind.td), ct.point_text(kind.point))):
                self.table.setItem(k, c, QTableWidgetItem(value))
        text = tr('Сетка {}: {}').format(found.net, tr(PERIODS[found.period])) if found.net else \
            tr('Сетка не из таблицы: {}').format(tr(PERIODS[found.period]))
        text += tr(' · точечный символ {} · узлов в ячейке {}, рёбер {}').format(
            ct.total_text(found.kinds), sum(k.count for k in found.kinds), found.edges)
        if found.groups:
            text += tr(' · лигандов и кластеров свёрнуто в узлы: {}').format(found.groups)
        if found.removed:
            text += tr(' · упрощением убрано атомов: {}').format(found.removed)
        if found.parts > 1:
            text += tr(' · несвязанных сеток в ячейке: {}').format(found.parts)
        self.info.setText(text)
        return found


def chosen_groups_of(studio, crystal):
    """The groups of atoms of the cell that are the group chosen on the model and all its copies in the crystal
    (crystal_fragments: the same elements and bonds) — the nodes of «Выделенные атомы — узел»."""
    from modules.compass.chemistry import crystal_fragments as cf

    viewer = getattr(studio, 'viewer', None) if studio is not None else None
    molecule = getattr(viewer, 'molecule', None) if viewer is not None else None
    selected = sorted(getattr(viewer, 'selected', ()) or ()) if viewer is not None else []
    if molecule is None or len(selected) < 2:
        raise ValueError(tr('Выделите на модели связанные атомы узла (два и больше) — например, кластер металла.'))
    found = cf.find(crystal, cf.from_model(molecule, selected))
    return [sorted({atom for atom, _ in place}) for place in found.places]


def show(studio):
    shown = getattr(studio, 'crystal', None)
    crystal = shown[0] if isinstance(shown, tuple) and shown else shown
    if crystal is None:
        studio.notify(tr('Откройте файл CIF: «Файл → Открыть…».'), 6000)
        return None
    window = TopologyWindow(studio if isinstance(studio, QWidget) else None, crystal, studio)
    studio._topology_window = window
    window.show()
    window.find()
    return window
