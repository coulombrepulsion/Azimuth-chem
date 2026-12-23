"""Window tests — Files, documents and steps: opening, saving, tabs, trajectories, the drawer of Compass (split from
test_gui.py on 2026-11-08; the crystals — test_gui_crystal*.py)."""

import os
import sys

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_structure_tabs_are_separate(window):
    assert window.structure_tabs.count() == 2
    assert [window.structure_tabs.tabText(i) for i in range(2)] == ['Молекула', 'Координаты']
    assert window.viewer.parentWidget() != window.table.parentWidget()


def test_optimization_drawer_in_compass(window, app):
    # the steps of an optimization are browsed in Compass; the project is not touched until «Взять»
    show_model(window, app)
    original = window.molecule
    dirty = window.dirty
    undo = len(window.undo_history)
    window.opening_tool.demo_optimization()
    app.processEvents()  # opens in Compass
    assert window.stack.currentIndex() == 0 and window.trajectory_button.isChecked()
    drawer = window.drawer
    assert drawer.isVisible() and window.browsing and drawer.table.rowCount() == 5
    # it opens on the last cycle (the result), the start drawn faintly
    assert drawer.current == 4 and window.molecule.atoms[1].x == 0.7586 and window.viewer.ghost is not None
    drawer.select(0)
    assert window.molecule.atoms[1].x == 1.02 and window.viewer.ghost is None  # the first cycle: no ghost
    assert not window.edit_toggle.isEnabled() and not window.move_button.isEnabled()
    drawer.select(4)
    assert window.molecule.atoms[1].x == 0.7586 and window.table.item(1, 1).text() == '0.75860000'
    assert window.viewer.ghost is not None and 'RMSD' in drawer.detail.text()
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent

    window.eventFilter(window.viewer, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Up, Qt.KeyboardModifier.NoModifier))
    assert drawer.current == 3
    window.eventFilter(window.viewer, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Home, Qt.KeyboardModifier.NoModifier))
    assert drawer.current == 0
    point = drawer.plot.points()[1][1].toPoint()
    QTest.mouseClick(drawer.plot, Qt.MouseButton.LeftButton, pos=point)
    assert drawer.current == 1
    drawer.initial.setChecked(False)
    assert window.viewer.ghost is None
    # the result has its own tab, the water stays in tab 1; closing the drawer keeps the cycle
    # chosen (cycle 2 here) as the structure of the tab — one undoable change
    assert len(window.documents) == 2 and window.current_document == 1
    chosen = drawer.steps[1].geometry
    window.trajectory_button.click()
    assert not window.browsing and window.molecule.atoms == chosen.atoms and window.dirty
    assert window.edit_toggle.isEnabled() and len(window.undo_history) == 1
    window.undo_geometry()
    assert window.molecule.atoms[1].x == 0.7586
    window.redo_geometry()
    assert window.molecule.atoms == chosen.atoms
    window.viewer.rotate_view('y', 0.7)  # each tab keeps its own view of the model
    turned = window.viewer.yaw
    window.switch_document(0)
    assert window.molecule == original and window.dirty == dirty and len(window.undo_history) == undo
    assert not window.drawer.steps  # the steps belong to the other tab
    assert window.viewer.yaw != turned
    window.switch_document(1)
    assert len(drawer.steps) == 5 and not window.browsing  # the drawer was closed there
    assert window.viewer.yaw == turned
    window.trajectory_button.click()
    drawer.select(0)
    drawer.adopt.click()
    assert not window.browsing and not drawer.isVisible() and window.molecule.atoms[1].x == 1.02
    assert window.dirty and len(window.undo_history) == 2
    window.undo_geometry()
    assert window.molecule.atoms == chosen.atoms


def test_open_dispatches_by_file(window, app, tmp_path):
    show_model(window, app)
    window.confirm_replace = lambda: True
    xyz = tmp_path / 'm.xyz'
    xyz.write_text('1\nX\nNe 0 0 0\n', encoding='utf-8')
    log = tmp_path / 'run.log'
    log.write_text(
        (Path(__file__).parents[2] / 'examples' / 'optimization-demo.out').read_text(encoding='utf-8'), encoding='utf-8'
    )
    plain = tmp_path / 'job.txt'
    plain.write_text(log.read_text(encoding='utf-8'), encoding='utf-8')
    assert window.opening_tool.file_kind(xyz) == 'xyz' and window.opening_tool.file_kind(log) == 'output' and window.opening_tool.file_kind(plain) == 'output'
    window.opening_tool.open_path(str(xyz))
    assert [a.symbol for a in window.molecule.atoms] == ['Ne']
    window.opening_tool.open_path(str(log))
    assert window.stack.currentIndex() == 0 and window.browsing and window.drawer.table.rowCount() == 5
    window.trajectory_button.click()  # the result in its tab, the neon in the first one
    assert window.molecule.formula == 'H2O'
    # a tab is a project — the neon is a molecule of the project opened from its file, in a
    # document of its own (the bar of documents is hidden; the list of the project shows them)
    neon = next(k for k, d in enumerate(window.documents) if d.molecule is not None and
                [a.symbol for a in d.molecule.atoms] == ['Ne'])
    assert window.documents[neon].research_molecule_id
    window.switch_document(neon)
    assert [a.symbol for a in window.molecule.atoms] == ['Ne']


