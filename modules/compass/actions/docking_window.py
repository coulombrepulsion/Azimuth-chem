"""«Расчёт → Докинг (AutoDock Vina)…» of Compass (0.340.0): a ligand docked into the protein of a tab.

§1 PURPOSE
    The owner (2026-12-05, «делай все»: ROADMAP, «Биомолекулы», 10 — «лиганд в карман белка (AutoDock Vina), позы и
    их оценки»). The protein — a tab with a structure from a PDB; the ligand — a group of the PDB itself (redocking:
    the RMSD to its crystal place is told) or the molecule of another tab; the box — around a group of the PDB, around
    the atoms selected on the model, or around the ligand where it stands. Vina from «Установить программы».
§2 ALGORITHM
    chemistry/docking.py writes the PDBQT files and runs Vina (vina_dock.py in the Python of .tools/vina); the poses
    come back as the ligand moved; the table — affinity, kcal/mol, and (a ligand of the PDB) its RMSD to the crystal
    (heavy atoms in the same order, symmetry not minded). «Показать в Компасе» — a new tab: the protein (its waters and
    the group docked left out) with the best pose as the residue LIG; all poses in the steps drawer (energies in
    hartree there, as every step: affinity / 627.5).
§4 SPECIFICATION
    groups(molecule) -> [(key, [atoms])] — the hetero groups of 4 heavy atoms and more, not water; part(molecule,
    atoms, title) -> Molecule; complex_of(receptor, skip, pose) -> Molecule. DockingWindow(parent, python, proteins,
    others, selection, show, cpu=7): receptor, ligand, area (QComboBox), margin, exhaustiveness, count (QSpinBox),
    start() -> [(affinity, pose)] | None, table, note, show_button; DockingTool(window).open_window().
§7 TESTS tests/gui/test_docking_window.py (a fake Python of Vina writes the poses: the ligand shifted).
"""

from dataclasses import replace

from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from azimuth.i18n import tr
from azimuth.ui import button, help_button, label

HELP = ('Лиганд ищет положение в коробке на белке с наименьшей оценкой Vina — «сродством», ккал/моль. Оценка '
        'эмпирическая: её ошибка около 2 ккал/моль, а лучшая поза совпадает с кристаллом (RMSD < 2 Å) примерно у трёх '
        'комплексов из четырёх; сродство — не свободная энергия связывания. Белок жёсткий, вода в коробке не '
        'учитывается. Водороды белка нужны для доноров водородных связей: у PDB без H их можно добавить «Правка → '
        'Атомы, фрагменты и молекулы → Достроить водороды».')
KCAL = 627.5094740631
WATER = {'HOH', 'WAT', 'H2O', 'DOD', 'SOL', 'TIP3'}


def groups(molecule):
    """[(key, [atoms])] — the hetero groups (HETATM, not water) with 4 heavy atoms or more."""
    from modules.compass.chemistry.selection import residues

    info = molecule.residues or ()
    out = []
    for key, atoms in residues(info).items():
        first = info[atoms[0]]
        if not first.hetero or first.residue.upper() in WATER:
            continue
        if sum(1 for k in atoms if molecule.atoms[k].symbol != 'H') >= 4:
            out.append((key, atoms))
    return out


def name_of(key):
    chain, number, insertion, residue = key
    return f'{residue} {chain}{number}{insertion}'.strip()


def part(molecule, atoms, title):
    from azimuth.core import Molecule

    return Molecule(title, tuple(molecule.atoms[k] for k in atoms))


def complex_of(receptor, skip, pose):
    """The protein without its water and the atoms skip, with the pose as the residue LIG of the chain L."""
    from azimuth.core import AtomInfo, Molecule

    info = receptor.residues
    keep = [k for k in range(len(receptor.atoms)) if k not in skip
            and not (info and info[k] is not None and info[k].residue.upper() in WATER)]
    atoms = tuple(receptor.atoms[k] for k in keep) + tuple(pose.atoms)
    named = tuple(info[k] for k in keep) if info else tuple(None for _ in keep)
    named += tuple(AtomInfo(f'{a.symbol}{n + 1}'[:4], 'LIG', 'L', 1, '', True) for n, a in enumerate(pose.atoms))
    return Molecule(receptor.title + ' + ' + (pose.title or 'LIG'), atoms, None, named)


def rmsd(a, b):
    import numpy as np

    p = np.array([x.position for x in a.atoms if x.symbol != 'H'])
    q = np.array([x.position for x in b.atoms if x.symbol != 'H'])
    return float(np.sqrt(((p - q) ** 2).sum(1).mean())) if len(p) and len(p) == len(q) else None


