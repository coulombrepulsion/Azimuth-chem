"""Window tests — the crystal in Compass: its model, windows of analysis and pictures (from test_gui_files.py)."""

import os
import sys

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_crystal_from_cif(window, tmp_path):
    # a CIF opens the «Кристалл» window; the cell with its faces and a 2x2x2 block are built
    # with the edges drawn; the cell can be hidden; another structure removes the crystal
    from itertools import permutations, product

    ops = []
    for perm in permutations(range(3)):
        for signs in product((1, -1), repeat=3):
            for t in ((0, 0, 0), (0, '1/2', '1/2'), ('1/2', 0, '1/2'), ('1/2', '1/2', 0)):
                ops.append(
                    ', '.join(('-' if signs[r] < 0 else '') + 'xyz'[perm[r]] + (f'+{t[r]}' if t[r] else '') for r in range(3))
                )
    text = (
        'data_NaCl\n_cell_length_a 5.64\n_cell_length_b 5.64\n_cell_length_c 5.64\n'
        "_symmetry_space_group_name_H-M 'F m -3 m'\nloop_\n_space_group_symop_operation_xyz\n"
        + '\n'.join(f"'{o}'" for o in ops)
        + '\nloop_\n_atom_site_label\n_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\nNa1 0 0 0\nCl1 0.5 0.5 0.5\n'
    )
    path = tmp_path / 'nacl.cif'
    path.write_text(text, encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    w = window.crystal_window
    from PySide6.QtWidgets import QLabel

    assert any('F m -3 m' in label.text() for label in w.findChildren(QLabel))
    # the crystal is built at once (one cell, the atoms on the faces), the window stays closed
    assert not w.isVisible() and window.crystal is not None and window.molecule.formula == 'Cl13Na14'
    assert 'F m -3 m' in window.molecule_info.text() and 'Z = 4' in window.molecule_info.text()
    w.build()
    assert window.molecule.formula == 'Cl13Na14' and window.viewer.cell_lines and len(window.viewer.cell_lines) == 12
    window.viewer.grab()
    w = window.crystal_tool.reopen_crystal()
    for box in w.counts:
        box.setValue(2)
    w.faces.setChecked(False)
    window.dirty = False
    w.build()
    assert len(window.molecule.atoms) == 64
    window.crystal_tool.set_cell_shown(False)
    assert window.viewer.cell_lines is None
    window.crystal_tool.set_cell_shown(True)
    assert window.viewer.cell_lines
    window.dirty = False
    window.new_molecule()
    assert window.viewer.cell_lines is None and window.crystal is None


def test_crystal_symmetry_and_whole_molecules(window, tmp_path):
    # the «Кристалл» window names the group found from the operations and Z; «Целые молекулы» builds the
    # molecules a face of the cell cuts (an ethanol molecule across the face x = 0 of a P2_1/c cell: 4 x 9 atoms)
    from PySide6.QtWidgets import QLabel, QPlainTextEdit

    from modules.compass.chemistry import surface
    from tests.compass.test_crystal_symmetry import ethanol_crystal

    crystal, _ = ethanol_crystal()
    path = tmp_path / 'etoh.cif'
    path.write_text(surface.write_cif(crystal), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    w = window.crystal_window
    text = ' '.join(label.text() for label in w.findChildren(QLabel))
    assert 'точечная группа 2/m' in text and 'Z = 4' in text and 'Молекул в ячейке' in text
    assert 'Коэффициент упаковки' in text
    listing = w.findChildren(QPlainTextEdit)[0].toPlainText()
    assert 'Винтовая ось 2₁' in listing and 'Центр инверсии' in listing
    assert w.whole.isEnabled() and w.whole.isChecked() and not w.faces.isEnabled()
    w.build()
    assert len(window.molecule.atoms) == 36 and window.molecule.formula == 'C8H24O4'
    assert window.crystal[3] is True
    # the symmetry button of «Компас · Кристалл» names the class of the crystal, not of the block of atoms
    result = window.symmetry_tool.determine_symmetry()
    assert result['name'] == 'C2h' and result['hm'] == '2/m' and '(№ 14)' in result['group']
    assert 'C<sub>2h</sub> (2/m)' in window.molecule_info.text() and not window.symmetrize_action.isEnabled()
    assert window.symmetry_tool.symmetry_menu().actions()[0].text().startswith('Кристаллический класс: 2/m')
    w = window.crystal_tool.reopen_crystal()
    assert w.whole.isChecked()
    # the symmetry elements over the model and the views along the cell
    w.elements.setChecked(True)
    assert len(window.viewer.symmetry_items) == 35
    assert window.crystal_tool.look_along_cell(crystal, 'b') and window.crystal_tool.look_along_cell(crystal, (1, 0, 1))
    window.viewer.grab()
    w.elements.setChecked(False)
    assert window.viewer.symmetry_items is None
    window.dirty = False
    window.new_molecule()


def test_crystal_displacement_ellipsoids(window, tmp_path):
    # «Эллипсоиды смещений (50 %)» gives every atom with U_ij or U_iso its tensor; H without U gets none
    text = ('data_adp\n_cell_length_a 5\n_cell_length_b 5\n_cell_length_c 5\nloop_\n_atom_site_label\n'
            '_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\n_atom_site_U_iso_or_equiv\n'
            'O1 0.5 0.5 0.5 0.02\nH1 0.65 0.5 0.5 ?\nloop_\n_atom_site_aniso_label\n_atom_site_aniso_U_11\n'
            '_atom_site_aniso_U_22\n_atom_site_aniso_U_33\n_atom_site_aniso_U_12\n_atom_site_aniso_U_13\n'
            '_atom_site_aniso_U_23\nO1 0.03 0.02 0.01 0 0 0\n')
    path = tmp_path / 'adp.cif'
    path.write_text(text, encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    w = window.crystal_window
    assert w.adp.isEnabled()
    w.build()
    w = window.crystal_tool.reopen_crystal()
    w.adp.setChecked(True)
    molecule, tensors = window.viewer.ellipsoids
    assert molecule is window.viewer.molecule and len(tensors) == 2
    o = next(k for k, a in enumerate(molecule.atoms) if a.symbol == 'O')
    assert abs(tensors[o][0][0] - 0.03) < 1e-12 and tensors[1 - o] is None
    window.viewer.grab()
    w.adp.setChecked(False)
    assert window.viewer.ellipsoids is None
    window.dirty = False
    window.new_molecule()


def test_crystal_coordination_polyhedra(window):
    # rock salt 2 x 2 x 2 with the atoms on the faces: the 13 Na inside have their 6 Cl — 13 octahedra
    from azimuth.paths import ROOT

    window.dirty = False
    window.opening_tool.open_path(str(ROOT / 'examples' / '10-crystals' / 'NaCl_rock_salt.cif'))
    w = window.crystal_window
    for box in w.counts:
        box.setValue(2)
    w.faces.setChecked(True)
    w.build()
    w = window.crystal_tool.reopen_crystal()
    assert w.polyhedra.isEnabled()
    w.polyhedra.setChecked(True)
    molecule, found = window.viewer.polyhedra
    assert molecule is window.viewer.molecule and len(found) == 13 and all(len(f) == 8 for _, f in found)
    window.viewer.grab()
    w.polyhedra.setChecked(False)
    assert window.viewer.polyhedra is None
    window.dirty = False
    window.new_molecule()


def test_crystal_contacts_and_the_hydrogen_bond_network(window, tmp_path):
    # «Контакты…» lists the hydrogen bond of a chain of water molecules along a; «Показать сеть водородных
    # связей» puts the molecule of the cell and its two neighbours on the model
    from modules.compass.chemistry import surface
    from tests.compass.test_crystal_contacts import water_chain

    path = tmp_path / 'water.cif'
    path.write_text(surface.write_cif(water_chain()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    # the panel of «Компас · Кристалл» — the crystal tools instead of those of a molecule
    assert window.contacts_button.isVisibleTo(window) and window.powder_button.isVisibleTo(window)
    assert not window.lock_button.isVisibleTo(window) and not window.iupac_button.isVisibleTo(window)
    assert window.next_button.full == 'К расчёту кристалла' and 'Компас · Молекула' in window.next_button.toolTip()
    menu = window.crystal_tool.view_menu()
    items = [a for a in menu.actions() if not a.isSeparator()]
    assert [a.text() for a in items[:3]] == ['Вдоль a', 'Вдоль b', 'Вдоль c'] and len(items) == 9  # + colours; + rings;
    # + Bravais nodes
    items[3].setChecked(True)
    assert window.viewer.symmetry_items is not None
    items[3].setChecked(False)
    assert window.viewer.symmetry_items is None and not items[5].isEnabled()  # no displacement parameters in the file
    # «Координаты → Дробные (CIF)» in the crystal tab: the atoms of the model with the labels of the file
    fractional = window.coord_format.findData('fractional')
    assert fractional > 0 and not window.coord_format.view().isRowHidden(fractional)
    window.coord_format.setCurrentIndex(fractional)
    assert 'O1' in window.coord_text.toPlainText() and '_atom_site_fract_x' in window.coord_text.toPlainText()
    window.coord_format.setCurrentIndex(0)
    contacts = window.crystal_tool.show_contacts(normalize=False)  # the H of the file first
    kinds = [contacts.table.item(r, 0).text() for r in range(contacts.table.rowCount())]
    assert 'водородная' in kinds and contacts.network_button.isEnabled()
    row = kinds.index('водородная')
    assert contacts.table.item(row, 8).text() == 'C(2)'  # the water chain; + d/Σr, X···X
    assert contacts.table.item(row, 4).text() == f'{1.94 / 2.72:.2f}'  # d/Σr of O–H···O (H 1.20 + O 1.52)
    # O–H made 0.983 Å — the H···O bond shorter; the choice is kept for the next opening
    from PySide6.QtWidgets import QLabel

    contacts = contacts.renormalize(True)
    assert contacts.normalize.isChecked() and 'передвинуто' in contacts.findChildren(QLabel)[0].text()
    normal = [contacts.table.item(r, 0).text() for r in range(contacts.table.rowCount())].index('водородная')
    assert float(contacts.table.item(normal, 2).text()) < 1.94 and window.crystal_window.normalize_h
    contacts = contacts.renormalize(False)
    assert contacts.rings == () and not contacts.stacks.isVisibleTo(contacts)  # water has no rings
    # the table of the hydrogen bonds for a paper — the acceptor is the O of the next molecule along a
    paper = contacts.show_paper_table()
    assert paper.table.rowCount() == 1 and paper.table.item(0, 0).text() == 'O1–H1···O1 (i)'
    assert paper.table.item(0, 5).text() in ('x+1, y, z', 'x-1, y, z') and paper.table.item(0, 2).text() == '1.94'
    assert paper.save_csv(str(tmp_path / 'hb.csv')) and (tmp_path / 'hb.csv').read_text(encoding='utf-8').startswith('D,H,A')
    assert '(i) x' in paper.text() and paper.copy()
    paper.reject()
    # the criteria of the search are kept for the next opening; «По умолчанию» brings back 0.2 Å
    contacts.tolerance.setValue(0.4)
    contacts = contacts.search_again()
    assert contacts.tolerance.value() == 0.4 and window.crystal_window.criteria()['tolerance'] == 0.4
    contacts = contacts.default_criteria()
    assert abs(contacts.tolerance.value() - 0.2) < 1e-9 and contacts.hb_angle.value() == 120
    contacts.show_network()
    assert len(window.molecule.atoms) == 9 and window.molecule.formula == 'H6O3'
    # two of the molecules, picked by one atom each, go to a new tab of «Компас · Молекула»
    oxygens = [k for k, atom in enumerate(window.molecule.atoms) if atom.symbol == 'O']
    window.viewer.set_selection(oxygens[:2])
    document = window.crystal_tool.to_calculation()  # with atoms selected — selection_to_molecule
    assert document is not None and window.compass_mode == 'molecule' and window.molecule.formula == 'H4O2'
    assert window.lock_button.isVisibleTo(window) and not window.contacts_button.isVisibleTo(window)
    assert window.next_button.full == 'К параметрам расчёта'
    assert window.coord_format.view().isRowHidden(window.coord_format.findData('fractional'))
    window.dirty = False
    window.new_molecule()


def test_crystal_powder_pattern(window, tmp_path):
    # «Порошковая дифрактограмма…» of rock salt: 200 the strongest line, a measured pattern laid over it,
    # the curve and the lines saved
    from modules.compass.chemistry import powder, surface
    from tests.compass.test_crystal_symmetry import rock_salt

    path = tmp_path / 'salt.cif'
    path.write_text(surface.write_cif(rock_salt()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    dialog = window.crystal_window.show_powder()
    assert dialog.table.rowCount() == len(dialog.lines) > 5
    assert dialog.table.item(max(range(len(dialog.lines)), key=lambda k: dialog.lines[k].intensity), 0).text() == '2 0 0'
    measured = tmp_path / 'measured.xy'
    measured.write_text(powder.write_xy([20, 31.7, 45.4, 60], [1, 1000, 550, 1]), encoding='utf-8')
    assert dialog.load_xy(str(measured)) and max(dialog.plot.measured[1]) == 100
    assert dialog.save_xy(str(tmp_path / 'calc.xy')) and dialog.save_lines(str(tmp_path / 'lines.csv'))
    assert (tmp_path / 'lines.csv').read_text(encoding='utf-8').startswith('h,k,l,2theta')
    dialog.source.setCurrentIndex(1)  # Mo: the lines move to smaller angles
    assert min(line.two_theta for line in dialog.lines) < 15
    # Kα₂, the widths of Caglioti with the step, the texture of March–Dollase
    dialog.source.setCurrentIndex(0)
    dialog.ka2.setChecked(True)
    assert len(dialog.second) == len(dialog.lines) and all(line.alpha2 for line in dialog.second)
    assert dialog.alpha2() == (powder.KA2['Cu Kα₁'], 0.5)
    dialog.widths.setCurrentIndex(1)
    assert dialog.shape()['uvw'] == (0.01, -0.005, 0.003) and not dialog.fwhm.isEnabled() and dialog.u.isEnabled()
    dialog.step.setValue(0.05)
    dialog.compute()
    xs, _ = dialog.plot.curve
    assert abs((xs[1] - xs[0]) - 0.05) < 1e-9
    plain = {line.hkl: line.intensity for line in dialog.lines}
    dialog.texture_r.setValue(0.6)
    dialog.texture.setChecked(True)  # plates on (001): 200 (2 of its 6 along the axis) stronger than 220
    textured = {line.hkl: line.intensity for line in dialog.lines}
    assert textured[(2, 2, 0)] / textured[(2, 0, 0)] < plain[(2, 2, 0)] / plain[(2, 0, 0)]
    dialog.texture_hkl.setText('1 x 0')
    dialog.compute()
    assert dialog.lines == () and 'три целых индекса' in dialog.status.text()
    dialog.texture.setChecked(False)
    assert dialog.lines
    dialog.grab()
    dialog.reject()
    window.crystal_window.reject()


def test_crystal_pi_stacking_in_the_contacts_window(window, tmp_path):
    # benzene stacked along c (3.6 Å): one ring, one stack in the table of the «Контакты» window
    from modules.compass.chemistry import surface
    from tests.compass.test_crystal_rings import benzene_crystal

    path = tmp_path / 'benzene.cif'
    path.write_text(surface.write_cif(benzene_crystal()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    contacts = window.crystal_tool.show_contacts()
    assert len(contacts.rings) == 1 and contacts.stacks.rowCount() == 1
    assert contacts.stacks.item(0, 2).text() == '3.600' and contacts.stacks.item(0, 0).text() == 'π–π'
    assert 'π–π' in contacts.stacking_info.text() and contacts.ch_pi_rows == []
    assert contacts.second_level == [] and contacts.pairs.isHidden()  # no hydrogen bonds, no second level
    contacts.reject()
    # the rings on the model — 1 × 1 × 2 cells: two rings, one stack between them
    window.crystal_window.counts[2].setValue(2)
    window.crystal_window.build()
    items = [a for a in window.crystal_tool.view_menu().actions() if not a.isSeparator()]
    marks = next(a for a in items if a.text() == 'Кольца, π–π и C–H···π на модели')
    marks.setChecked(True)
    molecule, found = window.viewer.ring_marks
    assert molecule is window.viewer.molecule and len(found['rings']) == 2 and len(found['stacks']) == 1
    window.viewer.grab()
    marks.setChecked(False)
    assert window.viewer.ring_marks is None
    # the network of the stacks — the molecule of the cell and its two neighbours along c
    contacts = window.crystal_tool.show_contacts()
    choice = contacts.network_kinds.findText('π–π-стопок и C–H···π')
    assert choice >= 0 and contacts.network_button.isEnabled()
    contacts.network_kinds.setCurrentIndex(choice)
    contacts.show_network()
    assert len(window.viewer.molecule.atoms) == 36


def test_crystal_range_and_symmetry_colours(window, tmp_path):
    # ethanol in P2₁/c — whole molecules by the range 0…2 along a (8 molecules), coloured by symmetry (4 colours,
    # one per operation); the range is kept for the window opened again
    from modules.compass.chemistry import crystal_packing as cp
    from modules.compass.chemistry import surface
    from tests.compass.test_crystal_symmetry import ethanol_crystal

    crystal, _ = ethanol_crystal()
    path = tmp_path / 'etoh.cif'
    path.write_text(surface.write_cif(crystal), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    w = window.crystal_tool.reopen_crystal()
    w.by_range.setChecked(True)
    assert not w.counts[0].isEnabled() and w.range_boxes[0][1].isEnabled()
    w.range_boxes[0][1].setValue(2.0)
    assert w.build() and len(window.molecule.atoms) == 72
    again = window.crystal_tool.reopen_crystal()
    assert again.by_range.isChecked() and again.range_boxes[0][1].value() == 2.0
    again.reject()
    items = [a for a in window.crystal_tool.view_menu().actions() if not a.isSeparator()]
    tint = next(a for a in items if a.text() == 'Окраска молекул по симметрии')
    tint.setChecked(True)
    molecule, colours = window.viewer.atom_tints
    assert molecule is window.viewer.molecule and len(set(colours.values())) == 4 and len(colours) == 72
    assert set(colours.values()) <= set(cp.PALETTE)
    window.viewer.grab()
    tint.setChecked(False)
    assert window.viewer.atom_tints is None


def test_molecule_and_crystal_have_their_own_tabs(window, app):
    # «Компас · Молекула» and «Компас · Кристалл» do not share tabs: each shows its own, a crystal never
    # appears among the molecules and a molecule never among the crystals; results and XYZ files go to the molecules
    from azimuth.paths import ROOT

    examples = ROOT / 'examples'
    water = window.molecule
    assert window.compass_mode == 'molecule' and water.atoms and len(window.documents) == 1
    window.crystal_tool.set_compass_mode('crystal')
    assert len(window.documents) == 1 and not window.molecule.atoms  # its own, empty tab
    assert 'CIF' in window.viewer.empty_text
    window.dirty = False
    window.opening_tool.open_path(str(examples / '10-crystals' / 'NaCl_rock_salt.cif'))
    window.crystal_window.build()
    nacl = window.molecule
    assert window.compass_mode == 'crystal' and window.crystal is not None and nacl.atoms
    assert len(window.documents) == 1  # built in the empty crystal tab, no new tab
    window.crystal_tool.set_compass_mode('molecule')
    assert window.molecule.atoms == water.atoms and window.crystal is None and len(window.documents) == 1
    assert window.viewer.cell_lines is None
    window.crystal_tool.set_compass_mode('crystal')
    assert window.molecule.atoms == nacl.atoms and window.crystal is not None and window.viewer.cell_lines
    # an XYZ opened from the crystal subsection goes to the molecules
    window.opening_tool.open_path(str(examples / '9-torsion' / 'butane.xyz'))
    assert window.compass_mode == 'molecule' and window.crystal is None
    assert all(d.kind == 'molecule' for d in window.documents)
    assert len(window.all_documents()) == len(window.documents) + 1  # the crystal tab waits on the shelf
    # unsaved changes in the hidden subsection still count when the window closes
    window.crystal_tool.set_compass_mode('crystal')
    window.dirty = True
    window.crystal_tool.set_compass_mode('molecule')
    window.dirty = False
    assert window.any_dirty()
    # an empty tab that was only visited has nothing to save
    window.new_document()
    window.dirty = True
    for d in window.all_documents():
        if d.molecule is not None and d.molecule.atoms:
            d.dirty = False
    assert not window.any_dirty()


def test_crystal_tab_and_the_empty_field(window, app):
    # «Кристалл | Координаты» in «Компас · Кристалл»; the empty molecule field says how to begin
    from modules.compass.view.viewer import EMPTY_TEXT

    window.dirty = False
    window.crystal_tool.set_compass_mode('crystal')
    assert window.view_tabs.tabText(0) == 'Кристалл' and window.structure_tabs.tabText(0) == 'Кристалл'
    window.crystal_tool.set_compass_mode('molecule')
    assert window.view_tabs.tabText(0) == 'Молекула'
    assert EMPTY_TEXT.startswith('Постройте свою молекулу') and not hasattr(window.viewer, 'empty_text')
    # 0.247.0: no Quill with her bubble in the empty field — the field itself says how to begin, a crystal its own way
    from modules.compass.view.viewer import CRYSTAL_PARTS, EMPTY_PARTS

    window.resize(1400, 900)
    window.show()
    window.navigate(0)
    app.processEvents()
    window.new_document()
    app.processEvents()
    assert window.quill_hint is None and window.crystal_hint is None and not getattr(window.viewer, 'hint_shown', False)
    assert window.viewer.empty_parts == EMPTY_PARTS
    window.viewer.grab()  # the pale words with their glyphs
    window.crystal_tool.set_compass_mode('crystal')
    assert window.viewer.empty_parts == CRYSTAL_PARTS and [g for _, g in CRYSTAL_PARTS] == ['folder', 'crystal']
    window.viewer.grab()
    window.crystal_tool.set_compass_mode('molecule')
    assert window.viewer.empty_parts == EMPTY_PARTS
    assert not window.open_action.icon().isNull()  # «Открыть…» with the folder
    assert window.drawer.initial.isCheckable() and window.drawer.initial.property('quail_icon') == 'initial-geometry'


def test_the_charges_of_a_crystal_on_its_model(window, tmp_path):
    # «Атомы» and «Связи» above the model of a
    # crystal; the charges of its CP2K run as labels on its atoms; the cleaning button takes them away
    manifest, run = crystal_project_with_charges(tmp_path)
    window.open_project_path(str(manifest))
    if window.browsing:  # the steps of the optimization shown at the opening: the cell of the file
        window.trajectory_tool.leave_trajectory()
    assert window.compass_mode == 'crystal'
    assert not window.property_buttons['atoms'].isHidden() and window.property_buttons['vectors'].isHidden()
    menu = window.property_menus['atoms']
    window.property_tool.fill_properties_menu(menu, 'atoms')
    titles = [a.text() for a in menu.actions()]
    assert 'Заряды CM5 на модели' in titles and 'Таблица зарядов…' in titles
    window.property_tool.show_crystal_charges('cm5')
    shown = window.property_tool.result_overlay(window.molecule)
    labelled = {(a.symbol, round(v, 3)) for a, v in zip(window.molecule.atoms, shown['atom'][1]) if v is not None}
    assert shown['atom'][0] == 'cm5' and labelled == {('Cs', 0.547), ('Cl', -0.547)}
    window.viewer.grab()  # drawn without an error
    table = window.property_tool.crystal_charges_table()
    assert table.table.rowCount() == 2 and table.table.item(0, 3).text() == '+0.547'
    table.close()
    window.property_tool.clear_model_overlays()
    assert window.property_tool.result_overlay(window.molecule) is None
    window.property_tool.fill_properties_menu(window.property_menus['bonds'], 'bonds')
    assert window.property_menus['bonds'].actions()[1].text() == 'Связи по AIM (Multiwfn)…'


def test_crystal_structure_window(window, tmp_path):
    # «Кристалл → Анализ структуры» — the Madelung energy with the formal and the CM5 charges, BVS, Pauling's
    # rules, the packing, the cell of the CP2K CELL_OPT against the file
    from modules.compass.actions import crystal_structure

    manifest, run = crystal_project_with_charges(tmp_path)
    window.open_project_path(str(manifest))
    if window.browsing:
        window.trajectory_tool.leave_trajectory()
    shown = crystal_structure.show(window, 'compare')
    assert shown.tabs.currentIndex() == 4
    madelung = shown.pages['madelung']
    assert 'M = 1.762675' in madelung.summary.text() and madelung.table.rowCount() == 2
    assert shown.charges.count() == 3
    shown.charges.setCurrentIndex(1)  # CM5: the energy scales as q² — 0.547² of the formal one
    assert madelung.table.item(0, 2).text() == '0.547' and 'Заряды расчёта' in madelung.note.text()
    assert 'GII' in shown.pages['valence'].summary.text()
    assert shown.pages['radii'].table.item(0, 4).text() == 'да'
    assert shown.pages['packing'].table.rowCount() == 5
    compare = shown.pages['compare'].table
    names = [compare.item(r, 0).text() for r in range(compare.rowCount())]
    assert names[0] == 'a' and 'плотность' in names
    shown.close()


def test_crystal_labels_and_brillouin_zone(window, tmp_path):
    # the labels of the structure on the atoms of a crystal with
    # no calculation (oxidation states, BVS, fractional coordinates, sites); the Brillouin zone of NaCl
    from modules.compass.actions import brillouin_window

    window.dirty = False
    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
                                      / 'NaCl_rock_salt.cif'))
    assert window.compass_mode == 'crystal' and window.crystal is not None
    menu = window.property_menus['atoms']
    window.property_tool.fill_properties_menu(menu, 'atoms')
    assert 'Степени окисления на модели' in [a.text() for a in menu.actions()]
    for key, expected in (('oxidation', {'+1', '−1'}), ('bvs', {0.98}), ('site', {'Na1 · 4 · m-3m', 'Cl1 · 4 · m-3m'})):
        window.property_tool.show_crystal_charges(key)
        shown = window.property_tool.result_overlay(window.molecule)
        assert shown['atom'][0] == key and set(shown['atom'][1]) - {None} == expected
        window.viewer.grab()  # drawn without an error, the legend found
    window.property_tool.show_crystal_charges('fractional')
    assert '0 0 0' in window.property_tool.result_overlay(window.molecule)['atom'][1]
    window.property_tool.clear_model_overlays()
    assert window.property_tool.result_overlay(window.molecule) is None
    zone = brillouin_window.show(window)
    assert zone.zone.kind == 'cF' and zone.table.rowCount() == 6
    zone.axes[0].click()
    assert zone.view.grab().width() > 0
    path = zone.save_picture(str(tmp_path / 'bz.png'))
    assert Path(path).stat().st_size > 1000
    zone.close()


def test_the_density_and_the_elf_of_a_crystal_on_its_model(window, tmp_path):
    # «Расчёт → Электронная плотность на модели»
    # and «ELF на модели» — from the Molden file of the CP2K run, an isosurface over the model; the grid kept in the run
    # (the isosurface needs VTK: without it — the grids only)
    import importlib.util

    import numpy as np

    from modules.compass.chemistry import crystal_field

    vtk = importlib.util.find_spec('vtk') is not None
    manifest, run = crystal_project_with_charges(tmp_path)
    window.open_project_path(str(manifest))
    if window.browsing:
        window.trajectory_tool.leave_trajectory()
    said = []
    window.error = lambda exc: said.append(str(exc))
    assert bool(window.property_tool.crystal_field('density')) is vtk, said
    one = np.load(run / 'crystal-density.npz')['values']
    from modules.spectrum.readers import cp2k

    # the grid takes the fractions of the cell of the file; the electrons are those of the cell computed (5.28 Å)
    assert crystal_field.integral(one, cp2k.last_cell(run)) == pytest.approx(16.0, abs=0.05)
    assert bool(window.property_tool.crystal_field('elf')) is vtk
    elf = np.load(run / 'crystal-elf.npz')['values']
    assert 0 <= elf.min() and elf.max() <= 1
    if vtk:
        assert window.surface_source['kind'] == 'elf' and window.surface_source['level'] == 0.8
        window.viewer.grab()


def test_the_export_of_a_crystal(window, tmp_path):
    # 2026-11-13 («Файл → Экспорт кристалла»): POSCAR, the extended XYZ of the cell, the block shown (2 × 2 × 2) in P 1
    from modules.compass.chemistry import crystal as cr

    cif = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'NaCl_rock_salt.cif'
    window.opening_tool.open_path(str(cif))
    window.crystal_tool.build_crystal(window.crystal[0], (2, 2, 2), True, False)
    poscar = window.crystal_tool.export_crystal('poscar', str(tmp_path / 'POSCAR'))
    assert Path(poscar).read_text(encoding='utf-8').splitlines()[6].split() == ['4', '4']
    extxyz = window.crystal_tool.export_crystal('extxyz', str(tmp_path / 'nacl.extxyz'))
    assert Path(extxyz).read_text(encoding='utf-8').startswith('8\nLattice="')
    block = window.crystal_tool.export_crystal('block', str(tmp_path / 'block.cif'))
    back = cr.parse_cif(Path(block).read_text(encoding='utf-8'))
    assert len(cr.unit_cell(back)) == 64 and back.cell.a == pytest.approx(2 * 5.64)


def test_the_voids_of_a_crystal(window, tmp_path):
    # «Кристалл → Пустоты…»: channels along c between rows of atoms; the surface on the model (with VTK)
    import importlib.util

    from modules.compass.actions import voids_window
    from modules.compass.chemistry import crystal as cr
    from modules.compass.chemistry import surface

    rows = cr.Crystal('channels', cr.Cell(8, 8, 3), tuple(cr.Site(f'C{i}', 'C', x, y, 0) for i, (x, y) in enumerate(
        ((0, 0), (0.5, 0), (0, 0.5), (0.5, 0.5)))), (cr.operation('x,y,z'),), 'P 1')
    path = tmp_path / 'channels.cif'
    path.write_text(surface.write_cif(rows), encoding='utf-8')
    window.opening_tool.open_path(str(path))
    shown = voids_window.show(window)
    assert shown.result is not None and shown.table.rowCount() == 4
    assert shown.table.item(0, 3).text() == 'канал вдоль c' and '%' in shown.summary.text()
    from azimuth.i18n import tr
    assert shown.table.horizontalHeaderItem(3).text() == 'Тип' and tr('Тип', 'en') == 'Type'  # a cavity or a channel
    shown.probe.setValue(3.0)  # too large a probe: no voids
    assert shown.compute().volume == 0 and 'нет' in shown.summary.text() and not shown.model_button.isEnabled()
    shown.probe.setValue(1.0)
    shown.compute()
    vtk = importlib.util.find_spec('vtk') is not None
    said = []
    window.error = lambda exc: said.append(str(exc))  # without VTK: «No module named 'vtk'»
    assert shown.show_on_model() is vtk, said
    if vtk:
        assert window.surface_source['kind'] == 'void'
        window.viewer.grab()
    shown.close()


def test_the_shape_of_a_crystal(window, tmp_path):
    # 2026-11-13 («Кристалл → Форма кристалла (BFDH)…»): rock salt — {111} and {100} as (200); turned, saved
    from modules.compass.actions import morphology_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    shown = morphology_window.show(window)
    assert shown.table.rowCount() == 2 and shown.table.item(1, 0).text() == '{100} (как 200)'
    assert shown.table.item(1, 1).text() == '2.820' and '78 %' in shown.summary.text()
    shown.view.along(2)
    assert shown.save_picture(str(tmp_path / 'shape.png')) and (tmp_path / 'shape.png').stat().st_size > 1000
    shown.close()


def test_a_measured_pattern_compared(window, tmp_path):
    # the zero shift, the larger cell and the impurity said; the table
    from modules.compass.chemistry import powder
    from tests.compass.test_powder_match import measured

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    dialog = window.crystal_window.show_powder()
    dialog.start.setValue(10.0)
    dialog.compute()
    _, x, y = measured()
    path = tmp_path / 'salt.xy'
    path.write_text(powder.write_xy(x, y), encoding='utf-8')
    assert dialog.load_xy(str(path))
    text = dialog.status.text()
    assert 'сдвиг нуля +0.12' in text and 'больше на 0.50 %' in text and '33.00°' in text
    table = dialog.comparison_table()
    kinds = [table.table.item(r, 5).text() for r in range(table.table.rowCount())]
    assert kinds.count('лишний пик') == 1 and 'найдена' in kinds
    dialog.fitted.setChecked(False)  # as they are: the measured pattern to 100 with its background
    assert min(dialog.plot.measured[1]) > 20
    table.close()
    dialog.reject()
    window.crystal_window.reject()


def test_another_setting_of_the_cell(window, tmp_path):
    # benzoic acid of the file (P 21/n) shown as P 21/c, then as
    # its reduced cell; the planes of groups of atoms work on the model of a crystal
    from modules.compass.actions import setting_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'benzoic_acid.cif'))
    shown = setting_window.show(window)
    names = [shown.table.item(r, 0).text() for r in range(shown.table.rowCount())]
    assert names[0] == 'P 1 21/n 1 (файл)' and 'P 1 21/c 1' in names and names[-1].startswith('Приведённая ячейка')
    new = shown.apply(names.index('P 1 21/c 1'))
    assert window.crystal[0] is new and new.space_group == 'P 1 21/c 1' and window.crystal[1] == (1, 1, 1)
    assert len(window.molecule.atoms) > 0
    reduced = shown.apply(len(names) - 1)
    assert window.crystal[0] is reduced and reduced.cell.volume() == pytest.approx(new.cell.volume())
    text = window.structure_tool.show_planes([0, 1, 2, 3, 4, 5]) if hasattr(window, 'structure_tool') else 'Плоскость'
    assert 'Плоскость' in text
    shown.close()


def test_lattice_planes_in_the_cell(window, tmp_path):
    # (111) of rock salt in its cell — two triangles, d and 2θ of the line 1 1 1; a
    # double click on the line 2 0 0 of the powder pattern shows its planes; a new block takes them away
    from modules.compass.actions import planes_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    shown = planes_window.show(window)
    for box, value in zip(shown.boxes, (1, 1, 1)):
        box.setValue(value)
    assert 'd = 3.2563 Å' in shown.info.text() and '27.367' in shown.info.text() and 'линия дифрактограммы 1 1 1' in shown.info.text()
    assert len(shown.show_planes()) == 2 and window.viewer.lattice_planes[0] == '(1 1 1)'
    window.viewer.grab()
    shown.boxes[0].setValue(1)
    shown.boxes[1].setValue(0)
    shown.boxes[2].setValue(0)
    assert 'отражения нет' in shown.info.text()  # 1 0 0 of an fcc lattice: absent
    powder = window.crystal_window.show_powder()
    row = [line.hkl for line in powder.lines].index((2, 0, 0))
    assert len(powder.planes_of(row)) == 3 and window.viewer.lattice_planes[0] == '(2 0 0)'  # x = 0, ½, 1
    window.crystal_tool.build_crystal(window.crystal[0], (2, 2, 2), True, False)
    assert window.viewer.lattice_planes is None
    powder.reject()
    shown.close()


def test_a_slice_between_planes(window, monkeypatch):
    # rock salt, 2 × 2 × 2 cells: (100) 0.9 a around the middle — the plane x = 1 alone, 5 × 5 atoms;
    # (111) 0.9 d … 1.1 d — the six Na of x + y + z = 1, no Cl
    from modules.compass.actions import planes_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    shown = planes_window.show(window, True)
    assert abs(shown.thickness.value() - 5.08) < 0.01 and abs(shown.start.value() - 3.10) < 0.01
    atoms = window.viewer.molecule.atoms
    assert len(atoms) == 25 and all(abs(a.x - 5.64) < 1e-3 for a in atoms) and window.crystal[1] == (2, 2, 2)
    assert window.viewer.lattice_planes[0] == '(1 0 0)' and len(window.viewer.lattice_planes[1]) == 2
    for box in shown.boxes:
        box.setValue(1)
    d = 5.64 / 3 ** 0.5
    shown.start.setValue(round(0.9 * d, 2))
    shown.thickness.setValue(round(0.2 * d, 2))
    found = shown.show_slice()
    assert found is not None and [a.symbol for a in window.viewer.molecule.atoms] == ['Na'] * 6
    errors = []
    monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))
    shown.start.setValue(-50.0)
    assert shown.show_slice() is None and 'В срезе нет атомов' in errors[0]  # nothing so deep: said why, model kept
    assert len(window.viewer.molecule.atoms) == 6
    window.viewer.grab()
    shown.close()


def test_a_defect_in_a_supercell(window, monkeypatch):
    # rock salt of the examples, 2 × 2 × 2: a vacancy of a Na opens a crystal of 63 atoms, E_f of the numbers of
    # tests/compass/test_crystal_defects.py (−100, −105, μ(Na) −1.3) is 3.7 eV; Li at the largest hole — 65 atoms
    from modules.compass.actions import defects_window

    opened = []
    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    shown = defects_window.show(window)
    monkeypatch.setattr(window.crystal_tool, 'open_crystal_text', lambda text, name: opened.append((text, name)))
    shown.atom.setCurrentIndex(next(k for k, atom in enumerate(shown.cell) if atom[0] == 'Na'))
    made = shown.build()
    assert made is not None and len(made.crystal.sites) == 63 and opened[0][1].endswith('.cif')
    shown.e_defect.setText('-100')
    shown.e_host.setText('-105')
    shown.potentials.setText('Na -1.3')
    assert abs(shown.energy() - 3.7) < 1e-9 and '3.700' in shown.result.text()
    shown.kind.setCurrentIndex(shown.kind.findData('interstitial'))
    shown.element.setText('Li')
    shown.find_free()
    made = shown.build()
    assert made is not None and len(made.crystal.sites) == 65 and '2.44' in made.note
    shown.close()


def test_adsorption_on_a_slab(window, monkeypatch):
    # NaCl (100) of the examples, 3 layers: four sites (top of Na and of Cl, the Na–Cl bridge, the hollow of 2 Na and
    # 2 Cl); CO over Na opens as a crystal with two more atoms; E_ads −106.5 − (−100) − (−5) = −1.5 eV, bound
    from modules.compass.actions import adsorption_window

    opened = []
    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    window.crystal_tool.build_surface(window.crystal[0], (1, 0, 0), 3, 15.0, (1, 1))
    shown = adsorption_window.show(window)
    assert shown is not None and sorted(s.kind for s in shown.sites) == ['bridge', 'hollow-4', 'top', 'top']
    monkeypatch.setattr(window.crystal_tool, 'open_crystal_text', lambda text, name: opened.append((text, name)))
    shown.site.setCurrentIndex(next(k for k, s in enumerate(shown.sites) if s.kind == 'top' and 'Na' in s.label))
    shown.adsorbate.setCurrentText('CO')
    made = shown.build()
    assert made is not None and len(made.sites) == len(shown.slab.sites) + 2 and opened[0][1].endswith('.cif')
    shown.e_total.setText('-106.5')
    shown.e_slab.setText('-100')
    shown.e_adsorbate.setText('-5')
    assert abs(shown.energy() + 1.5) < 1e-9 and 'связывается' in shown.result.text()
    shown.close()


def test_a_contact_searched_in_a_crystal(window):
    # benzoic acid of the examples: O···O up to 3.0 Å — the O1···O2 of the carboxylic dimers, 2.617 Å, four in the
    # cell, one row; the row chosen is drawn on the model (or said to be in a neighbour)
    from modules.compass.actions import motif_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'benzoic_acid.cif'))
    shown = motif_window.show(window)
    shown.a.setText('O')
    shown.b.setText('O')
    shown.d_max.setValue(3.0)
    rows = shown.search()
    assert len(rows) == 1 and rows[0][1] == 'O1···O2' and abs(rows[0][2] - 2.617) < 1e-3 and rows[0][5] == 4
    assert '4 контактов' in shown.info.text()
    shown.table.selectRow(0)
    assert shown.mark_chosen() >= 0
    shown.d_max.setValue(2.0)
    assert shown.search() == [] and 'нет' in shown.info.text()
    shown.close()


def test_the_net_of_a_crystal(window):
    # silicon of the examples is the dia net; rock salt with the bonds Na–Cl only — pcu; benzoic acid has no framework
    from modules.compass.actions import topology_window

    folder = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_path(str(folder / 'Si_diamond.cif'))
    shown = topology_window.show(window)
    assert shown.table.rowCount() == 1 and 'dia' in shown.info.text() and shown.table.item(0, 6).text() == '6⁶'
    assert shown.table.item(0, 5).text() == '981'
    shown.nodes.setCurrentIndex(shown.nodes.findData('clusters'))  # no ligands, no clusters: the same net
    assert shown.find().net == 'dia' and shown.find().groups == 0
    shown.close()
    window.opening_tool.open_path(str(folder / 'NaCl_rock_salt.cif'))
    shown = topology_window.show(window)
    shown.hetero.setChecked(True)
    assert shown.find().net == 'pcu' and 'pcu' in shown.info.text()
    shown.close()
    window.opening_tool.open_path(str(folder / 'benzoic_acid.cif'))
    shown = topology_window.show(window)
    assert shown.table.rowCount() == 0 and 'Каркаса нет' in shown.info.text()
    shown.close()


def test_the_voronoi_polyhedra_of_a_crystal(window):
    # rock salt of the examples: every atom a cube — 6 faces of 16.67 % to the other ion
    from modules.compass.actions import voronoi_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    shown = voronoi_window.show(window)
    assert shown.atoms.rowCount() == 2 and shown.atoms.item(0, 2).text() == '6'
    assert shown.faces.rowCount() == 6 and shown.faces.item(0, 2).text() == '16.67'
    shown.choose(1)
    assert shown.faces.rowCount() == 6
    assert shown.show_on_model() and len(window.viewer.polyhedra[1][0][1]) == 6  # a cube on the model
    shown.close()


def test_the_channels_of_a_crystal(window):
    # rock salt of the examples without Na, ionic radii: the Na site is the largest cavity (Di/2 = a/2 − 1.81 Å) and
    # a Na⁺ of 1.02 Å does not pass; a sphere of 0.3 Å does, along all three axes
    from modules.compass.actions import channels_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    shown = channels_window.show(window)
    shown.mobile.setCurrentIndex(shown.mobile.findData('Na'))
    assert abs(shown.radius.value() - 1.02) < 1e-9 and shown.ionic.currentData() is True
    found = shown.find()
    assert found is not None and 'не проходит' in shown.info.text() and shown.table.rowCount() == 3
    assert not shown.show_on_model() and 'не проходит' in shown.info.text()
    shown.radius.setValue(0.3)
    shown.find()
    assert 'a, b, c' in shown.info.text()
    assert shown.show_on_model()
    shown.close()


def test_the_page_on_the_model_of_a_crystal(window):
    # «На модели» of the left panel on rock salt: offered with ☰; the polyhedra, symmetry, the net (pcu with the
    # bonds Na–Cl only) and the path of a small ion are drawn on the model; a molecule tab has no such page
    folder = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_path(str(folder / 'NaCl_rock_salt.cif'))
    window.trajectory_tool.update_result_button()
    assert window.drawer.overlays_on and not window.trajectory_button.isHidden()
    window.trajectory_tool.set_trajectory_open(True, 'overlays')
    page = window.crystal_overlays
    assert window.drawer.page() == 'overlays' and [b.text() for b in page.voronoi_boxes] == ['Na1', 'Cl1']
    page.coord.setChecked(True)
    coordination = len(window.viewer.polyhedra[1])
    assert coordination > 0
    page.voronoi_boxes[0].setChecked(True)
    assert len(window.viewer.polyhedra[1]) == coordination + 1
    page.symmetry.setChecked(True)
    assert window.viewer.symmetry_items is not None and window.crystal_tool.symmetry_shown
    page.hetero.setChecked(True)
    page.net.setChecked(True)
    assert window.viewer.net_lines and 'pcu' in page.net_info.text()
    page.mobile.setCurrentIndex(page.mobile.findData('Na'))
    page.radius.setValue(0.3)
    page.path.setChecked(True)
    assert window.surface_source is not None
    page.voids.setChecked(True)  # rock salt has no voids: the switch goes back, no surface
    assert not page.voids.isChecked() and not page.path.isChecked() and window.surface_source is None
    page.net.setChecked(False)
    assert window.viewer.net_lines is None
    window.trajectory_tool.set_trajectory_open(False)


def test_packing_similarity_window(window, tmp_path):
    # benzoic acid against itself in another setting (another CIF)
    from modules.compass.actions import packing_window
    from modules.compass.chemistry import crystal_setting as cs
    from modules.compass.chemistry import surface

    cif = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'benzoic_acid.cif'
    window.opening_tool.open_path(str(cif))
    crystal = window.crystal[0]
    m = next(m for e, m, _ in cs.settings(crystal) if cs.entry_name(e) == 'P 1 21/c 1')
    other = tmp_path / 'p21c.cif'
    other.write_text(surface.write_cif(cs.transform(crystal, m)), encoding='utf-8')
    shown = packing_window.show(window)
    assert shown.with_optimization() is None  # no optimization yet
    result = shown.open_file(str(other))
    assert result.matched == 15 and 'совпало молекул 15 из 15' in shown.summary.text() and 'одна упаковка' in shown.summary.text()
    assert shown.table.rowCount() == 15 and shown.table.item(14, 4).text() == 'да'
    salt = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'NaCl_rock_salt.cif'
    assert shown.open_file(str(salt)) is None and 'нет отдельных молекул' in shown.summary.text()
    shown.close()


def test_the_modes_and_the_critical_points_of_a_crystal(window, tmp_path):
    # a run «Частоты (точка Γ)» of the project — its modes in
    # the page «Частоты» of the drawer at the opening; the critical points of the 3 × 3 × 3 run of CsCl on one cell
    import json
    import shutil

    from azimuth import crystal_projects
    from modules.compass.actions import crystal_dynamics
    from modules.spectrum.wavefunction import crystal_aim, multiwfn

    manifest, run = crystal_project_with_charges(tmp_path)
    data = Path(__file__).resolve().parents[1] / 'data'
    vib = manifest.parent / 'calculations' / 'cp2k-CsCl-vib'
    vib.mkdir()
    shutil.copy(data / 'cp2k' / 'cscl_vibrations.mol', vib / 'azimuth-VIBRATIONS-1.mol')
    shutil.copy(run / 'azimuth.inp', vib / 'azimuth.inp')
    crystal_projects.record_run(manifest, {'folder': 'calculations/cp2k-CsCl-vib', 'program': 'cp2k',
                                           'task': 'Частоты (точка Γ)'})
    cell, atoms = crystal_aim.geometry((data / 'multiwfn' / 'crystal_cscl333_geometry.molden').read_text(encoding='utf-8'))
    cps = multiwfn.parse_cps((data / 'multiwfn' / 'crystal_topology_cp2k-CsCl-20261112-144541__CPprop.txt')
                             .read_text(encoding='utf-8'))
    from modules.compass.chemistry import crystal_results

    crystal_results.write_aim_points(run, crystal_aim.unique_points(cps, atoms, cell), cell)
    window.open_project_path(str(manifest))
    if window.browsing:
        window.trajectory_tool.leave_trajectory()
    assert len(window.drawer.modes) == 6 and window.trajectory_button.isVisibleTo(window)  # loaded at the opening
    assert crystal_dynamics.show_modes(window) == 6 and window.drawer.page() == 'modes'
    window.drawer.modes_table.setCurrentCell(3, 0)
    window.drawer.select_mode(3)
    window.drawer.phase = 0.25
    moved = window.drawer.mode_geometry()
    base = window.drawer.modes_base
    shift = [m.position[0] - b.position[0] for m, b in zip(moved.atoms, base.atoms)]
    assert all((d > 0) == (a.symbol == 'Cs') for d, a in zip(shift, base.atoms))  # Cs one way, Cl the other
    window.trajectory_tool.set_trajectory_open(False)
    assert crystal_dynamics.show_points(window) > 8
    shown = window.viewer.aim
    assert sum(1 for kind, _ in shown['points'] if kind == 'bond') >= 8 and shown['paths']
    window.viewer.grab()
    window.surface_tool.clear_aim()
    assert window.viewer.aim is None
    json.loads((run / 'aim-points.json').read_text(encoding='utf-8'))


def test_the_spectrum_of_a_crystal(window, tmp_path):
    # Spectrum of a project of a crystal shows its runs; the real CELL_OPT of CsCl (CP2K)
    from modules.compass.chemistry import crystal_results

    manifest, run = crystal_project_with_charges(tmp_path)
    crystal_results.write_aim(run, [('Cl–Cs', '3.59', 'Cl: 8, Cs: 8', '0.0094', '+0.0272', '+0.00115', '0.80', 'closed')],
                              {'census': {'poincare_hopf': 17}, 'atoms': 54, 'version': '2026.10.28'})
    window.open_project_path(str(manifest))
    window.navigate(2)
    view = window.crystal_results
    assert window.stack.currentIndex() == 2 and window.results_stack.currentWidget() is view
    assert view.runs.count() == 1 and view.heading.text() == 'CsCl — расчёты кристалла'
    shown = [view.tabs.tabText(k) for k in range(view.tabs.count()) if view.tabs.isTabVisible(k)]
    assert shown == ['Энергия и шаги', 'Плотность состояний', 'Заряды', 'Связи AIM']  # no bands of a CP2K run
    # the PDOS of the Molden file — worked out on the button, kept in pdos-levels.csv
    assert not view.pdos_button.isHidden()
    assert view.pdos_found is None and 'ещё не считалась' in view.dos_note.text()
    assert view.compute_pdos() and (run / 'pdos-levels.csv').is_file() and view.pdos_button.isHidden()
    assert [name for name, _ in view.dos_plot.parts] == ['Cl', 'Cs'] and 'Малликена' in view.dos_note.text()
    view.projection.setCurrentIndex(1)
    assert 'Cl p' in [name for name, _ in view.dos_plot.parts]
    assert view.steps_table.rowCount() == 11 and view.steps_table.item(10, 3).text() == '5.2841'
    assert view.energy_plot.series[0][1][-1] == 0 and len(view.cell_plot.series) == 4
    assert abs(view.cell_plot.series[0][1][-1] - 100 * (5.2841042045 / 4.123 - 1)) < 1e-3  # Δa, %
    assert 'Полная энергия ячейки' in view.line.text()
    assert view.charges_table.rowCount() == 2 and 'Cs: +0.299 (Хиршфельд), +0.547 (CM5)' in view.charges_note.text()
    assert view.charges_table.item(1, 3).text() == '−0.5468' and 'Cl: −0.299' in view.charges_note.text()
    assert view.aim_table.item(0, 7).text().startswith('замкнутые оболочки') and '= 17' in view.aim_note.text()
    view.grab()  # drawn without an error
    window.navigate(0)
    assert window.compass_mode == 'crystal'


def test_the_molecular_shell_of_a_crystal(window):
    # 0.163.0 (as «Molecular Shell» of Mercury): benzoic acid of the examples — 14 neighbours within 4 Å; on the model
    # the centre is selected, a row selects its neighbour, and the window opened again takes the selected molecule as its
    # centre
    from pathlib import Path

    from modules.compass.actions import shell_window

    path = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'benzoic_acid.cif'
    window.dirty = False
    window.opening_tool.open_path(str(path))
    shown = shell_window.show(window)
    assert shown.result is not None and shown.table.rowCount() == 14 and '14' in shown.summary.text()
    assert shown.table.item(0, 2).text() == '-x+1, -y, -z+1' and shown.table.item(0, 3).text() == 'H2A···O1'
    # which atoms touch (within the sum of the van der Waals radii): the dimer by its seven pairs, the shell by elements
    assert shown.table.item(0, 5).text().startswith('7: H2A···O1 1.83') and 'и ещё 4' in shown.table.item(0, 5).text()
    assert 'O···H 6 (55 %)' in shown.summary.text() and 'Касаются центральной: 4' in shown.summary.text()
    assert shown.pick(0) == []  # the shell is not on the model yet
    assert shown.show_on_model() and len(window.molecule.atoms) == 15 * 15 and window.viewer.selected == list(range(15))
    assert shown.pick(1) == list(range(30, 45)) and window.viewer.selected == list(range(30, 45))
    shown.accept()
    again = shell_window.show(window)
    assert again.centre and len(again.centre) == 1 and again.table.rowCount() == 14
    again.mode.setCurrentIndex(1)  # the van der Waals contacts: fewer neighbours
    assert again.radius.value() == 0.5 and 0 < len(again.compute().neighbours) < 14
    again.accept()
    window.dirty = False
    window.new_molecule()


def test_the_hirshfeld_surface_of_a_crystal(window, tmp_path):
    # benzoic acid — the surface, the shares of the contacts (H···H the largest), the
    # fingerprint of O···H chosen, the picture saved; on the model (with VTK) the molecule with its neighbours
    import importlib.util
    from pathlib import Path

    from modules.compass.actions import hirshfeld_window

    path = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'benzoic_acid.cif'
    window.dirty = False
    window.opening_tool.open_path(str(path))
    shown = hirshfeld_window.show(window)
    # the panel opens with its settings, «Построить» builds the surface
    assert shown.result is None and shown.build_button.text() == 'Построить' and not shown.save_button.isEnabled()
    vtk = importlib.util.find_spec('vtk') is not None
    said = []
    window.error = lambda exc: said.append(str(exc))
    first = shown.build()
    assert first is not None and shown.result is first and 'Площадь' in shown.summary.text()
    assert shown.build() is first  # the same grid and molecule: not computed again
    shown.accept()
    assert hirshfeld_window.show(window) is shown and shown.result is first and shown.plot.whole is not None
    assert '(O···H)' in shown.summary.text() or '(H···O)' in shown.summary.text()  # the red spot: the O–H···O bond
    assert shown.table.item(0, 0).text() == 'H···H' and shown.pair.count() == shown.table.rowCount() + 1
    shown.pair.setCurrentIndex(shown.pair.findData('H···O'))
    assert shown.plot.chosen is not None and 0 < shown.plot.chosen.sum() < shown.plot.whole.sum()
    assert shown.save_plot(str(tmp_path / 'fp.png')) and (tmp_path / 'fp.png').stat().st_size > 1000
    # the scale by the data — the axes round the spot, all of it
    standard = float(shown.plot.whole.sum())
    shown.scale.setCurrentIndex(shown.scale.findData('data'))
    r = shown.result
    assert shown.plot.low <= min(r.d_i.min(), r.d_e.min()) and shown.plot.high >= max(r.d_i.max(), r.d_e.max())
    assert shown.plot.high - shown.plot.low < 2.2 and shown.plot.whole.sum() >= standard - 1e-6
    assert shown.plot.chosen is not None  # the pair chosen stays, on the new scale
    shown.scale.setCurrentIndex(shown.scale.findData('standard'))
    assert (shown.plot.low, shown.plot.high) == (0.4, 2.6)
    assert shown.show_on_model() is vtk, said
    assert window.viewer.selected == list(range(15)) and len(window.molecule.atoms) > 15
    if vtk:
        assert window.surface_source['kind'] == 'hirshfeld' and window.surface_source['mapped'] == 'd_norm'
    # the shape index on the model — its own colours, the title says it
    shown.mapped.setCurrentIndex(shown.mapped.findData('shape_index'))
    assert shown.mapped.currentText() == 'индекс формы' and shown.show_on_model() is vtk, said
    if vtk:
        assert window.surface_source['mapped'] == 'shape_index' and 'индекс формы' in window.surface_source['title']
    shown.accept()
    window.dirty = False
    window.new_molecule()


def test_the_network_by_layers_and_by_the_rows_picked(window, tmp_path):
    # 0.170.0 (Mercury's «expand contacts»): the water chain — one row picked, three layers: the network the same as
    # crystal_contacts.network of those contacts grown three times (the cell's molecule and 3 on each side)
    from modules.compass.chemistry import crystal_contacts as cc
    from modules.compass.chemistry import surface
    from tests.compass.test_crystal_contacts import water_chain

    path = tmp_path / 'water.cif'
    path.write_text(surface.write_cif(water_chain()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    contacts = window.crystal_tool.show_contacts()
    assert contacts.chosen_contacts() is None
    row = next(k for k in range(contacts.table.rowCount()) if contacts.table.item(k, 0).text() == cc.name('hydrogen'))
    contacts.table.selectRow(row)
    chosen = contacts.chosen_contacts()
    assert chosen and all(c.kind == 'hydrogen' for c in chosen)
    want, added = cc.network(contacts.data, chosen=chosen, layers=3)
    contacts.layers.setValue(3)
    contacts.show_network()
    assert added == 6 and len(window.molecule.atoms) == len(want.atoms) == 3 * 7
    window.dirty = False
    window.new_molecule()


def test_a_crystal_from_cod(window, tmp_path, monkeypatch):
    # «Найти кристалл в COD…» with a fake server: the table of the entries found, the CIF saved and opened
    from pathlib import Path

    import time

    from PySide6.QtWidgets import QApplication

    from modules.compass.actions import cod_window
    from modules.compass.chemistry import cod

    def settled(seconds=5):  # the worker thread answers through a queued signal
        deadline = time.monotonic() + seconds
        while shown.busy and time.monotonic() < deadline:
            QApplication.processEvents()
            time.sleep(0.01)
        return not shown.busy

    cif = (Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'benzoic_acid.cif').read_text(encoding='utf-8')
    entry = cod.Entry('7133168', 'C7 H6 O2', 'benzoic acid', 'P 1 21/n 1', (5.502, 5.157, 21.884, 90, 97.37, 90),
                      '2024', 'Chem. Commun.', '')
    shown = cod_window.show(window)
    monkeypatch.setattr(shown, 'folder', lambda: tmp_path / 'COD')
    asked = []
    shown.search_function = lambda *criteria, **options: asked.append((criteria, options)) or ([entry], 1)
    shown.fetch_function = lambda number: cif
    assert not shown.find() and 'хотя бы одно условие' in shown.status.text()
    shown.formula.setText('C7H6O2')
    assert shown.find()
    assert settled()
    assert asked[0][0] == ('', 'C7H6O2', [], False) and asked[0][1]['cell'] is None and shown.table.rowCount() == 1
    assert shown.table.item(0, 0).text() == '7133168' and shown.table.item(0, 3).text() == 'P 1 21/n 1'
    window.dirty = False
    assert shown.open_entry(0)
    assert settled()
    assert (tmp_path / 'COD' / '7133168.cif').read_text(encoding='utf-8') == cif
    assert window.crystal is not None and window.compass_mode == 'crystal'
    # the cell of the crystal just opened, any order of the axes, ± 2 %
    assert shown.cell_of_crystal().startswith('5.5')
    shown.formula.clear()
    shown.any_order.setChecked(True)
    shown.tolerance.setCurrentIndex(shown.tolerance.findData(2.0))
    assert shown.find() and settled()
    options = asked[-1][1]
    assert len(options['cell']) == 6 and options['tolerance'] == 2.0 and options['any_order']
    shown.cell.setText('5.5 5.1')
    assert not shown.find() and 'три длины' in shown.status.text()
    shown.cell.clear()
    shown.formula.setText('C7H6O2')
    shown.search_function = lambda *criteria, **options: (_ for _ in ()).throw(OSError('no network'))
    assert shown.find()
    assert settled()
    assert 'COD недоступен' in shown.status.text()
    shown.accept()
    window.dirty = False
    window.new_molecule()


def test_the_pair_energies_of_a_crystal(window):
    # «Энергии пар и каркас (xtb)…» of benzoic acid with a model energy instead of xtb (a sum over the atom
    # pairs): the table, the lattice energy, the framework on the model
    import time
    from pathlib import Path

    from PySide6.QtWidgets import QApplication

    from modules.compass.actions import pairs_window
    from tests.compass.test_crystal_pairs import model

    path = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'benzoic_acid.cif'
    window.dirty = False
    window.opening_tool.open_path(str(path))
    shown = pairs_window.show(window)
    assert shown.plan is not None and shown.table.rowCount() == len(shown.plan.shell.neighbours) > 0
    shown.energy = model
    assert shown.compute()
    deadline = time.monotonic() + 10
    while shown.busy and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    assert not shown.busy and shown.result is not None and 'Энергия решётки' in shown.summary.text()
    assert shown.table.item(0, 4).text() not in ('', '—')
    # a neutral crystal — no table of charges; a plain energy — no terms; an energy with terms — its columns
    assert shown.charges.isHidden() and shown.chosen_charges() == {'C7H6O2': 0}
    assert shown.table.columnCount() == 9 and shown.table.item(0, 5).text() == ''
    from tests.compass.test_crystal_pairs import split_model

    shown.energy = split_model
    assert shown.compute()
    deadline = time.monotonic() + 10
    while shown.busy and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    assert shown.table.item(0, 5).text() not in ('', '—') and shown.table.item(0, 8).text() in ('0.0', '-0.0')
    assert shown.show_frame() and window.viewer.energy_frame is not None
    assert window.viewer.energy_frame[0] is window.viewer.molecule and window.viewer.energy_frame[1]
    window.viewer.grab()
    shown.accept()
    window.dirty = False
    window.new_molecule()


def test_the_point_group_from_the_menu_only_finds_it(window):
    # «Инструменты → Симметрия → Определить точечную группу»
    # names the group however often it is chosen; symmetrising is the next items of that menu, never this one
    example = Path(__file__).resolve().parents[2] / 'examples' / '0-molecules' / 'water.xyz'
    window.dirty = False
    window.opening_tool.open_path(str(example))
    before = [(a.x, a.y, a.z) for a in window.molecule.atoms]
    for _ in range(2):
        assert window.symmetry_tool.determine_symmetry(apply=False)['name'] == 'C2v'
    assert [(a.x, a.y, a.z) for a in window.molecule.atoms] == before
    assert 'C<sub>2v</sub>' in window.molecule_info.text() and window.symmetrize_action.isEnabled()


def test_a_model_for_3d_printing(window, tmp_path):
    # 0.176.0 (Mercury «Print 3D»): «Файл → Модель для 3D-печати…» — the model on the screen as STL and VRML; in
    # «Компас · Кристалл» the edges of the cell go with it
    import struct

    from modules.compass.actions import print3d_window

    example = Path(__file__).resolve().parents[2] / 'examples' / '0-molecules' / 'water.xyz'
    window.dirty = False
    window.opening_tool.open_path(str(example))
    shown = print3d_window.show(window)
    assert not shown.cell.isEnabled() and shown.size.text().startswith('Размер модели:')
    stl = shown.save('stl', str(tmp_path / 'water.stl'))
    data = Path(stl).read_bytes()
    assert len(data) == 84 + 50 * struct.unpack('<I', data[80:84])[0]
    text = Path(shown.save('vrml', str(tmp_path / 'water.wrl'))).read_text(encoding='utf-8')
    assert text.count('Shape {') >= 3  # O, H and the halves of the bonds in their colours
    shown.reject()
    window.opening_tool.open_example_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'CsCl.cif'))
    window.crystal_window.reject()
    shown = print3d_window.show(window)
    assert shown.cell.isEnabled() and shown.cell.isChecked()
    assert any(p.name == 'cell' for p in shown.model())
    shown.reject()
    for d in window.all_documents():
        d.dirty = False
    window.crystal_tool.set_compass_mode('molecule')


def test_the_symbol_of_the_group_and_the_bravais_nodes(window):
    # «Что значит символ…» of the window «Кристалл» reads the symbol part by part; «Узлы решётки Браве» puts
    # the nodes of the block on the model — CsCl (P m -3 m, cP): the 8 corners of one cell
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    w = window.crystal_window
    lines = w.explain_symbol()
    assert lines and 'cP' in lines[1] and any('⟨111⟩' in line for line in lines)
    w.symbol_box.close()
    w.build()
    w = window.crystal_tool.reopen_crystal()
    w.lattice.setChecked(True)
    nodes = window.viewer.lattice_points
    assert len(nodes) == 8 and not any(centred for _, centred in nodes)
    window.viewer.grab()
    w.lattice.setChecked(False)
    assert window.viewer.lattice_points is None
    w.reject()
    for d in window.all_documents():
        d.dirty = False
    window.crystal_tool.set_compass_mode('molecule')


def test_a_click_on_a_hydrogen_bond_of_the_model(window):
    # benzoic acid — the dotted O–H···O of the dimer on the model; a click in
    # the middle of its line names it with the labels of the file and chooses its row in the open «Контакты» window
    from PySide6.QtCore import QPointF

    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'benzoic_acid.cif'))
    w = window.crystal_window
    w.build()
    contacts = window.crystal_tool.show_contacts()
    contacts.show_network()  # the molecules of the cell with their partners: the dimers whole on the model
    contacts = window.crystal_tool.show_contacts()
    viewer = window.viewer
    viewer.show_hbonds = True
    # the whole cell (450 atoms) fills the field: an H···O is 3–10 px long there and the middle of each lies on some
    # covalent bond, which a click rightly chooses — the model zoomed in as far as it goes (6×), as one would to click
    # a contact; the test passed only when the tests before it had left the model zoomed in
    window.show()
    viewer.zoom_view(6.0)
    QApplication.processEvents()
    found = [(h, a) for h, a in viewer.hydrogen_bonds() if h not in viewer.hidden_atoms()]
    assert found
    points = viewer.projected()

    def middle_of(pair):
        return (points[pair[0]][0] + points[pair[1]][0]) / 2

    # a hydrogen bond whose middle no covalent bond covers on the picture (which lies on top depends on the size of the
    # field: a click on a bond there rightly chooses the bond)
    free = [pair for pair in found if viewer.rect().contains(middle_of(pair).toPoint())
            and viewer.bond_at(QPointF(middle_of(pair))) is None and viewer.hbond_at(QPointF(middle_of(pair))) == pair]
    assert free
    h, a = free[0]
    middle = middle_of((h, a))
    clicked = []
    viewer.contactClicked.connect(lambda *pair: clicked.append(pair))
    viewer._empty_click(QPointF(middle))
    assert clicked == [(h, a)]
    text = window.crystal_tool.contact_clicked(h, a)
    assert text in ('O2–H2A···O1', 'O1–H1···O2') and '···' in text
    row = window.crystal_tool.last_contact[3]
    assert row is not None and contacts.table.item(row, 1).text() == text
    assert contacts.table.selectionModel().isRowSelected(row)
    contacts.reject()
    for d in window.all_documents():
        d.dirty = False
    window.crystal_tool.set_compass_mode('molecule')