def test_open_other_formats_and_write_them(window, app, tmp_path):
    from modules.compass.chemistry import formats

    show_model(window, app)
    window.confirm_replace = lambda: True
    water = read_xyz(EXAMPLES['Вода · H₂O'])
    bonds = ((0, 1, 1), (0, 2, 1))
    for suffix, writer in (
        ('mol', formats.write_mol),
        ('sdf', formats.write_sdf),
        ('mol2', formats.write_mol2),
        ('pdb', formats.write_pdb),
    ):
        path = tmp_path / ('w.' + suffix)
        path.write_text(writer(water, bonds), encoding='utf-8')
        window.load_molecule(read_xyz('1\nX\nNe 0 0 0'))
        window.opening_tool.open_path(str(path))
        assert window.molecule.formula == 'H2O', suffix
    gjf = tmp_path / 'w.gjf'
    gjf.write_text('#p hf\n\nwater\n\n-1 2\nO 0 0 0\nH 0.96 0 0\n\n', encoding='utf-8')
    window.opening_tool.open_path(str(gjf))
    assert window.molecule.formula == 'HO' and window.charge.value() == -1 and window.spin.value() == 2
    frames = ''.join(f'3\nE {e}\nO 0 0 0\nH {x} 0 0.5\nH -{x} 0 0.5\n' for e, x in ((-76.0, 0.8), (-76.1, 0.76)))
    trj = tmp_path / 'opt_trj.xyz'
    trj.write_text(frames, encoding='utf-8')
    window.opening_tool.open_path(str(trj))
    assert window.browsing and window.drawer.table.rowCount() == 2
    window.trajectory_button.click()
    window.structure_tabs.setCurrentIndex(1)
    window.coord_format.setCurrentText('MOL')
    assert 'V2000' in window.coord_text.toPlainText() and not window.coord_units.isEnabled()
    window.coord_format.setCurrentIndex(0)
    window.structure_tabs.setCurrentIndex(0)
    window.opening_tool.load_smiles('CC(=O)O')
    window.iupac_button.click()  # the name on demand
    assert window.molecule.formula == 'C2H4O2' and window.molecule_info.text().startswith('этановая')


def test_cancelled_picture_dialog_writes_nothing(window, app, tmp_path, monkeypatch):
    # pictures go where the user chooses; Cancel saves nothing and reports no error
    from modules.compass.actions import pictures

    show_model(window, app)
    errors = []
    monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))
    monkeypatch.setattr(pictures, 'ask_picture_path', lambda *args: None)
    assert window.picture_tool.save_screenshot(1) is None and window.picture_tool.save_rotation_gif() is None
    assert errors == [] and list(tmp_path.iterdir()) == []


def test_picture_dialog_starts_in_the_last_folder_and_adds_the_suffix(app, tmp_path, monkeypatch):
    from azimuth import picture_folder

    # 0.309.0: the window of saving only when asked for («Спрашивать, куда сохранять»; else the folder of pictures)
    monkeypatch.setattr(picture_folder, 'ask_each_time', lambda: True)
    from azimuth import ui
    from azimuth.paths import ROOT

    class Preferences(dict):
        def value(self, key, default=None):
            return self.get(key, default)

        def setValue(self, key, value):
            self[key] = value

    asked = []

    class Dialog:
        @staticmethod
        def getSaveFileName(parent, title, start, pattern):
            asked.append((start, pattern))
            return str(tmp_path / 'sub' / 'turn'), pattern

    monkeypatch.setattr(ui, 'QFileDialog', Dialog)
    (tmp_path / 'sub').mkdir()
    prefs = Preferences(pictures_dir=str(tmp_path))
    assert ui.ask_picture_path(None, 'GIF', 'Azimuth-1', '.gif', prefs) == tmp_path / 'sub' / 'turn.gif'
    assert asked == [(str(tmp_path / 'Azimuth-1.gif'), 'GIF (*.gif)')]
    assert prefs['pictures_dir'] == str(tmp_path / 'sub')  # remembered for the next picture
    assert ui.pictures_folder(Preferences(pictures_dir=str(tmp_path / 'missing'))) != ROOT  # never the program folder


def test_trajectory_reload_clears_previous_steps(window):
    # the steps stay in their tab of Compass; a result without steps gets its own tab too, and
    # Spectrum shows the result of the tab chosen
    window.opening_tool.demo_optimization()
    tabs, steps_tab = len(window.documents), window.current_document
    window.display_output('ORCA\nFINAL SINGLE POINT ENERGY -12', 'single.out')
    assert len(window.documents) == tabs + 1 and not window.drawer.steps
    assert window.use_geometry.isEnabled() is False
    assert window.result_tabs.currentIndex() == 0 and window.output.energies == (-12.0,)
    window.switch_document(steps_tab)
    assert len(window.drawer.steps) == 5 and window.output.steps


def test_trajectory_missing_geometry_disables_adoption(window, app):
    show_model(window, app)
    window.display_output(
        'ORCA\nGEOMETRY OPTIMIZATION CYCLE 1\nFINAL SINGLE POINT ENERGY -12', 'partial.out', show=False
    )
    window.trajectory_button.click()
    assert window.drawer.table.rowCount() == 1 and not window.drawer.adopt.isEnabled()
    window.trajectory_button.click()


def test_scan_points_in_the_compass_drawer(window, tmp_path):
    # a relaxed scan gives its 12 points (value of the dihedral, energy from the lowest);
    # an IRC path takes its geometries from <name>_IRC_Full_trj.xyz next to the output
    data = Path(__file__).parents[1] / 'data' / 'orca_cclib'
    window.display_output((data / 'dvb_scan_relaxed_orca6.0.out').read_text(encoding='utf-8'), 'scan.out', False)
    drawer = window.drawer
    assert drawer.scan.kind == 'relaxed' and drawer.table.rowCount() == 12 and drawer.table.columnCount() == 3
    assert drawer.table.horizontalHeaderItem(1).text() == 'φ(10–9–4–3), °'
    assert drawer.table.item(11, 2).text() in ('+0.00', '-0.00') and drawer.table.item(1, 1).text() == '32.727'
    window.trajectory_tool.set_trajectory_open(True)
    drawer.select(3)
    assert window.molecule.atoms == drawer.steps[3].geometry.atoms
    assert 'φ(10–9–4–3) = 98.182 °' in drawer.detail.text()
    window.trajectory_tool.set_trajectory_open(False)
    rows = [
        '   1    -76.401000   -12.550000    0.004829  0.001679',
        '   2    -76.390000    -5.647500    0.003100  0.001000',
        '   3    -76.381000     0.000000    0.000149  0.000056 <= TS',
        '   4    -76.392000    -6.902600    0.002900  0.000900',
        '   5    -76.405000   -15.060000    0.004500  0.001500',
    ]
    irc = 'Program Version 6.0.0 (ORCA, synthetic summary)\nIRC PATH SUMMARY\n-----\n\nAll gradients are in Eh/Bohr.\n\nStep  E(Eh)  dE(kcal/mol)  max(|G|)  RMS(G)\n'
    out = tmp_path / 'ts.out'
    out.write_text(irc + '\n'.join(rows) + '\n\nTimings\n', encoding='utf-8')
    frames = ''.join(f'3\nE -76.4\nO 0 0 {0.01 * k}\nH 0.96 0 0\nH -0.24 0.93 0\n' for k in range(5))
    (tmp_path / 'ts_IRC_Full_trj.xyz').write_text(frames, encoding='utf-8')
    window.open_output_path(str(out), show=False)
    assert drawer.scan.kind == 'irc' and drawer.table.item(2, 0).text() == '3 · TS'
    assert all(s.geometry is not None for s in drawer.steps)


