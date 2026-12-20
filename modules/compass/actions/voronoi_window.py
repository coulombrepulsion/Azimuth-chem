"""«Кристалл → Структура и упаковка → Полиэдры Вороного – Дирихле…»: the polyhedra of the independent atoms
(crystal_voronoi.polyhedra) — a row per atom: element, number of faces, volume, R_sd, G3; the faces of the atom chosen
below: neighbour, distance, solid angle (% of 4π), area.

§4 SPECIFICATION
    show(studio) -> VoronoiWindow | None; VoronoiWindow(parent, crystal): atoms, faces (QTableWidget); find() -> the
    polyhedra | None (the reason in info); choose(row) fills the faces; show_on_model() -> bool (viewer.polyhedra).
§7 TESTS tests/gui/test_gui_crystal.py::test_the_voronoi_polyhedra_of_a_crystal.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QHeaderView, QLabel, QSplitter, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import crystal_voronoi as cv


def _table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    return table


class VoronoiWindow(QDialog):
    def __init__(self, parent, crystal, studio=None):
        super().__init__(parent)
        self.crystal, self.found, self.studio = crystal, (), studio
        self.setWindowTitle(tr('Полиэдры Вороного – Дирихле · ') + (crystal.title or 'CIF'))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.info = QLabel()
        self.info.setWordWrap(True)
        row.addWidget(self.info, 1)
        row.addWidget(help_button(tr(
            'Полиэдр Вороного – Дирихле атома — часть пространства, которая ближе к нему, чем к любому другому атому; '
            'его грани лежат на плоскостях, делящих пополам отрезки до соседей. Каждая грань — сосед, а её телесный '
            'угол Ω (доля от 4π) показывает, насколько контакт силён, без радиусов и границы расстояния: у связей — '
            'большие грани, у дальних соседей — малые. Полиэдры заполняют ячейку целиком: V — объём, приходящийся на '
            'атом, R_sd — радиус шара того же объёма, G3 — насколько полиэдр близок к шару (у шара 0,0770, у куба '
            '0,0833). Как «полиэдры Вороного – Дирихле» в ToposPro.')))
        layout.addLayout(row)
        split = QSplitter(Qt.Orientation.Vertical)
        self.atoms = _table([tr('Атом'), tr('Элемент'), tr('Граней'), 'V, Å³', 'R_sd, Å', 'G3'])
        self.atoms.itemSelectionChanged.connect(lambda: self.choose(self.atoms.currentRow()))
        self.faces = _table([tr('Сосед'), 'd, Å', 'Ω, %', 'S, Å²'])
        split.addWidget(self.atoms)
        split.addWidget(self.faces)
        layout.addWidget(split, 1)
        bottom = QHBoxLayout()
        bottom.addWidget(action_button(tr('Показать на модели'), self.show_on_model, 'morphology'))
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(560, 560)

    def find(self):
        try:
            self.found = cv.polyhedra(self.crystal)
        except ValueError as exc:
            self.found = ()
            self.atoms.setRowCount(0)
            self.faces.setRowCount(0)
            self.info.setText(str(exc))
            return None
        self.atoms.setRowCount(len(self.found))
        for k, p in enumerate(self.found):
            for c, value in enumerate((p.label, p.symbol, str(p.cn), f'{p.volume:.3f}', f'{p.rsd:.3f}',
                                       f'{p.g3:.5f}')):
                self.atoms.setItem(k, c, QTableWidgetItem(value))
        self.info.setText(tr('Независимых атомов: {}. Выберите атом — внизу его грани, от самой большой.').format(
            len(self.found)))
        if self.found:
            self.atoms.selectRow(0)
            self.choose(0)
        return self.found

    def choose(self, row):
        if not 0 <= row < len(self.found):
            return
        faces = self.found[row].faces
        self.faces.setRowCount(len(faces))
        for k, f in enumerate(faces):
            for c, value in enumerate((f.label, f'{f.distance:.3f}', f'{f.omega:.2f}', f'{f.area:.3f}')):
                self.faces.setItem(k, c, QTableWidgetItem(value))


    def show_on_model(self):
        """The polyhedron of the atom chosen on its copy nearest the centre of the model (as the coordination
        polyhedra: translucent faces in the colour of the atom), added to those already drawn
        (crystal_tool.set_voronoi_labels; the page «На модели» of the left panel lists them); False when there is
        nothing to show."""
        from modules.compass.chemistry import crystal as cr

        row = self.atoms.currentRow()
        viewer = getattr(self.studio, 'viewer', None)
        molecule = getattr(viewer, 'molecule', None)
        if not 0 <= row < len(self.found) or molecule is None or not molecule.atoms:
            return False
        if not cv.model_faces(self.found[row], molecule, cr.model_sites(self.crystal, molecule)):
            self.info.setText(tr('Атома {} нет на модели.').format(self.found[row].label))
            return False
        tool = getattr(self.studio, 'crystal_tool', None)
        if tool is None:
            return False
        tool.set_voronoi_labels(set(getattr(tool, 'voronoi_labels', set())) | {self.found[row].label})
        overlays = getattr(self.studio, 'crystal_overlays', None)
        if overlays is not None:
            overlays.refresh()
        return True


def show(studio):
    shown = getattr(studio, 'crystal', None)
    crystal = shown[0] if isinstance(shown, tuple) and shown else shown
    if crystal is None:
        studio.notify(tr('Откройте файл CIF: «Файл → Открыть…».'), 6000)
        return None
    window = VoronoiWindow(studio if isinstance(studio, QWidget) else None, crystal, studio)
    studio._voronoi_window = window
    window.show()
    window.find()
    return window
