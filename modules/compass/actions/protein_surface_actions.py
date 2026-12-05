"""«Белок → Поверхность белка» (0.338.0): the SES or the SAS of the protein (chemistry/protein_surface.py) on the model,
coloured by the hydrophobicity, the Coulomb potential, the kind of residue or the chain; the solvent-accessible areas
by residue in a report. Methods of ProteinTool (self.port — its port)."""

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from azimuth.i18n import tr
from azimuth.ui import smooth


def build_surface_menu(self):
    from modules.compass.chemistry import protein_surface as ps

    menu = smooth(QMenu(tr('Поверхность белка'), self.port.parent))
    self.surface_kind, self.surface_mode = 'ses', 'hydrophobic'
    self.surface_kind_actions, self.surface_mode_actions = {}, {}
    kinds, modes = QActionGroup(menu), QActionGroup(menu)
    for key, title in ps.KINDS.items():
        item = QAction(tr(title), menu, checkable=True)
        item.setChecked(key == self.surface_kind)
        item.triggered.connect(lambda checked=False, k=key: self.show_protein_surface(kind=k))
        kinds.addAction(item)
        menu.addAction(item)
        self.surface_kind_actions[key] = item
    menu.addSeparator()
    for key, title in ps.MODES.items():
        item = QAction(tr(title), menu, checkable=True)
        item.setChecked(key == self.surface_mode)
        item.triggered.connect(lambda checked=False, k=key: self.show_protein_surface(mode=k))
        modes.addAction(item)
        menu.addAction(item)
        self.surface_mode_actions[key] = item
    menu.addSeparator()
    # «Площадь по остаткам…» — a report, not a view: in the menu «Белок» beside the surface (0.344.0)
    self.areas_action = QAction(tr('Площадь по остаткам…'), self.port.parent)
    self.areas_action.setToolTip(tr('Площадь, доступная растворителю, каждого остатка (Шрейк — Рапли): абсолютная и '
                                    'доля от остатка в Gly-X-Gly'))
    self.areas_action.triggered.connect(lambda *_: self.protein_areas())
    self.surface_clear_action = menu.addAction(tr('Убрать поверхность белка'))
    self.surface_clear_action.triggered.connect(lambda *_: self.clear_protein_surface())
    menu.aboutToShow.connect(lambda: self.surface_clear_action.setEnabled(self.protein_surface_shown()))
    self.surface_menu = menu
    return menu


def _molecule(self):
    """The structure of the table with the residues of the model (the table keeps only the atoms)."""
    from dataclasses import replace

    molecule = self.port.molecule()
    shown = getattr(self.port.viewer(), 'molecule', None)
    if not molecule.residues and shown is not None and shown.residues and len(shown.residues) == len(molecule.atoms):
        molecule = replace(molecule, residues=shown.residues)
    return molecule


def protein_surface_shown(self):
    s = self.port.viewer().surface
    return bool(s) and s.get('kind') == 'protein'


def clear_protein_surface(self):
    viewer = self.port.viewer()
    if protein_surface_shown(self):
        viewer.surface = None
        viewer.update()


def _meshes(grid, molecule, mode, target):
    from dataclasses import replace

    from modules.compass.chemistry import protein_surface as ps
    from modules.compass.view import surfaces

    mesh = surfaces.isosurface(grid.cube, grid.level, target=target, color='#b8c4d0')
    if mesh is None:
        return [], None
    painted, legend = ps.colors(grid, mesh, molecule, mode)
    return [replace(mesh, colors=painted)], legend


def show_protein_surface(self, kind=None, mode=None):
    """The surface of the protein on the model (kind 'ses' | 'sas', mode of MODES); the grid is kept while the
    structure is the same, so a new colour builds nothing but the colours. -> True when shown."""
    from modules.compass.chemistry import protein_surface as ps
    from modules.compass.view import surfaces

    self.surface_kind = kind or self.surface_kind
    self.surface_mode = mode or self.surface_mode
    for key, item in self.surface_kind_actions.items():
        item.setChecked(key == self.surface_kind)
    for key, item in self.surface_mode_actions.items():
        item.setChecked(key == self.surface_mode)
    molecule = _molecule(self)
    viewer = self.port.viewer()
    key = (molecule.atoms, molecule.residues, self.surface_kind)
    grid = self._surface_grid[1] if getattr(self, '_surface_grid', None) and self._surface_grid[0] == key else None
    try:
        if grid is None:
            grid = ps.surface(molecule, self.surface_kind)
            self._surface_grid = (key, grid)
        meshes, legend = _meshes(grid, molecule, self.surface_mode, surfaces.TARGET)
    except (ValueError, MemoryError) as exc:
        self.port.error(exc)
        return False
    if not meshes:
        self.port.notify(tr('Поверхность не получилась.'), 6000)
        return False
    title = tr(ps.KINDS[self.surface_kind]) + ' · ' + tr(ps.MODES[self.surface_mode])
    shown, mode = grid, self.surface_mode
    viewer.surface = {
        'kind': 'protein', 'atoms': viewer.molecule.atoms if viewer.molecule else molecule.atoms, 'meshes': meshes,
        'opacity': 1.0, 'legend': title, 'limit': None, 'scale': 'gradient' if legend else None, 'range': None,
        'gradient': legend, 'markers': [], 'fine': None,
        'build': lambda target: _meshes(shown, molecule, mode, target)[0],
    }
    viewer.update()
    return True


def protein_areas(self, path=None):
    """The report of the areas by residue (path: also the CSV there, without asking — the tests). -> Areas."""
    from modules.compass.chemistry import protein_surface as ps

    molecule = _molecule(self)
    try:
        areas = ps.residue_areas(molecule)
    except ValueError as exc:
        self.port.error(exc)
        return None
    if path is not None:
        _write(areas, path)
    if self.port.report is not None:
        self.port.report(tr('Площадь поверхности белка'), ps.report(areas, molecule.title),
                         [(tr('Сохранить CSV…'), lambda: _ask_and_write(self, areas, molecule.title))])
    return areas


def _write(areas, path):
    from modules.compass.chemistry import protein_surface as ps

    with open(path, 'w', encoding='utf-8-sig', newline='') as handle:
        handle.write(ps.csv_text(areas))
    return path


def _ask_and_write(self, areas, name):
    from PySide6.QtWidgets import QFileDialog

    path, _ = QFileDialog.getSaveFileName(self.port.parent, tr('Сохранить таблицу'), (name or 'sasa') + '_sasa.csv',
                                          'CSV (*.csv)')
    return _write(areas, path) if path else None