def test_overlay_of_another_structure_with_shuffled_atoms(window, tmp_path, monkeypatch):
    # a structure file with the atoms in another order and turned is paired with the model,
    # drawn over it and can give its numbering to the model (undoable)
    import math

    from PySide6.QtWidgets import QFileDialog

    from modules.compass.chemistry import library
    from modules.compass.chemistry.overlay import superimpose
    from azimuth.core import Atom, Molecule

    key = next(k for k in library.keys() if k.startswith('Этанол'))
    model = library.molecule(key)
    window.load_molecule(model)
    order = list(range(len(model.atoms)))[::-1]
    c, s = math.cos(0.7), math.sin(0.7)
    atoms = [model.atoms[j] for j in order]
    turned = Molecule('', tuple(Atom(a.symbol, c * a.x - s * a.y + 3, s * a.x + c * a.y, a.z - 1) for a in atoms))
    path = tmp_path / 'other.xyz'
    path.write_text(turned.xyz(), encoding='utf-8')
    assert window.overlay_tool.compare_path(str(path))
    result = window.compare_result
    assert result.rmsd < 1e-6 and not result.same_order and list(result.order) == order
    ghost, caption = window.viewer.compare_source(window.molecule)
    assert ghost is not None and len(ghost.atoms) == len(model.atoms)
    assert caption[0].startswith('Сравнение с other.xyz') and 'RMSD 0.000 Å' in caption[1]
    window.viewer.grab()  # draws the overlay and the caption
    window.overlay_tool.fill_compare_menu(window.compare_menu)
    enabled = {a.text() for a in window.compare_menu.actions() if a.isEnabled()}
    assert 'Перенумеровать модель как в файле' in enabled
    window.overlay_tool.renumber_as_compared()
    assert [a.symbol for a in window.molecule.atoms] == [a.symbol for a in turned.atoms]
    assert superimpose(window.molecule, turned).same_order  # now numbered as the file
    window.undo_geometry()
    assert [a.symbol for a in window.molecule.atoms] == [a.symbol for a in model.atoms]
    saved = tmp_path / 'renumbered.xyz'
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a, **k: (str(saved), ''))
    window.overlay_tool.save_compared_renumbered()
    assert [ln.split()[0] for ln in saved.read_text(encoding='utf-8').splitlines()[2:]] == [
        a.symbol for a in model.atoms
    ]
    window.overlay_tool.clear_compare()
    assert window.viewer.compare_source(window.molecule) == (None, [])
    other = tmp_path / 'water.xyz'
    other.write_text('3\n\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\n', encoding='utf-8')
    assert not window.overlay_tool.compare_path(str(other))  # another composition: refused with a message
    assert 'Состав' in window.compare_error


def test_user_fragment_saved_placed_exported_and_deleted(window, tmp_path):
    # the methyl of toluene saved as «Мои фрагменты», put on a hydrogen of benzene, exported,
    # deleted and imported back; the user's real settings are restored afterwards
    from modules.compass.chemistry import builder, library, user_fragments
    from modules.compass.actions.fragment_actions import SETTINGS_KEY
    from modules.compass.chemistry.builder import connections

    saved = window.preferences.value(SETTINGS_KEY, '')
    window.preferences.setValue(SETTINGS_KEY, '')
    previous = dict(user_fragments.USER)
    window.fragment_tool._store_fragments({})
    try:
        toluene = library.molecule(next(k for k in library.keys() if k.startswith('Метилбензол')))
        window.load_molecule(toluene)
        bonds = connections(toluene)
        c = next(
            i
            for i, a in enumerate(toluene.atoms)
            if a.symbol == 'C' and sum(1 for k, j, _ in bonds if i in (k, j) and 'H' == toluene.atoms[j if k == i else k].symbol) == 3
        )
        group = [c] + [j if k == c else k for k, j, _ in bonds if c in (k, j) and toluene.atoms[j if k == c else k].symbol == 'H']
        window.viewer.set_selection(group)
        key = window.fragment_tool.save_selection_as_fragment('Тест-метил')
        assert key == 'Тест-метил' and key in user_fragments.USER and key in builder.FRAGMENT_GROUPS[user_fragments.USER_GROUP]
        assert key in [window.fragment.itemText(i) for i in range(window.fragment.count())]
        assert user_fragments.parse(window.preferences.value(SETTINGS_KEY))[key][0][0][0] == 'C'
        menu = window.model_menu_tool.fragment_menu()
        titles = [a.text() for a in menu.actions()]
        assert 'Мои фрагменты' in titles and 'Удалить мой фрагмент' in titles
        benzene = library.molecule(next(k for k in library.keys() if k.startswith('Бензол')))
        window.load_molecule(benzene)
        window.fragment_tool.choose_user_fragment(key)
        assert window.viewer.mode == 'fragment'
        h = next(i for i, a in enumerate(benzene.atoms) if a.symbol == 'H')
        window.place_on_model(benzene.atoms[h].position, h)
        assert window.molecule.formula == 'C7H8'  # toluene
        out = tmp_path / 'fragments.json'
        window.fragment_tool.export_user_fragments(str(out))
        assert window.fragment_tool.delete_user_fragment(key, ask=False)
        assert key not in builder.FRAGMENTS and key not in [window.fragment.itemText(i) for i in range(window.fragment.count())]
        assert window.fragment_tool.import_user_fragments(str(out)) == 1 and key in user_fragments.USER
        assert window.fragment_tool.import_user_fragments(str(out)) == 1 and 'Тест-метил (2)' in user_fragments.USER
    finally:
        window.fragment_tool._store_fragments(previous)
        window.preferences.setValue(SETTINGS_KEY, saved)