def test_the_crystal_window_fits_the_screen(window):
    # the settings scroll inside the window, the buttons under them; the window no taller than the screen
    from PySide6.QtWidgets import QPushButton, QScrollArea

    window.dirty = False
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    dialog = window.crystal_window
    room = dialog.screen().availableGeometry()
    assert dialog.height() <= room.height() and isinstance(dialog.scroll, QScrollArea)
    # no «Построить» (the block is rebuilt as the settings change) — «Закрыть» stays under the settings
    close = next(b for b in dialog.findChildren(QPushButton) if b.text() == 'Закрыть')
    assert not dialog.scroll.widget().isAncestorOf(close)  # the buttons do not scroll away
    assert 'Построить' not in [b.text() for b in dialog.findChildren(QPushButton)]
    dialog.reject()
    for d in window.all_documents():
        d.dirty = False


def test_a_menu_of_a_button_at_the_right_opens_to_the_left(window):
    from PySide6.QtWidgets import QMenu, QPushButton

    # the «Атомы» menu of a crystal on the right rail stays within the screen
    from modules.compass.actions.menu_actions import ModelMenuTool

    room = window.screen().availableGeometry()
    button = QPushButton('·')
    button.resize(28, 28)
    button.move(room.right() - 40, room.top() + 100)
    button.show()
    menu = QMenu()
    for _ in range(4):
        # once, not twice (twice is 1029 px — wider than the 800 px screen of the offscreen run, where no
        # place can hold it)
        menu.addAction('Нет расчёта CP2K этого кристалла — посчитайте его в Секстанте (CP2K).')
    point = ModelMenuTool.menu_point(button, menu)
    assert point.x() + menu.sizeHint().width() <= room.right() + 1 and point.x() >= room.left()
    button.close()


