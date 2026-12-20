"""The page «На модели» of the left panel of a crystal tab: everything drawn over the model of the crystal, in one
place — polyhedra, symmetry, contacts, the experiment, channels and the underlying net.

§1 PURPOSE
    The owner (2026-12-03): «А накладывание полиэдров не добавить в левой панели, где оптимизация и частоты?» →
    «Давай все сразу». The marks were spread over the menu «Вид кристалла» and the windows of the analyses; here they
    are switches of one page of the drawer (TrajectoryDrawer, page 'overlays'), offered only on a crystal tab.
§2 SECTIONS
    Полиэдры — the coordination polyhedra of the metals (crystal_tool.set_polyhedra_shown) and the Voronoi – Dirichlet
        polyhedra of the independent atoms ticked in a list (set_voronoi_labels).
    Симметрия — the symmetry elements, the nodes of the Bravais lattice, the molecules coloured by symmetry.
    Контакты — the hydrogen bonds and short contacts (set_contacts_shown), the rings with π–π and C–H···π.
    Эксперимент — the displacement ellipsoids (only when the file has them).
    Каналы — the voids for a probe radius (voids_window.show_voids) or the path of an ion (channels_window.show_path):
        one surface at a time, as every surface on the model.
    Сетка — the underlying net (set_net_shown: atoms, ligands or ligands and clusters as nodes; bonds only between
        different elements) with its RCSR name and point symbol.
§4 SPECIFICATION
    CrystalOverlays(studio): refresh() — the switches follow the crystal of the tab and the state of crystal_tool;
    the widgets coord, voronoi (a holder of voronoi_boxes, QCheckBox), symmetry, lattice, tints, contacts, rings, ellipsoids, voids, probe, path,
    mobile, radius, net, nodes, hetero, net_info.
§7 TESTS tests/gui/test_gui_crystal.py::test_the_page_on_the_model_of_a_crystal.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QScrollArea,
                               QVBoxLayout, QWidget)

from azimuth.i18n import tr


def _crystal(studio):
    shown = getattr(studio, 'crystal', None)
    return shown[0] if isinstance(shown, tuple) and shown else shown


class CrystalOverlays(QScrollArea):
    def __init__(self, studio, parent=None):
        super().__init__(parent)
        self.studio = studio
        self._data = None
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # the drawer is narrow: no sideways
        body = QWidget()
        self.setWidget(body)
        self.column = QVBoxLayout(body)
        self.column.setContentsMargins(0, 0, 4, 0)
        self.column.setSpacing(6)

        self._section(tr('Полиэдры'))
        self.coord = self._check(tr('Координационные полиэдры металлов'), self._coord,
                                 tr('Многогранники из ближайших соседей атомов металлов: октаэдр NaCl₆, куб CsCl₈…'))
        note = QLabel(tr('Полиэдры Вороного – Дирихле атомов:'))
        note.setObjectName('subtitle')
        self.column.addWidget(note)
        # the atoms as switches in rows that wrap, as the other switches of the page — a list of its own was a box
        # with a scroll of its own, its ticks cut at the edge (the owner, 2026-12-03: «чекбоксы там не влезают у
        # полиэдров»)
        from azimuth.ui import flow_layout

        self.voronoi = QWidget()
        self.voronoi.setToolTip(tr('Отметьте атомы — их полиэдры Вороного – Дирихле появятся на модели'))
        self.voronoi_flow = flow_layout(14)
        self.voronoi_flow.setContentsMargins(0, 0, 0, 0)
        self.voronoi.setLayout(self.voronoi_flow)
        self.voronoi_boxes = []
        self.column.addWidget(self.voronoi)

        self._section(tr('Симметрия'))
        self.symmetry = self._check(tr('Элементы симметрии'), lambda on: self._tool('set_symmetry_shown', on))
        self.lattice = self._check(tr('Узлы решётки Браве'), lambda on: self._tool('set_lattice_shown', on))
        self.tints = self._check(tr('Окраска молекул по симметрии'), lambda on: self._tool('set_tints_shown', on))

        self._section(tr('Контакты'))
        self.contacts = self._check(tr('Водородные связи и контакты'), lambda on: self._tool('set_contacts_shown', on),
                                    tr('Связи и контакты короче суммы ван-дер-ваальсовых радиусов — пунктиром'))
        self.rings = self._check(tr('Кольца, π–π и C–H···π на модели'),
                                 lambda on: self._tool('set_ring_marks_shown', on))

        self._section(tr('Эксперимент'))
        self.ellipsoids = self._check(tr('Эллипсоиды смещений (50 %)'),
                                      lambda on: self._tool('set_ellipsoids_shown', on))

        self._section(tr('Каналы'))
        row = QHBoxLayout()
        self.voids = QCheckBox(tr('Пустоты, проба'))
        self.voids.toggled.connect(self._voids)
        self.probe = self._spin(1.2, 0.2, 3.0, 1)
        self.probe.valueChanged.connect(lambda *_: self._voids(self.voids.isChecked()))
        row.addWidget(self.voids)
        row.addWidget(self.probe)
        row.addStretch(1)
        self.column.addLayout(row)
        self.path = QCheckBox(tr('Путь иона'))
        self.path.toggled.connect(self._path)
        self.column.addWidget(self.path)
        row = QHBoxLayout()
        row.addSpacing(22)  # under the text of «Путь иона»; no label — the drawer is narrow, the tip says what it is
        self.mobile = QComboBox()
        self.mobile.setToolTip(tr('Подвижный ион:') + ' ' +
                               tr('Атомы этого элемента убираются из каркаса: по каналам движутся они сами'))
        self.mobile.currentIndexChanged.connect(self._mobile)
        self.radius = self._spin(1.0, 0.1, 4.0, 2)
        self.radius.setToolTip(tr('Радиус иона:'))
        self.radius.valueChanged.connect(lambda *_: self._path(self.path.isChecked()))
        row.addWidget(self.mobile)
        row.addWidget(self.radius)
        row.addStretch(1)
        self.column.addLayout(row)

        self._section(tr('Сетка кристалла'))  # «Сетка» is the grid of a calculation: one key, one translation
        self.net = self._check(tr('Базовая сетка на модели'), lambda on: self._net(),
                               tr('Узлы и рёбра сетки кристалла (как «Топология сетки…») поверх атомов'))
        row = QHBoxLayout()
        self.nodes = QComboBox()
        for key, text in (('atoms', 'Узлы — атомы'), ('ligands', 'Лиганды — узлы'),
                          ('clusters', 'Лиганды и кластеры — узлы')):
            self.nodes.addItem(tr(text), key)
        self.nodes.currentIndexChanged.connect(lambda *_: self._net())
        row.addWidget(self.nodes, 1)
        self.column.addLayout(row)
        self.hetero = self._check(tr('Только связи между разными элементами'), lambda on: self._net())
        self.net_info = QLabel()
        self.net_info.setObjectName('subtitle')
        self.net_info.setWordWrap(True)
        self.column.addWidget(self.net_info)
        self.column.addStretch(1)

    # -- building ------------------------------------------------------------------------
    def _section(self, title):
        label = QLabel(title)
        label.setObjectName('cardtitle')
        self.column.addSpacing(4)
        self.column.addWidget(label)

    def _check(self, text, slot, tip=''):
        box = QCheckBox(text)
        if tip:
            box.setToolTip(tip)
        box.toggled.connect(slot)
        self.column.addWidget(box)
        return box

    def _spin(self, value, low, high, decimals):
        box = QDoubleSpinBox()
        box.setRange(low, high)
        box.setDecimals(decimals)
        box.setSingleStep(0.1 if decimals == 1 else 0.05)
        box.setSuffix(' Å')
        box.setValue(value)
        return box

    # -- the state -----------------------------------------------------------------------
    def refresh(self):
        """The switches of the crystal shown: what can be drawn, what is drawn (the state of crystal_tool)."""
        from modules.compass.chemistry import crystal_symmetry as cs

        data = _crystal(self.studio)
        tool = getattr(self.studio, 'crystal_tool', None)
        boxes = (self.coord, self.symmetry, self.lattice, self.tints, self.contacts, self.rings, self.ellipsoids,
                 self.net, self.hetero)
        for box in boxes:
            box.blockSignals(True)
        if data is not self._data:
            self._data = data
            for box in self.voronoi_boxes:
                self.voronoi_flow.removeWidget(box)
                box.deleteLater()
            self.voronoi_boxes = []
            for label in dict.fromkeys(site.label for site in (data.sites if data is not None else ())):
                box = QCheckBox(label)
                box.toggled.connect(lambda *_: self._voronoi())
                self.voronoi_flow.addWidget(box)
                self.voronoi_boxes.append(box)
            self.mobile.blockSignals(True)
            self.mobile.clear()
            self.mobile.addItem('—', '')
            for symbol in sorted({site.symbol for site in (data.sites if data is not None else ())}):
                self.mobile.addItem(symbol, symbol)
            self.mobile.blockSignals(False)
            for box in (self.voids, self.path):
                box.blockSignals(True)
                box.setChecked(False)
                box.blockSignals(False)
        state = (lambda name: bool(getattr(tool, name, False))) if tool is not None else (lambda name: False)
        metals = data is not None and any(s.symbol not in cs.NONMETALS for s in data.sites)
        adp = data is not None and any(s.u or s.u_iso > 0 for s in data.sites)
        for box, name, enabled in ((self.coord, 'polyhedra_shown', metals), (self.symmetry, 'symmetry_shown', True),
                                   (self.lattice, 'lattice_shown', True), (self.tints, 'tints_shown', True),
                                   (self.contacts, 'contacts_shown', True), (self.rings, 'ring_marks_shown', True),
                                   (self.ellipsoids, 'ellipsoids_shown', adp), (self.net, 'net_shown', True)):
            box.setEnabled(data is not None and enabled)
            box.setChecked(state(name))
        self.hetero.setChecked(state('net_hetero'))
        if not metals:
            self.coord.setToolTip(tr('В кристалле нет атомов металлов'))
        if not adp:
            self.ellipsoids.setToolTip(tr('В файле нет параметров смещения атомов (U или B)'))
        labels = set(getattr(tool, 'voronoi_labels', set())) if tool is not None else set()
        for box in self.voronoi_boxes:
            box.blockSignals(True)
            box.setChecked(box.text() in labels)
            box.blockSignals(False)
        for box in boxes:
            box.blockSignals(False)
        self._net_text(getattr(tool, 'net_found', None) if tool is not None else None)

    def _tool(self, name, on):
        tool = getattr(self.studio, 'crystal_tool', None)
        if tool is not None and _crystal(self.studio) is not None:
            return getattr(tool, name)(on)
        return None

    def _coord(self, on):
        return self._tool('set_polyhedra_shown', on)

    def _voronoi(self):
        labels = {box.text() for box in self.voronoi_boxes if box.isChecked()}
        return self._tool('set_voronoi_labels', labels)

    def _surface_off(self, other):
        other.blockSignals(True)
        other.setChecked(False)
        other.blockSignals(False)

    def _clear_surface(self):
        surfaces = getattr(self.studio, 'surface_tool', None)
        if surfaces is not None and getattr(self.studio, 'surface_source', None) is not None:
            surfaces.clear_surface()

    def _voids(self, on):
        from modules.compass.actions import voids_window
        from modules.compass.chemistry import crystal_voids

        data = _crystal(self.studio)
        if not on or data is None:
            self._clear_surface()
            return False
        self._surface_off(self.path)
        result = crystal_voids.voids(data, self.probe.value(), 0.3)
        if not voids_window.show_voids(self.studio, data, result):
            self._surface_off(self.voids)
            self._clear_surface()
            self.studio.notify(tr('Пустот для пробы {} Å нет.').format(f'{self.probe.value():.1f}'), 6000)
            return False
        return True

    def _mobile(self):
        from modules.compass.chemistry import crystal_channels as ch

        symbol = self.mobile.currentData()
        data = _crystal(self.studio)
        if symbol and data is not None:
            r = ch.ion_radius(data, symbol)
            if r:
                self.radius.blockSignals(True)
                self.radius.setValue(r)
                self.radius.blockSignals(False)
        self._path(self.path.isChecked())

    def _path(self, on):
        from modules.compass.actions import channels_window
        from modules.compass.chemistry import crystal_channels as ch

        data = _crystal(self.studio)
        if not on or data is None:
            self._clear_surface()
            return False
        self._surface_off(self.voids)
        mobile = [self.mobile.currentData()] if self.mobile.currentData() else []
        try:
            found = ch.channels(data, mobile, bool(mobile), 0.2)
        except ValueError as exc:
            self.studio.notify(str(exc), 8000)
            self._surface_off(self.path)
            return False
        shown = channels_window.show_path(self.studio, data, found, self.radius.value())
        if not shown:
            self._surface_off(self.path)
            self._clear_surface()
            self.studio.notify(tr('Ион радиуса {} Å не проходит — показывать нечего.').format(
                f'{self.radius.value():.2f}'), 6000)
            return False
        return True

    def _net(self):
        tool = getattr(self.studio, 'crystal_tool', None)
        if tool is None or _crystal(self.studio) is None:
            return None
        found = tool.set_net_shown(self.net.isChecked(), self.nodes.currentData(), self.hetero.isChecked())
        self._net_text(found)
        return found

    def _net_text(self, found):
        from modules.compass.chemistry import crystal_topology as ct

        if found is None or not self.net.isChecked():
            self.net_info.setText('')
            return
        name = tr('сетка {}').format(found.net) if found.net else tr('сетка не из таблицы')
        self.net_info.setText(f'{name} · {ct.total_text(found.kinds)}')