def test_open_example_routes_files(window):
    # «Файл → Открыть пример…»: a result with steps goes to the Compass drawer, spectra to
    # Spectrum, a CIF to the «Кристалл» window, the fragments file to «Мои фрагменты»
    from modules.compass.chemistry import user_fragments
    from modules.compass.actions.fragment_actions import SETTINGS_KEY
    from azimuth.paths import ROOT

    examples = ROOT / 'examples'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / '2-optimization' / 'divinylbenzene_opt_psi4.out'))
    assert window.stack.currentIndex() == 0 and len(window.drawer.steps) > 1
    window.trajectory_tool.set_trajectory_open(False)
    window.opening_tool.open_example_path(str(examples / '5-uv-vis-nmr' / 'divinylbenzene_tddft_orca6.out'))
    assert window.stack.currentIndex() == 2 and window.output.absorption
    window.opening_tool.open_example_path(str(examples / '10-crystals' / 'CsCl.cif'))
    assert window.crystal is not None and not window.crystal_window.isVisible()  # built, no window
    window.crystal_window.reject()
    saved = window.preferences.value(SETTINGS_KEY, '')
    previous = dict(user_fragments.USER)
    try:
        window.fragment_tool._store_fragments({})
        assert window.opening_tool.open_example_path(str(examples / '11-fragments' / 'example_fragments.json')) == 3
    finally:
        window.fragment_tool._store_fragments(previous)
        window.preferences.setValue(SETTINGS_KEY, saved)


def test_broken_optimization_steps_go_to_compass(window, app, tmp_path):
    # the user — «При завершении расчета с ошибкой нельзя перейти в Компас чтоб взять последнюю геометрию… приходится
    # открывать этот out через компас». An ORCA optimization that broke off after three cycles: its steps go to the tab
    # of the calculation, the last geometry is the structure there, the window offers «Перейти в Компас», which opens
    # them
    from types import SimpleNamespace

    lines = (Path(__file__).parents[2] / 'examples' / 'optimization-demo.out').read_text(encoding='utf-8').splitlines()
    out = tmp_path / 'broken.out'
    out.write_text('\n'.join(lines[:34]) + '\n\nORCA finished by error termination in SCF gradient\n', encoding='utf-8')
    asked = []
    place = SimpleNamespace(show_results=lambda compass=False, spectrum=False: asked.append((compass, spectrum)))
    show_model(window, app)
    window.dirty = False
    try:
        assert window.run_tool.open_broken_result(SimpleNamespace(spec=SimpleNamespace(output=out)), place)
        assert asked == [(True, False)] and len(window.output.steps) == 3
        last = window.output.steps[-1].geometry
        shown = window.coordinate_tool.table_molecule().atoms
        assert len(shown) == 3 and all(abs(p - q) < 1e-6 for a, b in zip(shown, last.atoms)
                                       for p, q in zip(a.position, b.position))
        assert window.run_tool.go_to_result('compass') == 'compass'
        assert window.stack.currentIndex() == 0 and window.trajectory_button.isChecked()
        assert window.drawer.page() == 'steps' and window.drawer.table.rowCount() == 3
        # an output without steps (or none at all) — nothing is opened and nothing is said
        empty = tmp_path / 'empty.out'
        empty.write_text('ORCA finished by error termination in SCF\n', encoding='utf-8')
        assert not window.run_tool.open_broken_result(SimpleNamespace(spec=SimpleNamespace(output=empty)), place)
        assert not window.run_tool.open_broken_result(SimpleNamespace(spec=SimpleNamespace(output=tmp_path / 'none.out')), place)
        assert asked == [(True, False)]
    finally:
        window.trajectory_tool.set_trajectory_open(False)
        for d in window.all_documents():
            d.dirty = False
        window.dirty = False