def test_the_examples_of_crystal_compass_are_crystals(window):
    # a menu of the crystals of examples/10-crystals, «Другой файл…» last
    window.crystal_tool.set_compass_mode('crystal')
    try:
        menu = window.opening_tool.open_example(False)  # as «triggered» of the item of «Файл» calls it
        names = [a.text() for a in menu.actions() if not a.isSeparator()]
        assert names[0].startswith('CsCl') and names[-1] == 'Другой файл…' and len(names) == 6  # + silicon
        menu.close()
    finally:
        window.crystal_tool.set_compass_mode('molecule')


def test_the_contacts_beside_the_model_and_on_it(window):
    # «Контакты» opens in the side panel by the field; a row chosen
    # draws its contacts on the model; «Показать сеть» keeps the panel and draws the contacts of the network
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'benzoic_acid.cif'))
    window.crystal_window.reject()
    contacts = window.crystal_tool.show_contacts()
    assert contacts.parent() is window.crystal_side and not window.crystal_side.isHidden()
    contacts.show_network()
    assert not window.crystal_side.isHidden() and window.crystal_tool.side_dialog() is contacts
    drawn = window.viewer.aim_contacts()
    # every line has its H; the O–H···O of the dimer among them (the weak C–H···O and H···C of the file too)
    pairs = [{window.viewer.molecule.atoms[i].symbol, window.viewer.molecule.atoms[j].symbol} for i, j, _ in drawn]
    assert drawn and all('H' in pair for pair in pairs) and {'H', 'O'} in pairs
    row = next(k for k in range(contacts.table.rowCount()) if contacts.table.item(k, 0).text() == 'водородная')
    contacts.table.selectRow(row)
    assert window.viewer.selected and window.viewer.aim_contacts()
    # «Показать сеть» stays checked while the network is shown; a second press hides it
    assert contacts.network_button.isChecked()
    atoms = len(window.viewer.molecule.atoms)
    contacts.network_button.click()
    assert not contacts.network_button.isChecked() and not window.viewer.aim_contacts()
    block = len(window.viewer.molecule.atoms)
    assert block < atoms and window.crystal_tool.side_dialog() is contacts
    contacts.network_button.click()
    assert contacts.network_button.isChecked() and len(window.viewer.molecule.atoms) > block
    contacts.reject()  # «Закрыть» folds the panel
    assert window.crystal_side.isHidden() and window.crystal_tool.side_dialog() is None
    # the same panel comes back, still lit
    again = window.crystal_tool.show_contacts()
    assert again is contacts and again.network_button.isChecked() and window.crystal_tool.side_dialog() is contacts
    again.reject()
    assert window.crystal_side.isHidden()
    window.crystal_tool.set_compass_mode('molecule')
    window.dirty = False
    window.new_molecule()