class DockingWindow(QDialog):
    def __init__(self, parent, python, proteins, others, selection, show, cpu=7):
        """proteins() -> [(title, Molecule)] of the tabs with residues; others() -> [(title, Molecule)] of the tabs
        without; selection() -> (Molecule of the tab shown, [atoms selected]); show(receptor, skip, poses, title)."""
        super().__init__(parent)
        self.setWindowTitle(tr('Докинг (AutoDock Vina)'))
        self.python, self.proteins, self.others, self.selection, self.show_poses = python, proteins, others, selection, show
        self.found, self.chosen = None, None
        lay = QVBoxLayout(self)
        head = QHBoxLayout()
        hint = label(tr('Лиганд ищет место в коробке на белке — позу с наименьшей оценкой Vina.'), 'subtitle')
        hint.setWordWrap(True)
        head.addWidget(hint, 1)
        head.addWidget(help_button(tr(HELP)))
        lay.addLayout(head)
        form = QFormLayout()
        self.receptor = QComboBox()
        form.addRow(tr('Белок:'), self.receptor)
        self.ligand = QComboBox()
        form.addRow(tr('Лиганд:'), self.ligand)
        self.area = QComboBox()
        form.addRow(tr('Область поиска:'), self.area)
        self.margin = QSpinBox()
        self.margin.setRange(2, 15)
        self.margin.setValue(5)
        self.margin.setSuffix(' Å')
        self.margin.setToolTip(tr('Запас вокруг атомов области с каждой стороны; сторона коробки — от 12 до 40 Å'))
        form.addRow(tr('Запас:'), self.margin)
        self.exhaustiveness = QSpinBox()
        self.exhaustiveness.setRange(1, 64)
        self.exhaustiveness.setValue(8)
        self.exhaustiveness.setToolTip(tr('Сколько независимых поисков (по умолчанию Vina — 8); больше — надёжнее и '
                                          'дольше'))
        form.addRow(tr('Тщательность:'), self.exhaustiveness)
        self.count = QSpinBox()
        self.count.setRange(1, 20)
        self.count.setValue(9)
        form.addRow(tr('Поз:'), self.count)
        self.cpu = cpu
        lay.addLayout(form)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Поза'), tr('Сродство, ккал/моль'), tr('RMSD к кристаллу, Å')])
        self.table.verticalHeader().setVisible(False)
        lay.addWidget(self.table, 1)
        self.note = label('', 'subtitle')
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        row = QHBoxLayout()
        self.start_button = button(tr('Запустить'), lambda: self.start())
        row.addWidget(self.start_button)
        self.show_button = button(tr('Показать в Компасе'), lambda: self.show_result())
        self.show_button.setEnabled(False)
        row.addWidget(self.show_button)
        row.addStretch(1)
        row.addWidget(button(tr('Закрыть'), self.close))
        lay.addLayout(row)
        self.receptor.currentIndexChanged.connect(lambda _i: self.fill_choices())
        self.resize(620, 560)
        self.refresh()

    def refresh(self):
        """The tabs again (the window may stay open while tabs come and go)."""
        self.receptor.blockSignals(True)
        self.receptor.clear()
        for title, molecule in self.proteins():
            self.receptor.addItem(title, molecule)
        self.receptor.blockSignals(False)
        self.fill_choices()
        ready = self.python is not None and self.receptor.count() > 0
        self.start_button.setEnabled(ready)
        if self.python is None:
            self.note.setText(tr('AutoDock Vina не установлена: Секстант → «Расчёт → Установить программы для '
                                 'расчёта…» → AutoDock Vina.'))
        elif not self.receptor.count():
            self.note.setText(tr('Нет вкладки с белком из PDB — откройте файл PDB.'))

    def fill_choices(self):
        protein = self.receptor.currentData()
        self.ligand.clear()
        self.area.clear()
        if protein is None:
            return
        for key, atoms in groups(protein):
            self.ligand.addItem(tr('из PDB: {}').format(name_of(key)), ('pdb', key, atoms))
            self.area.addItem(tr('вокруг {} из PDB').format(name_of(key)), ('pdb', atoms))
        for title, molecule in self.others():
            self.ligand.addItem(tr('вкладка «{}»').format(title), ('tab', title, molecule))
        shown, chosen = self.selection()
        if shown is protein and chosen:
            self.area.addItem(tr('вокруг выделенных атомов ({})').format(len(chosen)), ('selection', list(chosen)))
        self.area.addItem(tr('вокруг лиганда, где он стоит'), ('ligand', None))

    def ligand_molecule(self):
        data = self.ligand.currentData()
        protein = self.receptor.currentData()
        if data is None or protein is None:
            return None, ()
        if data[0] == 'pdb':
            return part(protein, data[2], name_of(data[1])), tuple(data[2])
        return data[2], ()

    def area_points(self, ligand):
        data = self.area.currentData()
        protein = self.receptor.currentData()
        if data is None:
            return []
        if data[0] in ('pdb', 'selection'):
            return [protein.atoms[k].position for k in data[1]]
        return [a.position for a in ligand.atoms]

    def start(self):
        from azimuth.tasks import run_waiting
        from modules.compass.chemistry import docking

        protein = self.receptor.currentData()
        ligand, skip = self.ligand_molecule()
        if protein is None or ligand is None or self.python is None:
            return None
        try:
            centre, size = docking.box(self.area_points(ligand), self.margin.value())
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        self.note.setText(tr('Коробка: центр ({:.1f}, {:.1f}, {:.1f}) Å, стороны {:.0f} × {:.0f} × {:.0f} Å.').format(
            *centre, *size))
        try:
            found, _, _ = run_waiting(self, tr('AutoDock Vina: докинг…'), lambda step: docking.run(
                self.python, protein, ligand, centre, size, self.exhaustiveness.value(), self.count.value(),
                cpu=self.cpu))
        except InterruptedError:
            return None
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        self.found, self.chosen = found, (protein, skip, ligand)
        crystal = ligand if skip else None
        self.table.setRowCount(len(found))
        for r, (energy, pose) in enumerate(found):
            deviation = rmsd(pose, crystal) if crystal is not None else None
            for c, text in enumerate((str(r + 1), f'{energy:.2f}', '' if deviation is None else f'{deviation:.2f}')):
                self.table.setItem(r, c, QTableWidgetItem(text))
        best = found[0][0]
        self.note.setText(self.note.text() + ' ' + tr('Поз: {}; лучшая — {:.2f} ккал/моль.').format(len(found), best))
        self.show_button.setEnabled(True)
        return found

    def show_result(self):
        if not self.found:
            return False
        protein, skip, ligand = self.chosen
        self.show_poses(protein, skip, self.found, ligand.title or 'LIG')
        return True