def test_standard_views_zmatrix_editor_and_documents(window, app, tmp_path):
    # views along an axis, a bond and onto a plane; the Z-matrix editor (live, undoable, cancel,
    # a wrong number); the picture as SVG and PDF; a CIF dropped on the window; a (111) slab and its CIF
    from math import dist

    from modules.compass.chemistry import crystal as cr

    show_model(window, app)
    window.dirty = False
    viewer = window.viewer
    mol = window.molecule
    assert window.view_tool.standard_view('z') and viewer.to_view((0, 0, 1))[2] == pytest.approx(1.0)
    assert window.view_tool.standard_view('x') and viewer.to_view((1, 0, 0))[2] == pytest.approx(1.0)
    viewer.set_selection([0, 1])
    assert window.view_tool.standard_view('bond')
    d = [mol.atoms[1].position[k] - mol.atoms[0].position[k] for k in range(3)]
    x, y, _ = viewer.to_view(d)
    assert abs(x) < 1e-9 and abs(y) < 1e-9  # the bond points at the viewer
    viewer.set_selection([0, 1, 2])
    assert window.view_tool.standard_view('plane')
    depths = [viewer.to_view(a.position)[2] for a in mol.atoms[:3]]
    assert max(depths) - min(depths) < 1e-9  # the three atoms lie in the plane of the screen
    viewer.set_selection([])
    assert not window.view_tool.standard_view('bond')

    start = window.coordinate_tool.table_molecule()
    w = window.view_tool.open_zmatrix_editor()
    assert w is not None and w.table.rowCount() == len(start.atoms)
    w.table.item(1, 2).setText('1.200000')  # the second atom: its distance to the first
    shown = window.molecule
    a, b = w.rows()[1][1], 1
    assert dist(shown.atoms[b].position, shown.atoms[a].position) == pytest.approx(1.2, abs=1e-6)
    centre = lambda m: [sum(at.position[k] for at in m.atoms) / len(m.atoms) for k in range(3)]  # noqa: E731
    assert dist(centre(shown), centre(start)) < 0.5  # put back in its place, not at the origin
    w.table.item(1, 2).setText('abc')
    assert not w.message.isHidden() and window.molecule is shown
    w.table.item(1, 2).setText('1.200000')
    # the Z-matrix of the table to a file,
    # the window open; read back it is the same structure
    from PySide6.QtWidgets import QPushButton

    from modules.compass.chemistry import zmatrix

    assert any(b.text() == 'Сохранить…' for b in w.findChildren(QPushButton))
    saved = w.save(tmp_path / 'water.zmat')
    assert saved and w.isVisible() and (tmp_path / 'water.zmat').read_text(encoding='utf-8') == zmatrix.text(w.rows())
    rows = zmatrix.parse((tmp_path / 'water.zmat').read_text(encoding='utf-8').splitlines())
    assert len(rows) == len(start.atoms) and rows[1][2] == pytest.approx(1.2)
    w.commit()
    assert dist(window.molecule.atoms[1].position, window.molecule.atoms[a].position) == pytest.approx(1.2, abs=1e-6)
    window.undo_geometry()
    assert window.molecule.atoms == start.atoms
    w = window.view_tool.open_zmatrix_editor()
    w.table.item(1, 2).setText('2.000000')
    w.cancel()
    assert window.molecule.atoms == start.atoms

    svg = window.view_tool.save_document('.svg', tmp_path / 'model.svg')
    text = svg.read_text(encoding='utf-8')
    assert text.lstrip().startswith('<?xml') and '<image' not in text and 'radialGradient' in text  # all vectors (0.308.0)
    image = window.view_tool.save_document('.svg', tmp_path / 'model_image.svg', vector=False)
    assert '<image' in image.read_text(encoding='utf-8')  # «Модель картинкой»: the model as an image, the rest vector
    pdf = window.view_tool.save_document('.pdf', tmp_path / 'model.pdf')
    assert pdf.read_bytes()[:5] == b'%PDF-' and pdf.stat().st_size > 2000

    nacl = Path(__file__).parents[2] / 'examples' / '10-crystals' / 'NaCl_rock_salt.cif'
    window.dirty = False
    assert window.view_tool.drop_paths([str(nacl), str(tmp_path / 'missing.xyz')]) == str(nacl)
    assert window.crystal_window is not None and window.crystal is not None  # built at once
    window.crystal_window.miller[0].setValue(1)
    window.crystal_window.miller[1].setValue(1)
    window.crystal_window.miller[2].setValue(1)
    window.crystal_window.layers.setValue(2)
    for spin in window.crystal_window.plane:
        spin.setValue(1)
    window.crystal_window.build_surface()
    assert len(window.molecule.atoms) == 16 and len(viewer.cell_lines) == 12
    saved = window.crystal_tool.save_crystal_cif(tmp_path / 'slab.cif')
    assert len(cr.unit_cell(cr.parse_cif(Path(saved).read_text(encoding='utf-8')))) == 16
    window.crystal_tool.clear_crystal()


def test_document_tabs_keep_results(window, app, monkeypatch):
    # a result opens in a new tab and the molecule stays in its own; an empty tab takes the result
    # itself; the result of a job goes back to the tab it was started from; the drawer closed shows the last
    # geometry; a tab with unsaved changes asks before it closes; the program starts with an empty Compass
    from azimuth.paths import ROOT

    show_model(window, app)
    water = window.molecule
    demo = str(ROOT / 'examples' / 'optimization-demo.out')
    window.opening_tool.open_path(demo)
    assert len(window.documents) == 2 and window.current_document == 1 and window.browsing
    window.trajectory_tool.set_trajectory_open(False)
    assert window.molecule.atoms[1].x == 0.7586 and 'optimization-demo.out' in window.document_title(1)
    window.navigate(1)
    window.navigate(0)  # going to Sextant and back keeps the result
    assert window.current_document == 1 and len(window.drawer.steps) == 5 and window.molecule.atoms[1].x == 0.7586
    window.switch_document(0)
    assert window.molecule == water and not window.drawer.steps
    window.new_document()
    assert len(window.documents) == 3 and not window.molecule.atoms
    window.opening_tool.open_path(demo)  # the shown tab is empty: the result goes there
    assert len(window.documents) == 3 and window.current_document == 2 and len(window.drawer.steps) == 5
    window.trajectory_tool.set_trajectory_open(False)
    window.result_target = window.documents[0]  # as Sextant does for the tab a job was started from
    window.opening_tool.open_path(demo)
    assert window.current_document == 0 and len(window.documents) == 3
    window.trajectory_tool.set_trajectory_open(False)
    assert window.molecule.atoms[1].x == 0.7586 and window.dirty  # one undoable change in that tab
    window.undo_geometry()
    assert window.molecule == water
    from PySide6.QtWidgets import QMessageBox

    asked = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: asked.append(a[1]) or QMessageBox.StandardButton.No)
    window.dirty = True
    assert window.close_document(0) is False and asked and len(window.documents) == 3
    window.dirty = False
    assert window.close_document(0) and len(window.documents) == 2
    for _ in range(2):
        window.close_document(0)
    assert len(window.documents) == 1 and not window.molecule.atoms  # the last tab: an empty one
    fresh = Studio()
    try:
        assert not fresh.molecule.atoms and len(fresh.documents) == 1
    finally:
        fresh.dirty = False
        fresh.close()


def test_tabs_stand_on_the_edge_of_the_field(window, app):
    # the row of tabs right on the top edge of the field, starting after its rounded corner
    window.show()
    app.processEvents()
    row, field = window.document_row, window.structure_tabs
    assert row.parentWidget() is field.parentWidget()
    assert row.geometry().bottom() + 1 == field.geometry().top()
    assert row.layout().contentsMargins().left() >= 10  # the radius of the field's corner