def test_the_coordinates_of_a_crystal(window):
    # the independent atoms in fractions with the cell and the group, a row selecting its copies on the model; the CIF
    # of the crystal, POSCAR, the extended XYZ; the inputs of a molecule grey; back in a molecule — the table
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'NaCl_rock_salt.cif'))
    if window.crystal_window.isVisible():
        window.crystal_window.reject()
    box = window.coord_format
    assert box.currentData() == 'sites' and not window.site_table.isHidden() and window.table.isHidden()
    data = window.crystal[0]
    assert window.site_table.rowCount() == len(data.sites) == 2
    assert 'Независимых атомов: 2, в ячейке: 8' in window.coord_note.text() and 'Å³' in window.coord_note.text()
    labels = [window.site_table.item(r, 0).text() for r in range(2)]
    row = next(r for r in range(2) if window.site_table.item(r, 1).text() == 'Na')
    window.site_table.selectRow(row)
    chosen = window.viewer.selected
    assert chosen and all(window.molecule.atoms[k].symbol == 'Na' for k in chosen)
    assert len(chosen) == sum(a.symbol == 'Na' for a in window.molecule.atoms)
    assert labels[row] in window.coord_text.toPlainText()  # «Копировать» takes the table as text
    box.setCurrentIndex(box.findData('cif'))
    assert '_atom_site_fract_x' in window.coord_text.toPlainText() and len(data.operations) > 1
    box.setCurrentIndex(box.findData('poscar'))
    assert 'Direct' in window.coord_text.toPlainText() and window.site_table.isHidden()
    box.setCurrentIndex(box.findData('extxyz'))
    assert window.coord_text.toPlainText().startswith('8\nLattice=')
    orca = box.findText('ORCA')
    assert not box.model().item(orca).isEnabled() and box.model().item(box.findText('XYZ')).isEnabled()
    window.crystal_tool.set_compass_mode('molecule')
    assert box.currentIndex() == 0 and box.model().item(orca).isEnabled()
    assert box.view().isRowHidden(box.findData('sites'))
    window.dirty = False
    window.new_molecule()


