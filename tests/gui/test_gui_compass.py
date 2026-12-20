"""Window tests — Compass: building, selecting, measuring and editing (split from test_gui.py on 2026-11-08; the view
and the model — test_gui_compass_view.py, the tools of the menus — test_gui_compass_tools.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers
from azimuth.core import ETHANE_START  # noqa: E402 — the ethane of the tests of fragments


def test_mouse_places_atom_at_clicked_position(window, app):
    window.new_molecule()
    window.element.setCurrentText('C')
    show_model(window, app)
    point = QPoint(window.viewer.width() // 2 + 100, window.viewer.height() // 2 - 50)
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=point)
    assert len(window.molecule.atoms) == 1
    # the first atom is the origin wherever it was put; it stays under the click
    assert window.molecule.atoms[0].position == pytest.approx((0, 0, 0), abs=1e-7)
    projected = window.viewer.projected()[0][0]
    assert abs(projected.x() - point.x()) < 0.01 and abs(projected.y() - point.y()) < 0.01
    # a second atom bonded to it: the origin is the middle of the bond, the view turns about it, nothing moves
    # (without «Выравнивать при построении», which may move the first atom a little)
    window.bond_length.setValue(1.5)
    tidy = window.tidy_live_action.isChecked()
    window.tidy_live_action.setChecked(False)
    try:
        QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=point)
    finally:
        window.tidy_live_action.setChecked(tidy)
    a, b = (atom.position for atom in window.molecule.atoms)
    assert len(window.molecule.atoms) == 2 and tuple(x + y for x, y in zip(a, b)) == pytest.approx((0, 0, 0), abs=1e-7)
    assert window.viewer.camera()[0] == (0.0, 0.0, 0.0)
    first = window.viewer.projected()[0][0]
    assert abs(first.x() - point.x()) < 0.01 and abs(first.y() - point.y()) < 0.01


def test_molecule_put_where_clicked_with_its_centre_at_the_origin(window, app):
    # a molecule of the library in the empty field: where the click was, centred at the origin
    from math import fsum

    window.new_molecule()
    show_model(window, app)
    window.model_menu_tool.choose_molecule('Бензол · C₆H₆')
    point = QPoint(window.viewer.width() // 2 - 120, window.viewer.height() // 2 + 60)
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=point)
    atoms = window.molecule.atoms
    assert window.molecule.formula == 'C6H6'
    assert [fsum(a.position[k] for a in atoms) / len(atoms) for k in range(3)] == pytest.approx([0, 0, 0], abs=1e-7)
    centre = window.viewer.screen((0, 0, 0))
    assert abs(centre.x() - point.x()) < 0.01 and abs(centre.y() - point.y()) < 0.01


def test_the_origin_put_in_an_atom_of_a_drawn_molecule_stays_there(window):
    # the centring of a drawn structure is for building only; an edit of the coordinates is kept
    window.new_molecule()
    window.element.setCurrentText('C')
    window.place_on_model((0, 0, 0), None)
    window.place_on_model((0, 0, 0), 0)  # C–C: the origin in the middle of the bond
    assert window.molecule.atoms[1].position != pytest.approx((0, 0, 0), abs=1e-3)
    window.viewer.set_selection([1])
    window.chem_actions['origin'].trigger()
    assert window.molecule.atoms[1].position == pytest.approx((0, 0, 0), abs=1e-7)
    window.place_on_model((0, 0, 0), 1)  # building on: the origin chosen stays where it was put
    assert window.molecule.atoms[1].position == pytest.approx((0, 0, 0), abs=1e-7)
    # «И с тремя тоже не уверен»: «Оси по трём выделенным атомам» — the first at the origin, the second on +X, the third
    # in the plane XY (Y > 0), in a drawn molecule too
    window.place_on_model((0, 0, 0), 0)
    window.viewer.set_selection([0, 1, 2])
    window.chem_actions['axes3'].trigger()
    a, b, c = (window.molecule.atoms[i].position for i in (0, 1, 2))
    assert a == pytest.approx((0, 0, 0), abs=1e-7)
    assert b[1] == pytest.approx(0, abs=1e-7) and b[2] == pytest.approx(0, abs=1e-7) and b[0] > 0
    assert c[2] == pytest.approx(0, abs=1e-7) and c[1] > 0


def test_a_structure_from_a_file_keeps_its_coordinates(window):
    # only a structure drawn (centred) is kept centred; the coordinates of a file stay
    from azimuth.core import Atom, Molecule

    window.load_molecule(Molecule('', (Atom('C', 5, 5, 5),)))
    window.element.setCurrentText('O')
    window.build_mode.setCurrentIndex(1)
    window.place_on_model((0, 0, 0), 0)
    assert window.molecule.atoms[0].position == pytest.approx((5, 5, 5), abs=0.05)  # not moved to the centre


def test_mouse_attaches_atom_and_undo_redo(window, app):
    window.new_molecule()
    window.element.setCurrentText('C')
    show_model(window, app)
    QTest.mouseClick(
        window.viewer, Qt.MouseButton.LeftButton, pos=QPoint(window.viewer.width() // 2, window.viewer.height() // 2)
    )
    window.element.setCurrentText('O')
    window.bond_order.setCurrentText('2')
    window.bond_length.setValue(1.22)
    point = window.viewer.projected()[0][0].toPoint()
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=point)
    assert len(window.molecule.atoms) == 2 and window.molecule.bonds == ((0, 1, 2),)
    window.undo_geometry()
    assert len(window.molecule.atoms) == 1
    window.redo_geometry()
    assert len(window.molecule.atoms) == 2 and window.molecule.bonds == ((0, 1, 2),)


def test_fragments_can_be_placed_and_attached(window, app):
    window.new_molecule()
    window.build_mode.setCurrentIndex(2)
    window.fragment.setCurrentText('Метил · —CH₃')
    show_model(window, app)
    QTest.mouseClick(
        window.viewer, Qt.MouseButton.LeftButton, pos=QPoint(window.viewer.width() // 2, window.viewer.height() // 2)
    )
    assert window.molecule.formula == 'CH3'
    window.fragment.setCurrentText('Гидроксил · —OH')
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=window.viewer.projected()[0][0].toPoint())
    assert window.molecule.formula == 'CH4O' and window.table.rowCount() == 6
    assert (0, 4, 1) in window.molecule.bonds


def test_selection_bond_change_delete_and_undo(window, app):
    show_model(window, app)
    a = window.viewer.projected()[0][0].toPoint()
    b = window.viewer.projected()[1][0].toPoint()
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=a)
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=b)
    assert len(window.viewer.selected) == 2 and window.bond_button.isEnabled()
    window.apply_bond(remove=True)
    assert all({a, b} != {0, 1} for a, b, o in connections(window.molecule))
    window.bond_order.setCurrentText('2')
    window.apply_bond()
    assert (0, 1, 2) in connections(window.molecule)
    window.remove_atom()
    assert len(window.molecule.atoms) == 1
    window.undo_geometry()
    assert len(window.molecule.atoms) == 3


def test_invalid_coordinate_cannot_be_overwritten_by_builder(window, monkeypatch):
    errors = []
    monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))
    count = len(window.molecule.atoms)
    window.table.item(0, 1).setText('invalid')
    window.place_on_model((10, 10, 10), None)
    assert errors and len(window.molecule.atoms) == count
    assert window.table.item(0, 1).text() == 'invalid'
    window.undo_geometry()
    assert window.table.item(0, 1).text() != 'invalid'


def test_empty_canvas_no_stale_molecule(window):
    window.new_molecule()
    assert window.viewer.molecule.atoms == ()
    assert window.table.rowCount() == 0 and not window.export_button.isEnabled()
    restored, _ = read_project(project_text(window.molecule, window.calculation()))
    assert restored.atoms == ()


def test_builder_fits_small_window(window, app):
    show_model(window, app)
    window.resize(1050, 730)
    app.processEvents()
    page = window.structure_tabs.widget(0)
    assert window.viewer.geometry().bottom() < page.height()
    assert window.selection_info.geometry().bottom() < page.height()


def test_table_edit_history_and_sync(window):
    original = window.molecule.atoms[1].x
    window.structure_tabs.setCurrentIndex(1)
    window.table.item(1, 1).setText('1.02')
    assert window.viewer.molecule.atoms[1].x == 1.02
    window.undo_geometry()
    assert window.molecule.atoms[1].x == original
    window.redo_geometry()
    assert window.table.item(1, 1).text() == '1.02000000'


def test_mode_specific_controls(window, app):
    # editing the structure (atom / fragment / molecule buttons) and moving (atom / fragment / molecule) are separate
    show_model(window, app)
    structure = [window.element_button, window.fragment_button, window.molecule_button]
    movers = list(window.move_kind_buttons.values())
    assert not any(b.isVisible() for b in structure + movers)
    window.edit_toggle.click()
    assert (
        window.viewer.mode == 'atom'
        and all(b.isVisible() for b in structure)
        and not any(b.isVisible() for b in movers)
    )
    assert window.element_button.isChecked() and not window.fragment_button.isChecked()
    window.model_menu_tool.choose_fragment('Гидроксил · —OH')
    assert (
        window.viewer.mode == 'fragment'
        and window.fragment_button.isChecked()
        and not window.element_button.isChecked()
    )
    assert [a.text() for a in window.model_menu_tool.fragment_menu().actions() if a.isChecked()] == ['Гидроксил · —OH']
    assert window.choice_label.text() == 'Гидроксил · —OH'
    window.edit_toggle.click()
    assert window.viewer.mode == 'view' and not any(b.isVisible() for b in structure + movers)
    window.move_kind.setCurrentIndex(2)
    window.move_button.click()
    assert (
        window.viewer.mode == 'move'
        and all(b.isVisible() for b in movers)
        and not any(b.isVisible() for b in structure)
    )
    assert window.move_button.isChecked() and not window.edit_toggle.isChecked()
    assert window.move_kind_buttons['atom'].isChecked() and window.viewer.move_target == 'atom'  # an atom by default
    window.move_kind_buttons['molecule'].click()
    assert window.viewer.move_target == 'molecule' and [
        k for k, b in window.move_kind_buttons.items() if b.isChecked()
    ] == ['molecule']
    window.move_button.click()
    assert window.viewer.mode == 'view'


def test_right_click_on_bond_sets_its_order(window, app):
    show_model(window, app)
    window.load_molecule(read_xyz(ETHANE_START))
    a, b = 0, 1
    menu = window.model_menu_tool.bond_menu(a, b)
    assert [x.text() for x in menu.actions() if not x.isSeparator()] == [
        'Одинарная связь',
        'Двойная связь',
        'Тройная связь',
        'Ароматическая (линия и пунктир)',  # the types and the colour of a bond (as Chemcraft)
        'Частичная / координационная (пунктир)',
        'Цвет связи…',
        'Закрепить длину связи для оптимизации',
        'Разорвать связь',
        'Вращать вокруг этой связи…',
    ]
    assert menu.actions()[0].isChecked()
    menu.actions()[1].trigger()
    from modules.compass.chemistry.builder import connections

    assert next(o for i, j, o in connections(window.molecule) if {i, j} == {a, b}) == 2
    window.undo_geometry()
    assert next(o for i, j, o in connections(window.molecule) if {i, j} == {a, b}) == 1
    # the viewer finds the bond between the two projected carbons
    p, q = window.viewer.projected()[a][0], window.viewer.projected()[b][0]
    assert window.viewer.bond_at((p + q) / 2) in ((a, b), (b, a))


def test_summary_names_the_structure_or_shows_the_formula(window, app):
    show_model(window, app)
    window.load_molecule(read_xyz(EXAMPLES['Вода · H₂O']))
    assert window.molecule_info.text() == 'H₂O  /  атомов: 3'  # the formula and the atoms only
    window.iupac_button.click()
    assert window.molecule_info.text() == 'вода  /  H₂O  /  атомов: 3'
    window.element.setCurrentText('Xe')
    window.build_mode.setCurrentIndex(1)
    window.place_on_model((6, 0, 0), None)
    assert window.molecule.title == '' and window.molecule_info.text() == 'H₂OXe  /  атомов: 4'
    window.undo_geometry()
    assert window.molecule_info.text().startswith('вода')


def test_measurement_fields_clear_and_update(window):
    window.viewer.set_selection([1])
    assert float(window.measure_fields[0].text()) == pytest.approx(0.7586)
    assert window.measure_fields[3].text() == ''
    window.viewer.set_selection([1, 0])
    assert window.measure_fields[3].text().endswith('Å')
    assert all(not f.text() for f in window.measure_fields[:3])
    window.viewer.set_selection([1, 0, 2])
    assert window.measure_fields[3].text().endswith('°')
    window.viewer.set_selection([])
    assert all(not f.text() for f in window.measure_fields)
    window.fragment.setCurrentText('Метил · —CH₃')
    window.build_mode.setCurrentIndex(2)
    window.place_on_model((10, 0, 0), None)
    window.viewer.set_selection([0, 1, 2, 3, 4])
    assert not window.measure_fields[3].text()


def test_coordinate_unit_toggle_no_geometry_change(window):
    from modules.compass.chemistry.geometry_tools import BOHR

    mol = window.molecule
    dirty = window.dirty
    history = len(window.undo_history)
    for i in range(4):
        window.coord_units.setCurrentIndex(1)
        assert float(window.table.item(1, 1).text()) == pytest.approx(mol.atoms[1].x / BOHR)
        window.coord_units.setCurrentIndex(0)
    assert window.molecule == mol and window.dirty == dirty and len(window.undo_history) == history
    window.coord_units.setCurrentIndex(1)
    window.table.item(1, 1).setText('2')
    assert window.molecule.atoms[1].x == pytest.approx(2 * BOHR)
    window.undo_geometry()
    assert window.molecule.atoms[1].x == pytest.approx(mol.atoms[1].x, abs=1e-8)
    window.coord_format.setCurrentText('XYZ')
    assert not window.coord_units.isEnabled() and window.coord_units.currentIndex() == 0
    assert window.coord_text.toPlainText().startswith('3\n')


def test_bond_toggle_and_keyboard_scope(window, app):
    show_model(window, app)
    window.viewer.set_selection([0, 1])
    window.viewer.setFocus()
    original = connections(window.molecule)
    QTest.keyClick(window.viewer, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
    assert connections(window.molecule) != original
    QTest.keyClick(window.viewer, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
    assert set(connections(window.molecule)) == set(original)
    window.structure_tabs.setCurrentIndex(1)
    window.table.editItem(window.table.item(0, 1))
    app.processEvents()
    from PySide6.QtWidgets import QLineEdit

    editor = window.table.findChild(QLineEdit)
    QTest.keyClick(editor, Qt.Key.Key_Delete)
    assert len(window.molecule.atoms) == 3


def test_dihedral_and_undefined_angle_fields(window):
    window.load_molecule(
        Molecule('dihedral', (Atom('C', 1, 0, 0), Atom('C', 0, 0, 0), Atom('C', 0, 1, 0), Atom('C', 0, 1, 1)))
    )
    window.viewer.set_selection([0, 1, 2, 3])
    assert window.measure_fields[3].text() == '-90.00000 °'
    window.load_molecule(
        Molecule('linear', (Atom('C', 0, 0, 0), Atom('C', 1, 0, 0), Atom('C', 2, 0, 0), Atom('C', 2, 1, 0)))
    )
    window.viewer.set_selection([0, 1, 2, 3])
    assert window.measure_fields[3].text() == 'Не определён'


def test_gaussian_charge_and_units_note_refresh(window):
    window.coord_format.setCurrentText('Gaussian')
    window.coord_units.setCurrentIndex(1)
    window.charge.setValue(1)
    window.spin.setValue(2)
    assert window.coord_text.toPlainText().startswith('1 2\n')
    assert 'Units=Bohr' in window.coord_note.text()


def test_invalid_coordinate_blocks_unit_switch(window, monkeypatch):
    errors = []
    monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))
    window.table.item(0, 1).setText('invalid')
    window.coord_units.setCurrentIndex(1)
    assert errors and window.coord_units.currentIndex() == 0
    assert window.table.item(0, 1).text() == 'invalid'


def test_center_space_keeps_orientation(window, app):
    show_model(window, app)
    view = window.viewer
    view.yaw = 0.7
    view.pitch = 0.2
    view.roll = 0.3
    view.zoom = 2
    view.keep_camera()
    view.setFocus()
    QTest.keyClick(view, Qt.Key.Key_Space)
    assert (view.yaw, view.pitch, view.roll) == (0.7, 0.2, 0.3)
    assert view.zoom == 1 and view.locked_camera is None


def test_click_selection_without_modifiers_and_right_reset(window, app):
    show_model(window, app)
    points = window.viewer.projected()
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=points[0][0].toPoint())
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=points[1][0].toPoint())
    assert window.viewer.selected == [0, 1]
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=points[0][0].toPoint())
    assert window.viewer.selected == [1]
    QTest.mouseClick(window.viewer, Qt.MouseButton.RightButton, pos=points[1][0].toPoint())
    assert window.viewer.selected == []


def test_hold_fragment_one_undo(window, app):
    show_model(window, app)
    window.edit_toggle.click()
    window.viewer.set_selection([0, 1])
    window.panel_toggle.click()
    app.processEvents()
    original = window.molecule
    before = len(window.undo_history)
    b = window.rotation_buttons[1]
    QTest.mousePress(b, Qt.MouseButton.LeftButton)
    QTest.qWait(410)
    # still held after several steps (an empty selection during the reload used to disable the button)
    assert b.isDown() and b.running and b.repeated and window.viewer.selected == [0, 1]
    QTest.mouseRelease(b, Qt.MouseButton.LeftButton)
    assert window.molecule != original
    assert len(window.undo_history) == before + 1
    window.undo_geometry()
    assert window.molecule == original


def test_move_whole_molecule_preserves_distances(window, app):
    from math import dist

    show_model(window, app)
    window.move_button.click()
    window.move_kind.setCurrentIndex(2)
    original = window.molecule
    start = window.viewer.projected()[0][0].toPoint()
    QTest.mousePress(window.viewer, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(window.viewer, start + QPoint(40, 20))
    QTest.mouseRelease(window.viewer, Qt.MouseButton.LeftButton, pos=start + QPoint(40, 20))
    shifts = [
        tuple(b.position[k] - a.position[k] for k in range(3)) for a, b in zip(original.atoms, window.molecule.atoms)
    ]
    assert dist(shifts[0], (0, 0, 0)) > 0.01
    for shift in shifts:
        assert shift == pytest.approx(shifts[0], abs=1e-7)
    window.undo_geometry()
    assert window.molecule == original


def test_move_one_molecule_of_a_dimer_and_a_chain(window, app):
    # «Молекула целиком» moves only the molecule of the pressed atom (the other water stays);
    # the drag from the empty field turns the view; «Цепочка» moves the methyl of toluene, the ring stays
    from modules.compass.chemistry import library
    from math import dist

    show_model(window, app)
    water = ((0.0, 0.0, 0.0), (0.96, 0.0, 0.0), (-0.24, 0.93, 0.0))
    atoms = tuple(Atom(s, *p) for s, p in zip('OHH', water)) + tuple(Atom(s, x + 3.2, y, z) for s, (x, y, z) in zip('OHH', water))
    dimer = Molecule('dimer', atoms)
    window.load_molecule(dimer)
    window.move_button.click()
    window.move_kind_buttons['molecule'].click()

    def drag(index=None, by=QPoint(30, 25)):
        start = window.viewer.projected()[index][0].toPoint() if index is not None else QPoint(4, window.viewer.height() - 4)
        QTest.mousePress(window.viewer, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(window.viewer, start + by)
        QTest.mouseRelease(window.viewer, Qt.MouseButton.LeftButton, pos=start + by)

    drag(3)
    moved = [i for i in range(6) if window.molecule.atoms[i].position != pytest.approx(dimer.atoms[i].position, abs=1e-6)]
    assert moved == [3, 4, 5] and window.viewer.selected == [3, 4, 5]  # the moved molecule is selected
    point = window.viewer.projected()[0][0].toPoint()
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=point)
    assert window.viewer.selected == [0, 1, 2]  # a click selects the whole molecule of the atom
    window.undo_geometry()
    turned = (window.viewer.basis, window.viewer.yaw, window.viewer.pitch)
    drag()  # from the empty field the view turns, the structure stays
    assert all(window.molecule.atoms[i].position == pytest.approx(dimer.atoms[i].position, abs=1e-6) for i in range(6))
    assert (window.viewer.basis, window.viewer.yaw, window.viewer.pitch) != turned
    toluene = library.molecule(next(k for k in library.keys() if k.startswith('Метилбензол')))
    window.load_molecule(toluene)
    window.move_kind_buttons['chain'].click()
    assert window.viewer.move_target == 'chain' and window.move_kind_buttons['chain'].isChecked()
    methyl = next(i for i, a in enumerate(toluene.atoms) if a.symbol == 'C' and sum(
        toluene.atoms[j if k == i else k].symbol == 'H' for k, j, _ in connections(toluene) if i in (k, j)) == 3)
    drag(methyl)
    moved = {i for i in range(len(toluene.atoms))
             if window.molecule.atoms[i].position != pytest.approx(toluene.atoms[i].position, abs=1e-6)}
    assert methyl in moved and len(moved) == 4  # the carbon and its three hydrogens
    # «Вокруг связи»: the two middle carbons of butane selected; dragging an end carbon to the right turns its
    # side about the bond by TWIST_DEG_PER_PX per pixel, the other side stays, the bond lengths stay
    from modules.compass.chemistry import torsion

    butane = library.molecule(next(k for k in library.keys() if k.startswith('Бутан')))
    window.load_molecule(butane)
    carbons = [i for i, a in enumerate(butane.atoms) if a.symbol == 'C']
    nb = {i: {j if k == i else k for k, j, _ in connections(butane) if i in (k, j)} & set(carbons) for i in carbons}
    line = [next(i for i in carbons if len(nb[i]) == 1)]
    while len(line) < 4:
        line.append(next(j for j in nb[line[-1]] if j not in line))
    a, b, c, d = line
    window.move_kind_buttons['twist'].click()
    window.viewer.set_selection([b, c])
    before = torsion.dihedral(butane, a, b, c, d)
    drag(d, QPoint(60, 0))
    turned = (torsion.dihedral(window.molecule, a, b, c, d) - before + 180) % 360 - 180
    assert abs(turned) == pytest.approx(60 * window.viewer.TWIST_DEG_PER_PX, abs=0.5)
    assert window.molecule.atoms[a].position == pytest.approx(butane.atoms[a].position, abs=1e-6)
    for i, j, _ in connections(butane):
        assert dist(window.molecule.atoms[i].position, window.molecule.atoms[j].position) == pytest.approx(
            dist(butane.atoms[i].position, butane.atoms[j].position), abs=1e-6)


def test_bottom_geometry_edit_modes_and_undo(window, app):
    from modules.compass.chemistry.geometry_tools import measurement

    show_model(window, app)
    original = window.molecule
    window.viewer.set_selection([0, 1])
    field = window.measure_fields[3]
    assert not field.isReadOnly() and window.geometry_fragment.isChecked()
    window.geometry_atom.click()
    assert window.geometry_atom.isChecked() and not window.geometry_fragment.isChecked()
    window.geometry_atom.click()
    assert window.geometry_atom.isChecked()
    field.setText('1,25')
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert measurement([window.molecule.atoms[i].position for i in [0, 1]])[1] == pytest.approx(1.25)
    assert window.molecule.atoms[2] == original.atoms[2]
    window.undo_geometry()
    assert window.molecule == original
    assert field.isReadOnly()


def test_bottom_angle_entry(window, app):
    from modules.compass.chemistry.geometry_tools import measurement

    show_model(window, app)
    window.viewer.set_selection([1, 0, 2])
    window.geometry_fragment.click()
    field = window.measure_fields[3]
    field.setText('115°')
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert measurement([window.molecule.atoms[i].position for i in [1, 0, 2]])[1] == pytest.approx(115, abs=1e-6)


def test_click_on_the_empty_field_folds_the_drawer(window, app):
    # a click on the empty field of Compass folds the drawer of the result; ☰ fits the row of the tabs
    show_model(window, app)
    window.opening_tool.demo_optimization()
    app.processEvents()
    assert window.drawer.isVisible() and window.trajectory_button.isChecked()
    # as tall as «Молекула | Координаты» (not taller: the row keeps its height)
    assert window.view_tabs.height() - 4 <= window.trajectory_button.height() <= window.view_tabs.height()
    corner = QPoint(window.viewer.width() - 6, window.viewer.height() - 6)
    assert window.viewer.hit_test(corner) is None
    QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=corner)
    assert not window.trajectory_button.isChecked() and not window.browsing


def test_fill_hydrogens_button(window, app):
    show_model(window, app)
    window.new_molecule()
    window.element.setCurrentText('C')  # new_molecule: atom mode
    assert window.viewer.mode == 'atom'
    window.place_on_model((0, 0, 0), None)
    window.place_on_model((0, 0, 0), 0)  # C–C
    assert window.hydrogens_button.isVisible()
    window.hydrogens_button.click()
    window.iupac_button.click()  # the name on demand
    assert window.molecule.formula == 'C2H6' and window.molecule_info.text().startswith('этан')
    window.hydrogens_button.click()
    assert window.molecule.formula == 'C2H6'  # nothing more to add


def test_constraints_and_zmatrix(window, app):
    show_model(window, app)
    window.load_molecule(read_xyz(EXAMPLES['Вода · H₂O']))
    window.task.setCurrentIndex(window.task.findText('Оптимизация'))
    window.viewer.set_selection([0, 1])
    window.constraint_tool.toggle()
    assert window.constraints == [('B', (0, 1))] and window.viewer.constraints == [('B', (0, 1))]
    window.model_menu_tool.atom_menu(0)
    window.constraint_tool.toggle([0])
    window.input_tool.refresh_input()
    text = window.preview.toPlainText()
    assert '{ B 0 1 C }' in text and '{ C 0 C }' in text and 'Ограничений оптимизации: 2' in window.state_info.text()
    menu = window.constraint_tool.menu()
    assert any(a.text().strip().startswith('Длина O1–H2') for a in menu.actions())
    window.constraint_tool.toggle([1, 0])
    assert window.constraints == [('C', (0,))]  # the same bond, reversed
    window.structure_tabs.setCurrentIndex(1)
    window.coord_format.setCurrentText('Z-matrix')
    lines = window.coord_text.toPlainText().splitlines()
    assert lines[0].strip() == 'O' and len(lines) == 3
    window.coord_format.setCurrentIndex(0)
    window.structure_tabs.setCurrentIndex(0)
    window.load_molecule(read_xyz(EXAMPLES['Метан · CH₄']))
    assert window.constraints == []


def test_selection_tools(window, app):
    show_model(window, app)
    window.load_molecule(read_xyz(ETHANE_START))
    app.processEvents()
    v = window.viewer
    pts = [p for p, _ in v.projected()]
    xs = [p.x() for p in pts]
    ys = [p.y() for p in pts]
    QTest.mousePress(
        v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(int(min(xs)) - 20, int(min(ys)) - 20)
    )
    QTest.mouseMove(v, QPoint(int(max(xs)) + 20, int(max(ys)) + 20))
    QTest.mouseRelease(
        v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(int(max(xs)) + 20, int(max(ys)) + 20)
    )
    assert sorted(v.selected) == list(range(8))  # the band took every atom
    window.selection_tool.select_element('C')
    assert v.selected == [0, 1]
    window.selection_tool.invert_selection()
    assert sorted(v.selected) == list(range(2, 8))
    window.selection_tool.select_fragment(0)
    assert sorted(v.selected) == list(range(8))
    v.set_selection([0])
    window.selection_tool.copy_atoms()
    assert QApplication.clipboard().text().startswith('1\n')
    window.selection_tool.paste_atoms()
    assert len(window.molecule.atoms) == 9 and v.selected == [8]
    before = window.molecule.atoms[0].position
    v.set_selection([])
    window.selection_tool.mirror_atoms('x')
    assert window.molecule.atoms[0].x != before[0]
    window.undo_geometry()
    window.undo_geometry()
    assert len(window.molecule.atoms) == 8
    window.move_button.click()
    window.move_kind_buttons['selection'].click()
    assert v.move_target == 'selection'
    v.set_selection([2, 3])
    start = v.projected()[2][0].toPoint()
    old = [window.molecule.atoms[i].position for i in (0, 2, 3)]
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(v, start + QPoint(30, 0))
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=start + QPoint(30, 0))
    new = [window.molecule.atoms[i].position for i in (0, 2, 3)]
    assert new[0] == old[0] and new[1] != old[1] and new[2] != old[2]  # only the selection moved
    window.move_button.click()


def test_bottom_row_notice_symmetry_and_next(window, app):
    show_model(window, app)
    window.load_molecule(read_xyz(EXAMPLES['Вода · H₂O']))
    window.symmetry_button.click()  # the first press finds the group, the second symmetrises
    assert window.symmetry_button.isEnabled() and 'C2v' in window.symmetry_button.toolTip()
    assert window.symmetry_button.parent() is window.molecule_info.parent()  # next to the point group
    window.symmetry_button.click()
    a = window.molecule.atoms
    assert abs(a[0].x) < 1e-7 and abs(a[0].y) < 1e-7
    assert window.notice.text().startswith('Симметризовано до C2v') and window.statusBar().isHidden()
    # the message is a pill over the bottom of the model, not a line in the row under it
    assert window.notice.parentWidget() is window.viewer.parentWidget() and window.notice.isVisible()
    assert window.viewer.geometry().contains(window.notice.geometry())
    window.hide_notice()
    assert window.notice.isHidden() and not window.notice.text()
    assert window.next_button.width() > 100 and 'К параметрам расчёта' in window.next_button.text()
    # the colour of the other filled buttons in the theme of the program, whatever the palette says
    window.theme.setCurrentIndex(0)
    corner = window.next_button.grab().toImage().pixelColor(4, 17)
    assert (corner.red(), corner.green(), corner.blue()) == (0x2A, 0x62, 0xB8)
    window.next_button.dark = True  # the same blue in the dark theme (as the button of the language)
    corner = window.next_button.grab().toImage().pixelColor(4, 17)
    assert (corner.red(), corner.green(), corner.blue()) == (0x2A, 0x62, 0xB8)
    window.next_button.dark = False
    QApplication.sendEvent(window.next_button, QEvent(QEvent.Type.Leave))
    QTest.qWait(300)
    assert window.next_button.width() > 100 and 'К параметрам расчёта' in window.next_button.text()  # stays wide
    wide = window.next_button.width()
    window.next_button.full = 'К расчёту кристалла · длиннее'
    assert window.next_button.width() > wide
    window.next_button.full = 'К параметрам расчёта'
    window.next_button.click()
    assert window.stack.currentIndex() == 1
    window.navigate(0)


def test_bonds_by_distance_are_found_once_per_structure():
    from azimuth.core import read_xyz
    from modules.compass.chemistry import builder

    text = '3\nwater\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0'
    molecule = read_xyz(text)
    first = builder.connections(molecule)
    assert builder.connections(molecule) is first  # the same structure: kept
    other = read_xyz(text.replace('0.96', '2.96'))
    assert builder.connections(other) == ((0, 2, 1),)  # another structure: searched again
    assert builder.connections(molecule) is first


def test_delete_key_in_the_coordinates_table(window):
    # Delete or Backspace in the coordinates table removes the atoms of the selected rows;
    # one undoable step
    start = window.molecule
    assert len(start.atoms) == 3  # the water of the window
    for key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
        window.viewer.set_selection([])
        window.table.clearSelection()
        window.table.selectRow(2)
        window.table.setFocus()
        QTest.keyClick(window.table, key)
        assert len(window.molecule.atoms) == 2, key
        window.undo_geometry()
        assert window.molecule == start, key


def test_a_structure_too_large_for_the_table_of_coordinates(window, app, monkeypatch):
    # 0.336.0: above TABLE_ROWS atoms the table of coordinates stays empty and disabled; the structure is edited on the
    # model (table_molecule gives it); a small one fills the table again
    from azimuth.core import Atom, Molecule
    from modules.compass.actions.coordinate_actions import CoordinateTool

    monkeypatch.setattr(CoordinateTool, 'TABLE_ROWS', 5)
    atoms = tuple(Atom('O' if k % 3 == 0 else 'H', 3.1 * (k // 3) + (0.96 if k % 3 == 1 else -0.24 if k % 3 else 0),
                       0.93 if k % 3 == 2 else 0, 0) for k in range(9))
    window.load_molecule(Molecule('water', atoms))
    assert window.table.rowCount() == 0 and not window.table.isEnabled() and '9 атомов' in window.table.toolTip()
    assert window.coordinate_tool.table_molecule().atoms == atoms
    window.viewer.set_selection([0])
    window.remove_atom()
    assert len(window.molecule.atoms) == 8 and window.table.rowCount() == 0  # edited on the model
    window.load_molecule(Molecule('water', atoms[:3]))
    assert window.table.rowCount() == 3 and window.table.isEnabled() and window.table.toolTip() == ''