def test_trajectories_of_gromacs_and_lammps(window, app, tmp_path, monkeypatch):
    # a .gro of two frames and a LAMMPS dump of two steps open in the steps drawer, their note said; a dump named
    # .dump is told by its ITEM lines; «RDF и MSD траектории…» finds the O–H bond of the water at 1 Å, and MSD of two
    # frames is too short for a diffusion coefficient
    from tests.compass.test_formats_md import DUMP, GRO

    notes = []
    monkeypatch.setattr(window, 'notify', lambda text, ms=0: notes.append(text))
    window.confirm_replace = lambda: True
    gro, dump = tmp_path / 'water.gro', tmp_path / 'run.dump'
    gro.write_text(GRO, encoding='utf-8')
    dump.write_text(DUMP, encoding='utf-8')
    assert window.opening_tool.file_kind(str(gro)) == 'gro' and window.opening_tool.file_kind(str(dump)) == 'lammps'
    for path, said in ((gro, 'GROMACS: 2 кадров'), (dump, 'LAMMPS: 2 кадров')):
        window.opening_tool.open_path(str(path))
        assert window.browsing and window.drawer.table.rowCount() == 2 and window.drawer.page() == 'steps'
        assert any(said in text for text in notes)
        shown = window.calculation_tool.md_analysis()
        assert shown is not None and shown.a.findText('O') >= 0
        shown.a.setCurrentText('O')
        shown.b.setCurrentText('H')
        peak, _ = shown.show_rdf()
        assert 0.9 < peak < 1.1 and shown.plot.series  # the O–H bond of the water
        assert shown.save(str(tmp_path / 'rdf.csv')) and (tmp_path / 'rdf.csv').read_text().startswith('r, Å')
        assert shown.show_msd() is None and 'мало кадров' in shown.note.text()  # two frames: one lag
        shown.close()
        window.trajectory_tool.set_trajectory_open(False)


def test_xtc_of_gromacs_in_the_steps_drawer(window, app, tmp_path, monkeypatch):
    # 0.315.0: the XTC of a real MD of GROMACS 2026.3 (216 SPC waters, tests/data/gromacs) with its .gro beside opens in
    # the steps drawer; RDF O–O of liquid water peaks at 2.7–2.9 Å (the first shell)
    import shutil

    data = Path(__file__).resolve().parents[1] / 'data' / 'gromacs'
    for name in ('md.xtc', 'md.gro'):
        shutil.copy(data / name, tmp_path / name)
    notes = []
    monkeypatch.setattr(window, 'notify', lambda text, ms=0: notes.append(text))
    window.confirm_replace = lambda: True
    assert window.opening_tool.file_kind(str(tmp_path / 'md.xtc')) == 'xtc'
    assert window.opening_tool.file_kind(str(tmp_path / 'md.trr')) == 'trr'
    window.opening_tool.open_path(str(tmp_path / 'md.xtc'))
    assert window.browsing and window.drawer.table.rowCount() == 6 and window.drawer.page() == 'steps'
    assert any('XTC: 6 кадров, 648 атомов' in text for text in notes)
    shown = window.calculation_tool.md_analysis()
    shown.a.setCurrentText('O')
    shown.b.setCurrentText('O')
    peak, _ = shown.show_rdf()
    assert 2.6 < peak < 3.0
    shown.close()
    window.trajectory_tool.set_trajectory_open(False)


def test_sdf_tabs_pdb_frames_and_line_formats(window, app, tmp_path, monkeypatch):
    # an SDF file with several molecules (listed on «Структуры» of the drawer); a PDB file with
    # several MODEL frames opens in the steps drawer; the coordinates tab shows SMILES and InChI (from PubChem)
    import time

    from modules.compass.chemistry import formats, pubchem

    show_model(window, app)
    window.confirm_replace = lambda: True
    water = read_xyz(EXAMPLES['Вода · H₂O'])
    methane = read_xyz(EXAMPLES['Метан · CH₄'])
    sdf = tmp_path / 'set.sdf'
    sdf.write_text(formats.write_sdf(water, ((0, 1, 1), (0, 2, 1))) + formats.write_sdf(methane, ())
                   + formats.write_sdf(read_xyz('1\nneon\nNe 0 0 0\n'), ()), encoding='utf-8')
    try:
        # a set opens as a project — its list instead of «Структуры» of the drawer
        window.opening_tool.open_path(str(sdf))
        assert window.project_molecules.count() == 3 and window.molecule.formula == 'H2O'
        window.project_molecules.setCurrentRow(1)
        assert window.molecule.formula == 'CH4'
        # the input files of the whole set, with the settings of Sextant (one file per structure)
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        out = tmp_path / 'set-inputs'
        out.mkdir()
        written = window.input_tool.export_set_inputs(str(out))
        assert len(written) == 3 and all(p.suffix == '.inp' for p in written)
        assert any('* xyz 0 1' in p.read_text() and 'Ne ' in p.read_text() for p in written)
        window.project_molecules.setCurrentRow(0)
        assert window.molecule.formula == 'H2O'
        first = window.current_document
        pdb = tmp_path / 'md.pdb'
        frames = ''.join(
            f'MODEL {k}\n' + ''.join(line + '\n' for line in formats.write_pdb(
                read_xyz(f'3\nw\nO 0 0 0\nH {x} 0 0\nH -0.24 0.93 0\n'), ((0, 1, 1), (0, 2, 1))).splitlines()
                if line.startswith('HETATM')) + 'ENDMDL\n' for k, x in ((1, 0.95), (2, 0.97)))
        pdb.write_text(frames + 'END\n', encoding='utf-8')
        window.opening_tool.open_path(str(pdb))
        assert window.browsing and window.drawer.table.rowCount() == 2 and window.drawer.page() == 'steps'
        window.trajectory_tool.set_trajectory_open(False)
        window.switch_document(first)
        window.structure_tabs.setCurrentIndex(1)
        window.coord_format.setCurrentText('SMILES')
        assert window.coord_text.toPlainText() == 'O' and not window.coord_units.isEnabled()
        monkeypatch.setattr(pubchem, 'lookup_inchi', lambda smiles, **kw: ('InChI=1S/H2O/h1H2', 'XLYOFNOQVPJJNP-UHFFFAOYSA-N'))
        window.coord_format.setCurrentText('InChI')
        end = time.monotonic() + 5
        while not window.coord_text.toPlainText().startswith('InChI=') and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.02)
        assert window.coord_text.toPlainText() == 'InChI=1S/H2O/h1H2\nXLYOFNOQVPJJNP-UHFFFAOYSA-N'
        window.coord_format.setCurrentIndex(0)
        window.structure_tabs.setCurrentIndex(0)
    finally:
        for d in window.all_documents():
            d.dirty = False
        window.dirty = False