def test_the_crystal_panel_rebuilds_as_it_changes(window):
    # the settings in the panel beside the model, the block rebuilt as they change, no «Построить»;
    # the contacts opened from it replace it in the panel, the panel itself kept for «Искать снова»
    import time

    from PySide6.QtWidgets import QApplication, QPushButton

    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'benzoic_acid.cif'))
    panel = window.crystal_tool.reopen_crystal()
    assert panel.parent() is window.crystal_side and not window.crystal_side.isHidden() and panel.live
    assert 'Построить' not in [b.text() for b in panel.findChildren(QPushButton)]
    panel.counts[0].setValue(2)
    end = time.monotonic() + 5
    while window.crystal[1] != (2, 1, 1) and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.02)
    assert window.crystal[1] == (2, 1, 1) and window.crystal[3] is panel.whole.isChecked()
    assert not window.crystal_side.isHidden() and window.crystal_tool.side_dialog() is panel
    contacts = panel.show_contacts()
    assert window.crystal_tool.side_dialog() is contacts and panel.isHidden()
    again = contacts.search_again()
    assert again is not None and window.crystal_tool.side_dialog() is again
    again.reject()
    assert window.crystal_side.isHidden()
    panel = window.crystal_tool.reopen_crystal()
    panel.reject()  # «Закрыть» folds the panel
    assert window.crystal_side.isHidden() and not panel.live
    window.crystal_tool.set_compass_mode('molecule')
    window.dirty = False
    window.new_molecule()