class DockingTool:
    """A part of the window of its own: it reaches the window only through the names of PORT."""

    PORT = ('current_document', 'document_title', 'documents', 'molecule', 'new_document', 'notify', 'opening_tool',
            'trajectory_tool', 'viewer')

    def __init__(self, window):
        from azimuth.window_port import WindowPort

        self.w = WindowPort(window, self.PORT)
        self.window = None

    def tabs(self, proteins):
        out = []
        for k, d in enumerate(getattr(self.w, 'documents', [])):
            molecule = self.w.molecule if k == self.w.current_document else d.molecule
            if molecule is None or not molecule.atoms or bool(molecule.residues) != proteins:
                continue
            out.append((self.w.document_title(k), molecule))
        return out

    def open_window(self):
        from modules.sextant import install_tools

        if self.window is None:
            self.window = DockingWindow(self.w.widget, install_tools.vina_python(), lambda: self.tabs(True),
                                        lambda: self.tabs(False), lambda: (self.w.molecule, self.w.viewer.selected),
                                        self.show_poses)
        else:
            self.window.refresh()
        self.window.show()
        self.window.raise_()
        return self.window

    def show_poses(self, receptor, skip, found, title):
        """A new tab: the protein with the best pose; the poses in the steps drawer."""
        from types import SimpleNamespace

        from modules.spectrum.readers.results import OptimizationStep

        frames = [complex_of(receptor, set(skip), replace(pose, title=title)) for _, pose in found]
        self.w.new_document(tr('Докинг: {}').format(title), frames[0])
        steps = tuple(OptimizationStep(k + 1, energy / KCAL, frame) for k, ((energy, _), frame)
                      in enumerate(zip(found, frames)))
        self.w.trajectory_tool.load_trajectory(SimpleNamespace(steps=steps, scan=None, initial_geometry=None),
                                               tr('позы докинга'))
        self.w.opening_tool.show_trajectory_drawer()
        self.w.notify(tr('Поз: {}; лучшая — {:.2f} ккал/моль. Позы — в панели шагов.').format(len(found),
                                                                                             found[0][0]), 10000)
        return frames