def test_own_atom_labels(window, app, monkeypatch):
    # «Своя подпись» — the selected atoms get the label written («#» — their number in the selection),
    # without a selection the own labels are hidden and shown again; the labels follow the atoms through edits
    # (an atom added or deleted elsewhere, a moved geometry), live in the tab and in the project
    from PySide6.QtWidgets import QInputDialog

    from azimuth.core import project_labels, project_text

    show_model(window, app)
    window.confirm_replace = lambda: True
    water = read_xyz(EXAMPLES['Вода · H₂O'])
    try:
        window.viewer.custom_labels = {}
        window.load_molecule(water)
        assert not window.custom_label_button.isHidden()
        assert not window.custom_label_button.isChecked()  # 0.374.1: no own labels — not lit (it always was)
        window.viewer.set_selection([1, 2])
        monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('H#', True)))
        assert window.edit_custom_labels() == {1: 'H1', 2: 'H2'}
        assert window.custom_label_button.isChecked()  # labels shown — lit
        window.viewer.grab()  # painted beside the atoms
        window.viewer.set_selection([])
        assert window.edit_custom_labels() is False and not window.custom_label_button.isChecked()
        assert window.edit_custom_labels() is True
        moved = Molecule(water.title, tuple(Atom(a.symbol, a.x + 0.1, a.y, a.z) for a in water.atoms))
        window.load_molecule(moved)
        assert window.viewer.custom_labels == {1: 'H1', 2: 'H2'}  # the same atoms, moved
        fewer = Molecule(water.title, moved.atoms[1:])  # the oxygen deleted: the hydrogens are atoms 0 and 1
        window.load_molecule(fewer)
        assert window.viewer.custom_labels == {0: 'H1', 1: 'H2'}
        text = project_text(window.coordinate_tool.table_molecule(), window.calculation(), (), window.viewer.custom_labels)
        assert project_labels(text) == {0: 'H1', 1: 'H2'}
        first = window.current_document
        window.new_document()
        assert window.viewer.custom_labels == {} and not window.custom_label_button.isChecked()
        window.switch_document(first)
        assert window.viewer.custom_labels == {0: 'H1', 1: 'H2'} and window.custom_label_button.isChecked()
        window.close_document(first + 1)
        window.viewer.set_selection([0])
        monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('', True)))
        assert window.edit_custom_labels() == {1: 'H2'}  # empty — removed
    finally:
        window.viewer.custom_labels = {}
        for d in window.all_documents():
            d.dirty = False
        window.dirty = False


def test_a_database_without_names_is_named_by_formula(window, tmp_path):
    # the records of an SDF without a name of their own get the formula (with the hydrogens added), the same
    # formula again « · 2»; a named record keeps its name
    from modules.compass.chemistry import formats

    water = read_xyz(EXAMPLES['Вода · H₂O'])
    bonds = [(0, 1, 1), (0, 2, 1)]
    text = formats.write_sdf(replace(water, title=''), bonds) * 2 + formats.write_sdf(replace(water, title='Вода'), bonds)
    path = tmp_path / 'base.sdf'
    path.write_text(text, encoding='utf-8')
    window.dirty = False
    assert window.opening_tool.open_paths_as_set([str(path)]) == 3
    assert [name for _, name in window.batch_tool.structure_rows()] == ['H₂O', 'H₂O · 2', 'Вода']
    assert window.own_molecule().title == 'H₂O'  # the structure of the tab (the panel shows the first one meanwhile)
    window.trajectory_tool.set_trajectory_open(False)
    window.dirty = False


def test_files_without_hydrogens_get_them_when_opened(window, tmp_path, monkeypatch):
    # a file of the heavy atoms only (a database) gets its hydrogens by the valences as an edit of its own
    # (Ctrl+Z gives the file back); a file with hydrogens is not touched; «Файл → Достраивать водороды у файлов без H»
    # turns it off; the structures of an SDF set get them too
    monkeypatch.setattr(window, 'confirm_replace', lambda: True)
    asked = []  # the flat (2D) skeleton — Quill offers 3D; «Не сейчас» here
    monkeypatch.setattr(window.opening_tool, 'offer_3d', lambda flat, total: asked.append((flat, total)) or 0)
    saved = window.preferences.value(window.HYDROGENS_ON_OPEN)
    skeleton = tmp_path / 'ethanol.xyz'
    skeleton.write_text('3\nethanol\nC 0 0 0\nC 1.52 0 0\nO 2.0 1.35 0\n', encoding='utf-8')
    water = tmp_path / 'water.xyz'
    water.write_text('3\nwater\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\n', encoding='utf-8')
    try:
        assert window.hydrogens_open_action.isChecked()  # on by default
        window.opening_tool.open_path(str(skeleton))
        assert window.coordinate_tool.table_molecule().formula == 'C2H6O' and asked == [(1, 1)]
        window.undo_geometry()
        assert window.coordinate_tool.table_molecule().formula == 'C2O'  # the file as it was
        window.opening_tool.open_path(str(water))
        assert window.coordinate_tool.table_molecule().formula == 'H2O'
        window.hydrogens_open_action.setChecked(False)
        assert not window.opening_tool.hydrogens_on_open()
        window.opening_tool.open_path(str(skeleton))
        assert window.coordinate_tool.table_molecule().formula == 'C2O'
        window.hydrogens_open_action.setChecked(True)
        sdf = tmp_path / 'set.sdf'
        record = ('{name}\n  test\n\n  2  1  0  0  0  0  0  0  0  0999 V2000\n'
                  '    0.0000    0.0000    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0\n'
                  '    1.4300    0.0000    0.0000 O   0  0  0  0  0  0  0  0  0  0  0  0\n'
                  '  1  2  1  0\nM  END\n$$$$\n')
        sdf.write_text(record.format(name='methanol') + record.format(name='again'), encoding='utf-8')
        window.opening_tool.open_path(str(sdf))
        assert [m.formula for m, _ in window.batch_tool.structure_rows()] == ['CH4O', 'CH4O']
        assert window.coordinate_tool.table_molecule().formula == 'CH4O'
    finally:
        if saved is None:
            window.preferences.remove(window.HYDROGENS_ON_OPEN)
        else:
            window.preferences.setValue(window.HYDROGENS_ON_OPEN, saved)