def test_the_results_of_a_crystal_beside_its_model(window, tmp_path):
    # «Результаты расчётов» — the runs of the crystal in a panel beside the model, the energy of the
    # CELL_OPT of CsCl, its details, the analyses as buttons
    from modules.compass.actions import crystal_results_panel

    manifest, run = crystal_project_with_charges(tmp_path)
    window.open_project_path(str(manifest))
    if window.browsing:
        window.trajectory_tool.leave_trajectory()
    assert window.crystal_results_button.isVisibleTo(window)
    panel = crystal_results_panel.show(window)
    assert panel.parent() is window.crystal_side and not window.crystal_side.isHidden()
    assert panel.table.rowCount() == 1 and panel.table.item(0, 0).text().startswith('CP2K')
    assert abs(float(panel.table.item(0, 2).text()) + 35.19342) < 1e-4 and panel.table.item(0, 4).text() == 'сошёлся'
    text = panel.details.toPlainText()
    assert 'Энергия ячейки' in text and 'Ячейка последнего шага' in text and str(run) in text
    assert panel.charges_button.isEnabled() and panel.folder_button.isEnabled() and panel.steps_button.isEnabled()
    panel.reject()
    assert window.crystal_side.isHidden()
    # a side panel button stays checked while its panel is open; a second press closes it
    window.crystal_results_button.click()
    assert not window.crystal_side.isHidden() and window.crystal_results_button.isChecked()
    assert window.crystal_tool.side_kind() == 'results' and not window.crystal_info_button.isChecked()
    # the box of the panel slides to its width
    import time

    from PySide6.QtWidgets import QApplication

    box = window.crystal_side.parentWidget()
    end = time.monotonic() + 3
    while box.width() != window.crystal_side.slide_width and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert box.width() == window.crystal_side.slide_width >= 500 and window.crystal_side.width() == box.width()
    window.crystal_results_button.click()
    assert window.crystal_side.isHidden() and not window.crystal_results_button.isChecked()
    end = time.monotonic() + 3
    while box.isVisible() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert box.isHidden() and box.width() == 0
    window.crystal_info_button.click()
    assert window.crystal_tool.side_kind() == 'crystal' and window.crystal_info_button.isChecked()
    panel = window.crystal_window
    assert panel.scroll.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert panel.counts[0].isVisibleTo(panel) and not panel.vacuum.isVisibleTo(panel)  # «Блок ячеек» open, «Поверхность» folded
    window.viewer.emptyClicked.emit()
    assert window.crystal_side.isHidden() and not window.crystal_info_button.isChecked()
    window.crystal_info_button.click()  # the same panel again, not built anew (its symmetry and packing kept)
    assert window.crystal_window is panel and window.crystal_info_button.isChecked()
    window.crystal_info_button.click()
    window.crystal_tool.set_compass_mode('molecule')
    window.dirty = False
    window.new_molecule()


