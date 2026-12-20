"""«Кристалл → Межмолекулярные взаимодействия → Найти контакт…»: the contacts of a pair of elements up to a chosen
distance (crystal_motifs.pair_contacts) — a table grouped by symmetry as in the contacts window, the rows chosen drawn
on the model.

§4 SPECIFICATION
    show(studio) -> MotifWindow | None; MotifWindow(parent, crystal, studio): a, b (QLineEdit, elements), d_min, d_max
    (QDoubleSpinBox, Å); search() -> rows [(kind, atoms, d, Σr, angle, count)] | None; mark_chosen() -> lines on the
    model.
§7 TESTS tests/gui/test_gui_crystal.py::test_a_contact_searched_in_a_crystal.
"""

from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_contacts as cc
from modules.compass.chemistry import crystal_motifs as cm


class MotifWindow(QDialog):
    def __init__(self, parent, crystal, studio=None):
        super().__init__(parent)
        self.crystal, self.studio, self.contacts = crystal, studio, []
        self.setWindowTitle(tr('Найти контакт · ') + (crystal.title or 'CIF'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        elements = sorted({site.symbol for site in crystal.sites})
        self.a, self.b = QLineEdit(elements[-1] if elements else 'Cl'), QLineEdit(elements[-1] if elements else 'Cl')
        for box in (self.a, self.b):
            box.setMaximumWidth(60)
        row.addWidget(self.a)
        row.addWidget(QLabel('···'))
        row.addWidget(self.b)
        self.d_min, self.d_max = QDoubleSpinBox(), QDoubleSpinBox()
        for box, value in ((self.d_min, 0.0), (self.d_max, 4.0)):
            box.setRange(0.0, cm.MAX_DISTANCE)
            box.setDecimals(2)
            box.setSingleStep(0.1)
            box.setSuffix(' Å')
            box.setValue(value)
        row.addWidget(QLabel(tr('от')))
        row.addWidget(self.d_min)
        row.addWidget(QLabel(tr('до')))
        row.addWidget(self.d_max)
        row.addStretch(1)
        row.addWidget(help_button(tr(
            'Контакты пары элементов между атомами, не связанными через три связи и меньше: галогены (Cl···Cl, '
            'I···N), S···O, стопки C···C — на любом расстоянии до заданного, не только короче суммы ван-дер-ваальсовых '
            'радиусов. Строки, одинаковые по симметрии, объединены; выбранная строка показывается на модели. В '
            'каркасах (соли, металлы) соседние атомы связаны, и контактов между ними нет.')))
        row.addWidget(action_button(tr('Найти'), self.search, 'search'))
        layout.addLayout(row)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr('Тип'), tr('Атомы'), 'd, Å', 'd/Σr', tr('Угол, °'), tr('Число')])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self.mark_chosen)
        layout.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(620, 420)

    def search(self):
        try:
            found = cm.pair_contacts(self.crystal, self.a.text(), self.b.text(), self.d_max.value(), self.d_min.value())
        except ValueError as exc:
            self.info.setText(str(exc))
            return None
        atoms = cr.unit_cell(self.crystal)
        rows = cc.grouped(found, atoms)
        self.contacts = cc.row_contacts(found, atoms)
        self.table.setRowCount(len(rows))
        for k, (kind, text, d, total, angle, count) in enumerate(rows):
            for c, value in enumerate((cc.name(kind), text, f'{d:.3f}', f'{d / total:.2f}' if total else '',
                                       '' if angle is None else f'{angle:.1f}', str(count))):
                self.table.setItem(k, c, QTableWidgetItem(value))
        pair = f'{self.a.text().strip().capitalize()}···{self.b.text().strip().capitalize()}'
        self.info.setText(tr('{} от {} до {} Å: {} контактов в ячейке, {} разных.').format(
            pair, f'{self.d_min.value():.2f}', f'{self.d_max.value():.2f}', len(found), len(rows)) if rows else
            tr('{}: контактов от {} до {} Å нет.').format(pair, f'{self.d_min.value():.2f}',
                                                         f'{self.d_max.value():.2f}'))
        return rows

    def mark_chosen(self):
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        chosen = [c for r in rows if r < len(self.contacts) for c in self.contacts[r]]
        if not chosen or self.studio is None:
            return 0
        lines = self.studio.crystal_tool.show_contacts_on_model(self.crystal, chosen, None, select=True)
        if not lines:
            self.info.setText(tr('Этого контакта нет на модели: его второй атом — в соседней молекуле. Постройте блок '
                                 'ячеек побольше.'))
        return lines


def show(studio):
    shown = getattr(studio, 'crystal', None)
    crystal = shown[0] if isinstance(shown, tuple) and shown else shown
    if crystal is None:
        studio.notify(tr('Откройте файл CIF: «Файл → Открыть…».'), 6000)
        return None
    window = MotifWindow(studio if isinstance(studio, QWidget) else None, crystal, studio)
    studio._motif_window = window
    window.show()
    return window