def test_steps_in_one_orientation(window):
    # «Шаги оптимизации и скана — в одной ориентации» (Chemcraft: Set common orientation for all geometries):
    # a step turned by 90° about z is shown (and taken) in the orientation of the start; lengths are kept
    from math import dist

    from azimuth import defaults
    from azimuth.core import Atom, Molecule

    start = Molecule('', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)), None)
    turned = Molecule('', tuple(Atom(a.symbol, -a.position[1], a.position[0], a.position[2]) for a in start.atoms),
                      None)
    window.trajectory_initial = start
    try:
        assert window.trajectory_tool.oriented_step(turned) is turned  # off: as in the output
        defaults.put('common_orientation', True)
        shown = window.trajectory_tool.oriented_step(turned)
        assert max(dist(a.position, b.position) for a, b in zip(shown.atoms, start.atoms)) < 1e-9
        assert abs(dist(shown.atoms[0].position, shown.atoms[2].position)
                   - dist(turned.atoms[0].position, turned.atoms[2].position)) < 1e-12
        other = Molecule('', start.atoms[:2], None)
        assert window.trajectory_tool.oriented_step(other) is other  # other atoms: nothing to turn onto
    finally:
        defaults.reset()
        window.trajectory_initial = None


def test_a_field_is_not_shown_on_another_document(window, app, monkeypatch):
    # the spinner leaves the window usable; a field whose document changed while
    # it was computed is kept, not shown (InterruptedError, as «Отмена»), and the second press takes it from the cache
    import numpy as np

    from modules.compass.actions.surface_actions import field_bytes

    class Ring:
        def start(self):
            pass

        def stop(self):
            pass

    contexts = iter([('doc', 1), ('another', 2)])
    monkeypatch.setattr(window.surface_tool, 'field_context', lambda: next(contexts))
    window.quiet_spinner = Ring()
    calls = []
    try:
        with pytest.raises(InterruptedError):
            window.surface_tool.wait_field(('test-field', 1), 'поле', lambda step: calls.append(1) or np.zeros((10, 10, 10)))
        again = window.surface_tool.wait_field(('test-field', 1), 'поле', lambda step: calls.append(1))
    finally:
        window.quiet_spinner = None
    assert calls == [1] and again.shape == (10, 10, 10)
    assert field_bytes((again, {'x': again}, 'text')) == 2 * again.nbytes


def test_structure_chosen_in_the_list_keeps_its_charge(window, app, tmp_path):
    # 0.100.1 (no «Взять эту структуру»), the list of the project — the molecule chosen is the molecule of
    # the tab with its charge and multiplicity from the file (the chloride −1, the water 0)
    from modules.compass.chemistry import formats
    from tests.compass.test_formal_charges import CHLORIDE

    show_model(window, app)
    window.confirm_replace = lambda: True
    window.opening_tool.hydrogens_on_open = lambda: True
    water = read_xyz(EXAMPLES['Вода · H₂O'])
    sdf = tmp_path / 'set.sdf'
    sdf.write_text(formats.write_sdf(water, ((0, 1, 1), (0, 2, 1))) + CHLORIDE, encoding='utf-8')
    window.opening_tool.open_path(str(sdf))
    assert not hasattr(window.drawer, 'structure_adopt')
    window.project_molecules.setCurrentRow(1)
    assert window.molecule.formula == 'Cl' and window.charge.value() == -1
    window.project_molecules.setCurrentRow(0)
    assert window.molecule.formula == 'H2O' and window.charge.value() == 0


def test_a_project_with_results_to_read_opens_while_the_window_lives(window, app, tmp_path, monkeypatch):
    # an output whose content was in iCloud held the window for 2.6 s: the results of a project are read in a thread
    import threading
    import time

    from PySide6.QtCore import QTimer

    from azimuth import projects
    from azimuth.core import Calculation
    from modules.sextant import batch

    project = projects.Project.create(tmp_path / 'P')
    molecule = read_xyz('3\n\nO 0 0 0.117\nH 0 0.757 -0.471\nH 0 -0.757 -0.471\n')
    entry = project.add(molecule, Calculation(), 'orca', name='W')
    folder = project.root / 'calculations' / 'run'
    folder.mkdir()
    output = folder / 'w.out'
    output.write_text('x', encoding='utf-8')
    project.record(entry['id'], 'a1', molecule, Calculation(), 'orca', 'done', folder, output)
    project.save()
    output.write_text('a longer output', encoding='utf-8')  # not read yet
    where, ticks = [], []

    def slow(kind, text, path=None):
        where.append(threading.current_thread())
        time.sleep(0.4)
        return None, None, None, None

    monkeypatch.setattr(batch, 'result_of', slow)
    timer = QTimer()
    timer.setInterval(20)
    timer.timeout.connect(lambda: ticks.append(1) if where else None)
    timer.start()
    opened = window.open_research_project(project.path)
    timer.stop()
    assert opened is not None and window.research_path() == project.path
    assert len(where) == 1 and where[0] is not threading.main_thread() and len(ticks) > 3
    # everything read: at once, no thread
    monkeypatch.setattr('azimuth.tasks.run_waiting', lambda *a, **k: pytest.fail('nothing to wait for'))
    assert not projects.reading_needed(project.path)