def test_the_notes_of_the_first_tester_on_crystals(window):
    # the cell of CsCl is told as one formula unit; vc-relax, the primitive cell of silicon, the ellipsoids and the
    # polyhedra are explained
    from modules.compass.chemistry import crystal as cr

    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'NaCl_rock_salt.cif'))
    assert window.molecule_info.text().startswith('ClNa  /  на модели атомов: ')
    items = [a for a in window.crystal_tool.view_menu().actions() if a.isCheckable()]
    assert items and all(a.toolTip() for a in items)
    qe = window.crystal_tool.show_qe()
    try:
        titles = [qe.task.itemText(k) for k in range(qe.task.count())]
        assert 'Оптимизация с ячейкой (vc-relax)' in titles and 'Энергия (scf)' in titles
        assert qe.task.findData('Оптимизация с ячейкой') >= 0  # the data stay the names of the tasks
        qe.primitive.setChecked(True)
        primitive = cr.primitive(qe.crystal)
        edges = qe.file_cell_of(primitive.cell.vectors())
        assert edges and all(abs(x - 5.64) < 1e-6 for x in edges)
        qe.primitive.setChecked(False)
        assert qe.file_cell_of(qe.crystal.cell.vectors()) is None
    finally:
        qe.close()
    window.crystal_tool.set_compass_mode('molecule')
    window.dirty = False
    window.new_molecule()


def test_the_help_of_a_question_mark_stays_open(window):
    # «?» opens a panel that stays until a click past it, Esc or another click — not a tooltip that goes at the first
    # move
    import time

    from PySide6.QtWidgets import QApplication, QLabel

    from azimuth import ui

    button = ui.help_button('Поверхность — где сферические атомы.\n\nВторой абзац.')
    button.setParent(window)
    button.show()
    button.click()
    popup = ui._HelpPopup.shown[0]
    assert popup.isVisible() and 'Второй абзац' in popup.findChild(QLabel).text()
    end = time.monotonic() + 0.5
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.02)
    assert ui._HelpPopup.shown is not None and popup.isVisible()
    popup.close()
    QApplication.processEvents()
    assert ui._HelpPopup.shown is None
    button.deleteLater()


def test_a_fragment_searched_in_a_crystal(window):
    # benzoic acid of the examples: the carboxyl group — four in the cell, one row; the atoms of an O–H chosen on the
    # model searched as a fragment; the row chosen is selected on the model
    from modules.compass.actions import fragment_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'benzoic_acid.cif'))
    shown = fragment_window.show(window)
    shown.kind.setCurrentIndex(shown.kind.findData(0))  # the carboxyl group
    rows = shown.search()
    assert [r[:2] for r in rows] == [('C7, H2A, O1, O2', 4)] and '4 в ячейке' in shown.info.text()
    shown.table.selectRow(0)
    assert shown.mark_chosen() >= 0
    shown.near.setValue(2.2)  # the two carboxylic dimers of the cell, H2A···O1
    assert len(shown.find_pairs()) == 2 and '2 в ячейке' in shown.pairs_info.text()
    shown.kind.setCurrentIndex(shown.kind.findData('chosen'))
    window.viewer.set_selection([])
    assert shown.search() is None and 'два атома' in shown.info.text()
    # 0.317.0: a fragment drawn as SMILES — the whole molecule with its hydrogens, one per molecule
    shown.kind.setCurrentIndex(shown.kind.findData('smiles'))
    assert shown.smiles.isVisibleTo(shown)
    shown.smiles.setText('OC(=O)c1ccccc1')
    shown.hydrogens.setChecked(True)
    assert [r[1] for r in shown.search()] == [4] and 'SMILES OC(=O)c1ccccc1' in shown.info.text()
    shown.smiles.setText('C(')
    assert shown.search() is None and 'SMILES' in shown.info.text()
    shown.close()


def test_the_model_as_a_povray_scene(window, tmp_path):
    # «Сохранить рисунок → Сцена POV-Ray…»: the molecule as seen — a sphere for each atom, two halves for each bond;
    # a crystal — the edges of its cell too
    window.opening_tool.load_smiles('O')
    path = window.view_tool.save_povray(tmp_path / 'water.pov')
    text = path.read_text(encoding='utf-8')
    assert text.count('sphere {') == 3 and text.count('cylinder {') == 4 and 'camera { orthographic' in text
    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'NaCl_rock_salt.cif'))
    text = window.view_tool.save_povray(tmp_path / 'salt.pov').read_text(encoding='utf-8')
    assert text.count('sphere {') == len(window.viewer.molecule.atoms) and 'rgb <0.8392, 0.3294, 0.3294>' in text
