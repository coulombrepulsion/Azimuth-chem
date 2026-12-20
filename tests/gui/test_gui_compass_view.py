"""Window tests — Compass: the view and the model — rotation, projection, display modes, labels, colours, pictures
(from test_gui_compass.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_mouse_drag_moves_atom_but_keeps_bonds(window, app):
    show_model(window, app)
    window.build_mode.setCurrentIndex(3)
    original = window.molecule.atoms[1].position
    original_bonds = connections(window.molecule)
    point = window.viewer.projected()[1][0].toPoint()
    QTest.mousePress(window.viewer, Qt.MouseButton.LeftButton, pos=point)
    QTest.mouseMove(window.viewer, point + QPoint(50, 20), 10)
    QTest.mouseRelease(window.viewer, Qt.MouseButton.LeftButton, pos=point + QPoint(50, 20))
    assert window.molecule.atoms[1].position != original
    assert connections(window.molecule) == original_bonds
    window.undo_geometry()
    assert window.molecule.atoms[1].position == pytest.approx(original)


def test_view_coordinate_inverse_after_rotation(window):
    view = window.viewer
    view.yaw = 0.7
    view.pitch = -0.4
    for vector in [(1, 0, 0), (0, 1, 0), (0, 0, 1), (2.3, -0.7, 4.1)]:
        assert view.from_view(view.to_view(vector)) == pytest.approx(vector)


@pytest.mark.parametrize(
    'mode,expected', [('element', ['O', 'H', 'H']), ('number', ['1', '2', '3']), ('both', ['O1', 'H2', 'H3'])]
)
def test_atom_labels_are_center_label_only(window, mode, expected):
    window.label_mode.setCurrentIndex(window.label_mode.findData(mode))
    assert [window.viewer.atom_label(i) for i in range(3)] == expected
    assert window.preferences.value('atom_labels') == mode
    window.label_mode.setCurrentIndex(0)


def test_label_buttons_exclusive_and_toggle_off(window):
    window.label_mode.setCurrentIndex(window.label_mode.findData('none'))
    for key in ['number', 'element', 'both']:
        window.label_buttons[key].click()
        assert window.viewer.label_mode == key
        assert sum(b.isChecked() for b in window.label_buttons.values()) == 1
        window.label_buttons[key].click()
        assert window.viewer.atom_label(0) == ''
        assert not any(b.isChecked() for b in window.label_buttons.values())


def test_perspective_size_and_projection(window):
    window.load_molecule(Molecule('depth', (Atom('C', 1, 0, 2), Atom('C', 1, 0, -2))))
    view = window.viewer
    view.yaw = 0
    view.pitch = 0
    view.roll = 0
    assert view.atom_radius(0) == view.atom_radius(1)
    window.projection.setCurrentIndex(1)
    assert view.atom_radius(0) > view.atom_radius(1)
    assert view.hit_test(view.projected()[0][0]) == 0
    window.projection.setCurrentIndex(0)
    assert not view.perspective


def test_edit_toggle_rotation_and_stretch_undo(window, app):
    show_model(window, app)
    window.viewer.set_selection([0, 1])
    original = window.molecule
    yaw = window.viewer.yaw
    window.rotate_control('y', 1)
    assert window.viewer.yaw != yaw and window.molecule == original
    window.edit_toggle.click()
    assert window.viewer.mode == 'atom' and window.edit_tools.isVisible()
    window.stretch_selected(0.05)
    from math import dist

    assert dist(window.molecule.atoms[0].position, window.molecule.atoms[1].position) == pytest.approx(
        dist(original.atoms[0].position, original.atoms[1].position) + 0.05, abs=1e-7
    )
    window.undo_geometry()
    assert window.molecule == original
    window.edit_toggle.click()
    assert window.viewer.mode == 'view' and not window.edit_tools.isVisible()


def test_axes_and_roll_inverse(window):
    window.axes_button.click()
    assert window.viewer.show_axes
    window.viewer.roll = 0.6
    assert window.viewer.from_view(window.viewer.to_view((1, 2, 3))) == pytest.approx((1, 2, 3))


def test_perspective_drag_tracks_cursor(window, app):
    window.load_molecule(Molecule('depth', (Atom('C', -1, 0, 2), Atom('C', 1, 0, -2))))
    show_model(window, app)
    view = window.viewer
    view.yaw = 0
    view.pitch = 0
    view.roll = 0
    window.projection.setCurrentIndex(1)
    window.build_mode.setCurrentIndex(3)
    before = view.projected()[0][0]
    point = before.toPoint()
    delta = QPoint(35, 15)
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=point)
    QTest.mouseMove(view, point + delta, 10)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=point + delta)
    after = view.projected()[0][0]
    assert after.x() - before.x() == pytest.approx(35, abs=0.05)
    assert after.y() - before.y() == pytest.approx(15, abs=0.05)


def test_projection_buttons_panel_and_hold(window, app):
    show_model(window, app)
    assert not window.sidebar.isVisible()
    assert window.view_panel.isVisible()
    window.panel_toggle.click()
    app.processEvents()
    assert window.sidebar.isVisible()
    assert window.view_panel.isVisible()
    window.projection_buttons[1].click()
    assert window.viewer.perspective and not window.projection_buttons[0].isChecked()
    window.projection_buttons[1].click()  # a second press leaves it on
    assert window.viewer.perspective and window.projection_buttons[1].isChecked()
    assert not window.projection_buttons[0].isChecked()
    b = window.rotation_buttons[1]
    before = window.viewer.pitch
    QTest.mousePress(b, Qt.MouseButton.LeftButton)
    QTest.qWait(420)
    assert window.viewer.pitch != before
    QTest.mouseRelease(b, Qt.MouseButton.LeftButton)
    stopped = window.viewer.pitch
    QTest.qWait(100)
    assert window.viewer.pitch == stopped
    assert not window.undo_history


def test_drag_fragment_preserves_attachment_and_internal_geometry(window, app):
    from math import dist

    show_model(window, app)
    mol = Molecule('chain', (Atom('C', 0, 0, 0), Atom('C', 1.5, 0, 0), Atom('H', 2.3, 0.8, 0)), ((0, 1, 1), (1, 2, 1)))
    window.load_molecule(mol)
    window.move_button.click()
    window.move_kind.setCurrentIndex(1)
    window.viewer.set_selection([0, 1])
    start = window.viewer.projected()[2][0].toPoint()
    QTest.mousePress(window.viewer, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(window.viewer, start + QPoint(0, 45))
    QTest.mouseRelease(window.viewer, Qt.MouseButton.LeftButton, pos=start + QPoint(0, 45))
    assert window.molecule.atoms[0] == mol.atoms[0]
    assert window.molecule.atoms[2] != mol.atoms[2]
    for a, b in [(0, 1), (1, 2)]:
        assert dist(window.molecule.atoms[a].position, window.molecule.atoms[b].position) == pytest.approx(
            dist(mol.atoms[a].position, mol.atoms[b].position), abs=1e-7
        )


def test_best_view_and_pan_inverse_screenshot(window, app, tmp_path):
    from PySide6.QtGui import QImage

    show_model(window, app)
    original = window.molecule
    window.viewer.best_view()
    window.viewer.pan_view(25, -15)
    point = (0.3, 0.7, 1.1)
    assert window.viewer.from_view(window.viewer.to_view(point)) == pytest.approx(point)
    assert window.molecule == original
    window.viewer.zoom_view(0.4)
    path = tmp_path / 'view.png'
    window.viewer.screenshot(path)
    image = QImage(str(path))
    assert not image.isNull()
    assert image.width() < window.viewer.width() * window.viewer.devicePixelRatioF()
    window.viewer.center_view()
    assert window.viewer.pan.x() == 0


def test_fragment_mode_allows_selecting_pivot_before_drag(window, app, monkeypatch):
    show_model(window, app)
    window.move_button.click()
    window.move_kind.setCurrentIndex(1)
    errors = []
    monkeypatch.setattr(window, 'error', lambda message: errors.append(message))
    # The central oxygen has two neighbours: selection must not attempt a fragment drag.
    for i in [0, 1]:
        QTest.mouseClick(window.viewer, Qt.MouseButton.LeftButton, pos=window.viewer.projected()[i][0].toPoint())
    assert window.viewer.selected == [0, 1]
    assert not errors


@pytest.mark.parametrize('first', [Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton])
@pytest.mark.parametrize('mode', [0, 1, 3])
def test_both_mouse_buttons_pan_without_edit_or_selection(window, app, first, mode):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent

    show_model(window, app)
    window.build_mode.setCurrentIndex(mode)
    window.viewer.set_selection([0])
    v = window.viewer
    original = window.molecule
    angles = (v.yaw, v.pitch)
    pan = QPointF(v.pan)
    point = v.projected()[0][0]
    both = Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton
    second = Qt.MouseButton.RightButton if first == Qt.MouseButton.LeftButton else Qt.MouseButton.LeftButton

    def send(kind, button, buttons, pos):
        QApplication.sendEvent(
            v, QMouseEvent(kind, pos, v.mapToGlobal(pos.toPoint()), button, buttons, Qt.KeyboardModifier.NoModifier)
        )

    send(QEvent.Type.MouseButtonPress, first, first, point)
    send(QEvent.Type.MouseButtonPress, second, both, point)
    end = point + QPointF(40, 25)
    send(QEvent.Type.MouseMove, Qt.MouseButton.NoButton, both, end)
    send(QEvent.Type.MouseButtonRelease, first, second, end)
    send(QEvent.Type.MouseButtonRelease, second, Qt.MouseButton.NoButton, end)
    assert v.pan == pan + QPointF(40, 25)
    assert (v.yaw, v.pitch) == angles
    assert window.molecule == original and v.molecule == original
    assert v.selected == [0] and not v.pan_gesture
    assert not window.undo_history


def test_drag_turns_the_near_side_with_the_mouse(window, app):
    # whatever the angles, dragging right moves the near side of the molecule to the right
    show_model(window, app)
    v = window.viewer
    for pitch in (-1.0, 2.5):
        v.yaw, v.pitch, v.roll, v.basis = 0.25, pitch, 0.0, None
        front = v.from_view((0, 0, 1))  # the point nearest to the viewer
        v.rotate_screen(0.2, 0)
        assert v.to_view(front)[0] > 0.1  # moved to the right
        down = v.from_view((0, 0, 1))
        v.rotate_screen(0, 0.2)
        assert v.to_view(down)[1] < -0.1  # dragging down moves it down


def test_right_drag_rotates_without_clearing_selection(window, app):
    show_model(window, app)
    window.move_button.click()
    window.viewer.set_selection([0])
    v = window.viewer
    original = window.molecule
    before = (v.yaw, v.pitch)
    start = v.projected()[0][0].toPoint()
    QTest.mousePress(v, Qt.MouseButton.RightButton, pos=start)
    QTest.mouseMove(v, start + QPoint(30, 20))
    QTest.mouseRelease(v, Qt.MouseButton.RightButton, pos=start + QPoint(30, 20))
    assert (v.yaw, v.pitch) != before
    assert v.selected == [0] and window.molecule == original


@pytest.mark.parametrize('perspective', [False, True])
def test_atoms_scale_past_old_radius_limit(window, app, perspective):
    show_model(window, app)
    v = window.viewer
    v.perspective = perspective
    v.zoom = 2
    before = v.atom_radius(0)
    v.zoom_view(2)
    assert v.atom_radius(0) > 48
    assert v.atom_radius(0) == pytest.approx(before * 2)


@pytest.mark.parametrize('mode', ['ball-stick', 'sticks', 'spacefill'])
def test_display_modes_preserve_geometry_and_capture(window, app, tmp_path, mode):
    show_model(window, app)
    original = window.molecule
    window.viewer.set_selection([0, 1])
    history = len(window.undo_history)
    window.display_mode.setCurrentIndex(window.display_mode.findData(mode))
    app.processEvents()
    assert window.viewer.display_mode == mode
    assert window.molecule == original and window.viewer.selected == [0, 1]
    assert len(window.undo_history) == history
    path = tmp_path / (mode + '.png')
    window.viewer.screenshot(path)
    assert path.stat().st_size > 100
    window.display_mode.setCurrentIndex(0)


def test_display_radii_and_stick_hit_testing(window, app):
    show_model(window, app)
    v = window.viewer
    v.frozen_camera = ((0, 0, 0), 100)
    window.display_mode.setCurrentIndex(0)
    ball = v.atom_radius(0)
    window.display_mode.setCurrentIndex(1)
    assert v.atom_radius(0) < ball
    assert v.hit_test(v.projected()[0][0]) == 0
    window.display_mode.setCurrentIndex(2)
    assert v.atom_radius(0) > ball
    window.display_mode.setCurrentIndex(0)
    v.frozen_camera = None


@pytest.mark.parametrize('order', [1, 2, 3])
def test_bond_halves_follow_element_colors(window, app, order):
    from PySide6.QtGui import QColor
    from modules.compass.view.viewer import COLORS

    show_model(window, app)
    v = window.viewer
    window.load_molecule(Molecule('CO', (Atom('C', -1, 0, 0), Atom('O', 1, 0, 0)), ((0, 1, order),)))
    window.display_mode.setCurrentIndex(0)
    v.yaw = v.pitch = v.roll = 0
    v.basis = None
    v.label_mode = 'none'
    app.processEvents()
    v._motion_until, v.press = 0.0, None  # a full-quality frame, not the fast one of a view just moved
    image = v.grab().toImage()
    ratio = image.devicePixelRatio()
    points = v.projected()
    a, b = points[0][0], points[1][0]
    # the bond thickness is a saved preference («Вид → Связи → Толщина»): take it from the view
    width = max(1, v.bond_width * v.camera()[1] * 0.08)
    offset = (0 - (order - 1) / 2) * width * 1.5
    # the samples lie on the visible bond between the two spheres (at 0.3 and 0.7 of the axis a thin bond of the
    # default thickness was under the shaded edge of the sphere of O — 15 units darker)
    length = ((b.x() - a.x()) ** 2 + (b.y() - a.y()) ** 2) ** 0.5
    ra, rb = v.atom_radius(0), v.atom_radius(1)
    gap = length - ra - rb
    assert gap > 6
    for along, symbol in [((ra + gap * 0.25) / length, 'C'), (1 - (rb + gap * 0.25) / length, 'O')]:
        point = a + (b - a) * along
        expected = QColor(COLORS[symbol])
        # the element colour is the middle strip of the rod (raster.FLAT); light comes from the upper left, so
        # one physical pixel below the axis of a thin rod is already ~15 units darker. round() of the axis picked that
        # pixel whenever the axis fell in the lower half of a pixel: take the pixel holding the axis and its two
        # neighbours across the rod, and compare the one closest to the element colour
        x, y = int(point.x() * ratio), int((point.y() + offset) * ratio)
        colors = [image.pixelColor(x, y + d) for d in (-1, 0, 1)]
        color = min(colors, key=lambda c: abs(c.red() - expected.red()) + abs(c.blue() - expected.blue()))
        # Windows smooths the edge of the half a little more (6 units of red)
        assert abs(color.red() - expected.red()) < 9, (symbol, [c.name() for c in colors], expected.name())
        assert abs(color.blue() - expected.blue()) < 9, (symbol, [c.name() for c in colors], expected.name())


def test_smooth_bond_midpoint_has_blended_color(window, app):
    from modules.compass.view.viewer import COLORS
    from PySide6.QtGui import QColor

    show_model(window, app)
    v = window.viewer
    window.load_molecule(Molecule('CO', (Atom('C', -1, 0, 0), Atom('O', 1, 0, 0)), ((0, 1, 1),)))
    v.yaw = v.pitch = v.roll = 0
    v.basis = None
    v.bond_color = 'smooth'
    v.display_mode = 'ball-stick'
    app.processEvents()
    image = v.grab().toImage()
    a, b = [p[0] for p in v.projected()]
    mid = (a + b) * 0.5
    ratio = image.devicePixelRatio()
    color = image.pixelColor(round(mid.x() * ratio), round(mid.y() * ratio))
    first = QColor(COLORS['C'])
    second = QColor(COLORS['O'])
    assert first.red() + 20 < color.red() < second.red() - 20


def test_element_tile_cleanup_and_narrow_panel(window, app):
    show_model(window, app)
    window.new_molecule()
    window.element.setCurrentText('O')
    assert window.element_tile.isVisible() and window.element_tile.symbol == 'O' and not window.choice_label.isVisible()
    assert not window.bond_order.isVisible() and window.view_panel.width() - window.view_panel_gap <= 90  # the spacing
    # inside
    window.place_on_model((0, 0, 0), None)
    window.hydrogens_button.click()
    rough = window.molecule
    atoms = list(rough.atoms)
    atoms[1] = Atom('H', atoms[1].x * 1.3, atoms[1].y * 1.3, atoms[1].z * 1.3)
    window.load_molecule(replace(rough, atoms=tuple(atoms)))
    window.cleanup_button.click()
    from math import dist

    a = window.molecule.atoms
    assert abs(dist(a[0].position, a[1].position) - dist(a[0].position, a[2].position)) < 1e-3
    assert 'Повернуть' in window.rotation_buttons[0].toolTip()


def test_model_overlays_pictures_and_stable_symmetry(window, app, tmp_path, monkeypatch):
    from modules.compass.actions import pictures

    show_model(window, app)
    dimer = read_xyz('6\nwater dimer\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\nO 2.9 0 0\nH 3.2 0.9 0\nH 3.2 -0.45 0.78')
    window.load_molecule(dimer)
    assert window.viewer.hydrogen_bonds() == [(1, 3)]
    window.lengths_action.trigger()
    assert window.viewer.show_lengths
    window.viewer.set_selection([])
    assert not window.pin_button.isEnabled()  # the ruler needs 2–4 atoms
    window.viewer.set_selection([1, 0, 2])
    assert window.pin_button.isEnabled() and not window.pin_button.isChecked()
    window.pin_button.click()
    assert window.viewer.pinned == [(1, 0, 2)] and window.pin_button.isChecked()
    app.processEvents()
    window.viewer.repaint()  # draws the tags without errors
    window.viewer.set_selection([2, 0, 1])
    assert window.pin_button.isChecked()  # the same angle
    window.pin_button.click()
    assert window.viewer.pinned == []
    # with measurements on the model and no atom selected the ruler takes all of them away (the owner, 2026-11-27)
    for chosen_atoms in ([1, 0, 2], [0, 1], [3, 4]):
        window.viewer.set_selection(chosen_atoms)
        window.pin_button.click()
    assert len(window.viewer.pinned) == 3
    window.viewer.set_selection([0])  # one atom: neither a measurement nor «nothing selected»
    assert not window.pin_button.isEnabled() and len(window.viewer.pinned) == 3
    window.viewer.set_selection([])
    assert window.pin_button.isEnabled() and not window.pin_button.isChecked()
    assert window.pin_button.toolTip() == 'Убрать с модели все измерения (ни один атом не выделен)'
    assert window.pin_button.property('quail_icon') == 'ruler_clear'  # the ruler with a cross in its corner
    window.pin_button.click()
    assert window.viewer.pinned == [] and not window.pin_button.isEnabled() and not window.pin_button.isChecked()
    assert window.pin_button.toolTip().startswith('Показать на модели') and window.pin_button.property('quail_icon') == 'ruler'
    window.lengths_action.trigger()
    chosen = iter(range(100))  # the save dialog answers with new files in tmp_path
    monkeypatch.setattr(
        pictures,
        'ask_picture_path',
        lambda parent, title, name, suffix, prefs=None: tmp_path / f'{next(chosen)}{suffix}',
    )
    from PySide6.QtGui import QImage

    window.picture_tool.save_screenshot(1)
    small = QImage(str(next(tmp_path.glob('*.png'))))
    for f in tmp_path.glob('*.png'):
        f.unlink()
    window.picture_tool.save_screenshot(3)
    big = QImage(str(next(tmp_path.glob('*.png'))))
    assert abs(big.width() / small.width() - 3) < 0.1  # three times the resolution
    path = window.picture_tool.save_rotation_gif()
    assert path.read_bytes()[:6] == b'GIF89a'
    window.load_molecule(read_xyz(EXAMPLES['Вода · H₂O']))
    window.symmetry_button.click()  # finds the group
    window.symmetry_button.click()
    once = window.molecule.atoms
    window.symmetry_button.click()
    assert window.molecule.atoms == once  # a second press changes nothing
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtCore import QPointF

    pan = QPointF(window.viewer.pan)
    event = QWheelEvent(
        QPointF(50, 50),
        QPointF(50, 50),
        QPoint(0, 30),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    window.viewer.wheelEvent(event)
    assert window.viewer.pan != pan  # two fingers move the view
    zoom = window.viewer.zoom
    event = QWheelEvent(
        QPointF(50, 50),
        QPointF(50, 50),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    window.viewer.wheelEvent(event)
    assert window.viewer.zoom > zoom  # a mouse wheel zooms


def test_moving_view_draws_fast_frames_then_full_quality(app):
    # while the view moves, the model is drawn with 4 times fewer pixels (half the
    # resolution on a Retina screen, no supersampling on others); MOTION_REFINE ms after the last
    # movement a full-quality frame follows; snapshots are never fast frames.
    from math import ceil
    from PySide6.QtTest import QTest
    from modules.compass.chemistry import library
    from modules.compass.view.viewer import MoleculeView

    view = MoleculeView()
    view.resize(400, 240)
    view.set_molecule(library.molecule(next(k for k in library.keys() if k.startswith('Бензол'))))
    ratio = view.devicePixelRatioF()

    def work():
        view.grab()
        width, height, supersample = view._model_image[0][:3]
        return width * height * supersample**2

    full = ceil(view.width() * ratio) * ceil(view.height() * ratio) * (1 if ratio >= 2 else 4)
    assert not view.interactive() and work() == full
    view._full_seconds = 1.0  # a slow full frame — the moving frames are fast ones
    view.rotate_screen(0.2, 0.1)
    assert view.interactive() and work() == pytest.approx(full / 4, rel=0.02)
    view._full_seconds = 0.0  # a full frame drawn fast enough (bond_depth.FULL_ENOUGH) — it stays while the view moves
    view.rotate_screen(0.2, 0.1)
    assert view.interactive() and work() == full
    view._full_seconds = 0.06  # a fair full frame — 3/4 of the resolution on a Retina screen (was 1/2)
    view.rotate_screen(0.2, 0.1)
    fair = (ceil(view.width() * ratio * 0.75) * ceil(view.height() * ratio * 0.75)) if ratio >= 1.5 else full / 4
    assert view.interactive() and work() == pytest.approx(fair, rel=0.02)
    view._full_seconds = 1.0
    view.capture = True
    assert not view.interactive()
    view.capture = False
    QTest.qWait(view.MOTION_REFINE + 120)
    assert not view.interactive() and work() == full
    view.zoom_view(1.1)
    assert view.interactive()


def test_rotation_about_a_bond_window(window, monkeypatch):
    # exact dihedral, turn by an angle, a drag on the turning side, commit / undo, cancel,
    # the conformer scan into the steps drawer and as XYZ frames; a ring bond is refused
    from modules.compass.chemistry import library, torsion
    from modules.compass.chemistry.builder import connections

    butane = library.molecule(next(k for k in library.keys() if k.startswith('Бутан')))
    window.load_molecule(butane)
    carbons = [i for i, a in enumerate(butane.atoms) if a.symbol == 'C']
    nb = {i: {j if k == i else k for k, j, _ in connections(butane) if i in (k, j)} & set(carbons) for i in carbons}
    chain = [next(i for i in carbons if len(nb[i]) == 1)]
    while len(chain) < 4:
        chain.append(next(j for j in nb[chain[-1]] if j not in chain))
    a, b, c, d = chain

    def angle():
        return torsion.dihedral(window.molecule, a, b, c, d)

    start = angle()
    window.viewer.set_selection(chain)
    w = window.compass_dialogs.torsion()
    assert w is not None and (w.a, w.b, w.c, w.d) == (a, b, c, d)
    w.set_target(60.0)
    assert angle() == pytest.approx(60.0, abs=1e-4)
    w.turn_by(15.0)
    assert angle() == pytest.approx(75.0, abs=1e-4)
    assert c in window.viewer.twist_group and b not in window.viewer.twist_group
    window.viewer.twist('start', 0.0)
    window.viewer.twist('move', 30.0)
    window.viewer.twist('end', 30.0)
    assert angle() == pytest.approx(105.0, abs=1e-4)
    window.viewer.grab()
    w.commit()
    assert window.viewer.twist is None and angle() == pytest.approx(105.0, abs=1e-4)
    window.undo_geometry()
    assert angle() == pytest.approx(start, abs=1e-4)
    w = window.compass_dialogs.torsion(b, c)
    w.set_target(0.0)
    w.cancel()
    assert angle() == pytest.approx(start, abs=1e-4)
    w = window.compass_dialogs.torsion(b, c)
    text = w.scan_text(60)
    assert text.count('поворот') == 6 and 'двугранный угол' in text
    scan = w.scan_to_drawer(30)
    assert len(scan.points) == 12 and len(window.drawer.steps) == 12
    window.trajectory_tool.set_trajectory_open(False)
    ring = library.molecule(next(k for k in library.keys() if k.startswith('Циклогексан')))
    window.load_molecule(ring)
    i, j, _ = next(e for e in connections(ring) if ring.atoms[e[0]].symbol == 'C' and ring.atoms[e[1]].symbol == 'C')
    errors = []
    monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))  # no modal box offscreen
    assert window.compass_dialogs.torsion(i, j) is None  # a ring bond: refused with a message
    assert len(errors) == 1 and errors[0]


def test_display_schemes(window, monkeypatch):
    # a ready scheme sets the model, the labels, the bonds, the colours, the background and
    # the grid at once; an element colour; a user scheme saved and deleted; the user's settings restored
    from PySide6.QtGui import QColor
    from modules.compass.view import schemes
    from modules.compass.actions.scheme_actions import SETTINGS_KEY

    keys = (SETTINGS_KEY, 'atom_scale', 'palette', 'element_colors', 'background', 'grid', 'display_mode',
            'atom_labels', 'bond_color', 'bond_width', 'show_bonds', 'multiple_bonds')
    saved = {k: window.preferences.value(k) for k in keys}
    before = window.scheme_tool.current_scheme()
    try:
        window.scheme_tool.apply_scheme(schemes.BUILTIN['Публикация · белый фон'])
        assert window.viewer.background == 'white' and not window.viewer.grid and window.viewer.label_mode == 'none'
        assert window.viewer.palette['O'] == '#ff0d0d'
        image = window.viewer.grab().toImage()
        assert QColor(image.pixel(3, 3)) == QColor('#ffffff')  # the white background, no grid dot there
        window.scheme_tool.apply_scheme(schemes.BUILTIN['Стержни'])
        assert window.viewer.display_mode == 'sticks' and window.bond_width_actions[1.6].isChecked()
        window.scheme_tool.set_element_color('C', '#ff00ff')
        assert window.viewer.palette['C'] == '#ff00ff' and window.scheme_tool.current_scheme()['colors'] == {'C': '#ff00ff'}
        assert window.scheme_tool.save_scheme('Тест-схема') == 'Тест-схема'
        window.scheme_tool.fill_scheme_menu(window.scheme_menu)
        checked = [a.text() for a in window.scheme_menu.actions() if a.isCheckable() and a.isChecked()]
        assert checked == ['Тест-схема', 'Сетка точек']  # the current look is that scheme (and the grid is on)
        window.load_molecule(window.molecule)
        window.scheme_tool.reset_element_colors()
        assert window.viewer.palette['C'] == schemes.AZIMUTH['C']
        assert window.scheme_tool.delete_scheme('Тест-схема', ask=False) and 'Тест-схема' not in window.user_schemes
        errors = []
        monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))  # no modal box offscreen
        assert window.scheme_tool.save_scheme('Стержни') is None  # a ready scheme's name
        assert len(errors) == 1 and 'готовая схема' in errors[0]
    finally:
        window.scheme_tool.apply_scheme(before)
        for k, v in saved.items():
            if v is None:
                window.preferences.remove(k)
            else:
                window.preferences.setValue(k, v)


def test_labels_behind_atoms_and_scales_behind_the_molecule(window, app):
    # a label is cut by the atoms in front of its own; the hub's faint scales are not drawn over the model
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter, QRegion
    from hub.chrome import Ornament
    from azimuth.core import Atom, Molecule

    v = window.viewer
    window.navigate(0)
    v.resize(480, 360)
    v.yaw = v.pitch = v.roll = 0.0
    v.basis = None
    v.set_molecule(Molecule('pair', (Atom('C', 0, 0, 0), Atom('O', 0, 0, 1.0), Atom('N', 3, 0, 0)), ()))
    app.processEvents()
    points = v.projected()
    assert points[1][1] > points[0][1]  # O is nearer than C, straight in front of it
    assert v.label_clip(0).isEmpty()  # C is hidden: no label at all
    assert v.label_clip(1) is None and v.label_clip(2) is None  # nothing in front of O or N
    v.set_molecule(Molecule('pair', (Atom('C', 0, 0, 0), Atom('O', 0.3, 0, 1.0)), ()))
    points, radii = v.projected(), [v.atom_radius(k) for k in range(2)]
    clip = v.label_clip(0)
    c, o = points[0][0], points[1][0]
    assert radii[0] < (o - c).manhattanLength() < radii[0] + radii[1]  # overlapping, centre of C still free
    assert not clip.isEmpty() and not clip.contains(((c + o) / 2).toPoint())  # partly hidden: cut where O is
    assert clip.contains((c - (o - c) * 0.5).toPoint())  # the free side stays
    v.grab()  # draws without errors; the layout of the window may resize the view here, so the atoms are taken again
    c, o = (point for point, _ in v.projected())
    cover = v.ornament_cover()
    assert cover.contains(c.toPoint()) and cover.contains(o.toPoint()) and not cover.contains(QRect(0, 0, 4, 4).center())
    # the scales: none where the molecule is, the usual ones elsewhere
    ornament = Ornament()
    ornament.resize(500, 500)
    ornament.set_section('compass')
    image = QImage(500, 500, QImage.Format.Format_ARGB32_Premultiplied)
    for opaque, painted in ((QRegion(), True), (QRegion(0, 0, 500, 500), False)):
        image.fill(0)
        painter = QPainter(image)
        ornament.paint_layers(painter, QRegion(), opaque)
        painter.end()
        drawn = any(image.pixelColor(x, y).alpha() for x in range(0, 500, 4) for y in range(0, 500, 4))
        assert drawn == painted


def test_undo_during_a_preview_keeps_the_history(window):
    # undo while «Вращение вокруг связи» or the Z-matrix editor shows a preview cancels the preview first;
    # the last real structure is not lost (before: redo brought back the preview and skipped it)
    from modules.compass.chemistry import library
    from modules.compass.chemistry.builder import connections

    butane = library.molecule(next(k for k in library.keys() if k.startswith('Бутан')))
    window.load_molecule(butane)
    first = window.molecule
    window.viewer.set_selection([0])
    window.chem_actions['shake'].trigger()
    shaken = window.molecule
    carbons = [i for i, a in enumerate(butane.atoms) if a.symbol == 'C']
    heavy = {i: [j if k == i else k for k, j, _ in connections(butane) if i in (k, j)] for i in carbons}
    inner = [i for i in carbons if sum(n in carbons for n in heavy[i]) == 2]
    b, c = inner[0], next(n for n in heavy[inner[0]] if n in inner)
    w = window.compass_dialogs.torsion(b, c)
    w.turn_by(40.0)
    assert window.molecule != shaken  # the preview is shown
    window.undo_geometry()
    assert not w.isVisible() and window.molecule == first
    window.redo_geometry()
    assert window.molecule == shaken
    z = window.view_tool.open_zmatrix_editor()
    window.undo_geometry()
    assert not z.isVisible() and window.molecule == first


def test_a_large_structure_opens_draws_and_selects_in_time(window):
    # 1500 atoms (a box of water) — loading, a drawing, selecting all and the labels each in a few seconds
    import time

    atoms = []
    for i in range(8):
        for j in range(8):
            for k in range(8):
                x, y, z = 3.1 * i, 3.1 * j, 3.1 * k
                atoms += [Atom('O', x, y, z), Atom('H', x + 0.96, y, z), Atom('H', x - 0.24, y + 0.93, z)]
    box = Molecule('box', tuple(atoms[:1500]))
    start = time.perf_counter()
    window.load_molecule(box)
    assert len(window.molecule.atoms) == 1500
    loaded = time.perf_counter() - start
    start = time.perf_counter()
    window.viewer.grab()
    drawn = time.perf_counter() - start
    start = time.perf_counter()
    window.viewer.set_selection(list(range(1500)))
    window.viewer.grab()
    selected = time.perf_counter() - start
    print(f'1500 atoms: load {loaded:.2f} s, draw {drawn:.2f} s, select all {selected:.2f} s')
    assert loaded < 5 and drawn < 5 and selected < 5


def test_hide_hydrogens_in_every_display_mode(window):
    # «Скрыть атомы H» — the hydrogens are left out of the drawn scene in every display mode (the same scene
    # feeds the built-in renderer and VTK), their labels, picking and the rubber band; a selected H stays; the
    # structure keeps them
    from modules.compass.view.bond_depth import model_scene

    water = window.molecule  # the window starts from the water
    assert [a.symbol for a in water.atoms].count('H') == 2
    view = window.viewer
    view.set_selection([])
    window.chem_actions['hide_h'].trigger()
    assert view.hide_hydrogens and view.hidden_atoms() == {k for k, a in enumerate(water.atoms) if a.symbol == 'H'}
    # the display mode is remembered in the settings, which the tests of a run share: the last mode of the loop
    # («spacefill») stayed for every window opened later, and a test that counted the drawn bonds found none
    # (test_the_style_and_the_types_of_bonds failed only after this one, 2026-11-23)
    mode = view.display_mode
    try:
        for key, item in window.display_actions.items():
            item.trigger()
            spheres, rods = model_scene(view, view.projected(), view.palette)
            assert len(spheres) == 1 and not rods, key  # only O, no O–H bonds
            view.grab()
    finally:
        window.display_actions[mode].trigger()
    h = next(k for k, a in enumerate(water.atoms) if a.symbol == 'H')
    point = view.projected()[h][0]
    assert view.hit_test(point) in (None, next(k for k, a in enumerate(water.atoms) if a.symbol == 'O'))
    view.set_selection([h])
    spheres, rods = model_scene(view, view.projected(), view.palette)
    assert len(spheres) == 2  # the selected H is drawn
    assert window.molecule == water  # nothing removed from the structure
    window.chem_actions['hide_h'].trigger()
    assert not view.hide_hydrogens and not view.hidden_atoms()


def test_the_model_stays_put_when_modes_change_and_steps_are_browsed(window):
    # switching to «Изменение структуры» or «Перемещение» changes the rows above the field;
    # the model keeps its place and size in the window; the step kept when the drawer closes stays as it was shown
    # (the steps keep the coordinates of the file — the table shows what the program wrote).
    import math
    from PySide6.QtCore import QPoint

    from modules.compass.chemistry import formats

    def where(i=0):
        point = window.viewer.projected()[i][0]
        return window.viewer.mapTo(window, QPoint(round(point.x()), round(point.y()))), window.viewer.atom_radius(i)

    window.resize(1280, 800)
    window.show()
    app = QApplication.instance()
    app.processEvents()
    before, radius = where()
    for toggle in (window.edit_toggle, window.edit_toggle, window.move_button, window.move_button):
        toggle.click()
        app.processEvents()
        after, r = where()
        assert abs(after.x() - before.x()) <= 1 and abs(after.y() - before.y()) <= 1, toggle
        assert abs(r - radius) < 0.5
    own = window.molecule
    turned = []
    for k, stretch in enumerate((1.0, 1.02)):
        c, s = math.cos(math.pi / 2 * k), math.sin(math.pi / 2 * k)
        rows = [f'{a.symbol} {c * a.x * stretch - s * a.y * stretch + 3 * k} {s * a.x * stretch + c * a.y * stretch} {a.z}'
                for a in own.atoms]
        turned.append(f'{len(rows)}\nE {-76 - k}\n' + '\n'.join(rows))
    window.trajectory_tool.load_trajectory(formats.xyz_trajectory('\n'.join(turned) + '\n'), 'two orientations')
    window.trajectory_tool.set_trajectory_open(True, 'steps')
    app.processEvents()
    window.drawer.select(1)
    app.processEvents()
    shown = window.viewer.molecule
    assert shown.atoms == window.drawer.steps[1].geometry.atoms  # the coordinates of the file, as they are
    camera = window.viewer.camera()
    window.trajectory_tool.set_trajectory_open(False, keep=True)
    app.processEvents()
    assert window.molecule.atoms == shown.atoms or max(
        math.dist(a.position, b.position) for a, b in zip(window.molecule.atoms, shown.atoms)) < 1e-6
    assert window.viewer.camera()[1] == pytest.approx(camera[1])
    window.undo_geometry()
    assert window.molecule == own


def test_vectors_and_planes_on_the_model(window, app, monkeypatch):
    # a vector, a normal and a plane made from the selection, drawn on
    # the model, their angles, the list as text, kept with the tab
    from math import cos, radians, sin

    from azimuth.core import read_xyz

    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    errors = []
    monkeypatch.setattr(window, 'error', errors.append)
    ring = [(1.39 * cos(radians(60 * k)), 1.39 * sin(radians(60 * k)), 0.0) for k in range(6)]
    tilted = [(x, y * cos(radians(30)), y * sin(radians(30)) + 3.5) for x, y, _ in ring]
    window.load_molecule(read_xyz('12\nrings\n' + '\n'.join(f'C {x} {y} {z}' for x, y, z in ring + tilted)))
    menu = window.chem_menus['guides']
    assert [a.text() for a in menu.actions() if a.text()][:3] == [
        'Вектор между выделенными атомами', 'Нормаль к плоскости выделенных атомов', 'Плоскость через выделенные атомы']
    window.viewer.set_selection(list(range(6)))
    assert window.structure_tool.add_guide('plane')['atoms'] == tuple(range(6))
    window.viewer.set_selection(list(range(6, 12)))
    assert window.structure_tool.add_guide('normal')['kind'] == 'normal'
    window.viewer.set_selection([3, 0])
    assert window.structure_tool.add_guide('vector') == {'kind': 'vector', 'atoms': (3, 0)}
    window.viewer.set_selection([0])
    assert window.structure_tool.add_guide('vector') is None and len(window.viewer.guides) == 3  # one atom: nothing
    text = window.structure_tool.guide_angles_text()
    assert '1. плоскость C1–C6' in text and '3. вектор C4 → C1' in text
    assert 'Угол 1–2: 60.00°' in text and 'Угол 1–3: 0.00°' in text  # the tilted ring's normal; a vector in the plane
    assert not window.viewer.render_image(1, False).isNull()  # drawn with them
    assert window.structure_tool.edit_guides_text('плоскость 7-12\nвектор 1 4') == [
        {'kind': 'plane', 'atoms': tuple(range(6, 12))}, {'kind': 'vector', 'atoms': (0, 3)}]
    assert window.structure_tool.edit_guides_text('стрелка 1 2') is None and errors and len(window.viewer.guides) == 2
    from azimuth import defaults
    from modules.compass.chemistry import guides as made

    assert 'Стиль векторов и плоскостей…' in [a.text() for a in menu.actions()]
    window.chem_actions['guide_style'].trigger()  # its window
    app.processEvents()
    assert window.structure_tool._guide_style_box.isVisible()
    window.structure_tool._guide_style_box.reject()
    kept = {k: defaults.get(k) for k in window.structure_tool.GUIDE_STYLE}
    try:
        window.viewer.guides = [{'kind': 'normal', 'atoms': tuple(range(6))}]
        assert window.structure_tool.guide_style({'guide_normal_color': '#ff00ff', 'guide_width': 6,
                                                  'guide_normal_length': 3.0, 'guide_numbers': False})['guide_width'] == 6
        shape = made.geometry(window.viewer.guides[0], window.molecule)
        assert abs(sum((shape['end'][k] - shape['start'][k]) ** 2 for k in range(3)) ** 0.5 - 3.0) < 1e-9
        image = window.viewer.render_image(1, False).toImage()
        magenta = lambda c: c.red() > 200 and c.blue() > 200 and c.green() < 60  # noqa: E731
        seen = sum(magenta(image.pixelColor(x, y)) for x in range(0, image.width(), 2) for y in range(0, image.height(), 2))
        assert seen > 20  # the normal drawn in the colour chosen
        window.structure_tool.guide_style({'guide_normal_show': False})
        image = window.viewer.render_image(1, False).toImage()
        assert not any(magenta(image.pixelColor(x, y)) for x in range(0, image.width(), 2) for y in range(0, image.height(), 2))
        assert window.structure_tool.guide_style({'guide_plane_color': 'red'})['guide_plane_color'] == ''  # not a colour
    finally:
        window.structure_tool.guide_style(kept)
        window.viewer.guides = [{'kind': 'plane', 'atoms': tuple(range(6, 12))}, {'kind': 'vector', 'atoms': (0, 3)}]
    # kept with the tab; another structure takes them away
    window.new_document()
    assert window.viewer.guides == []
    window.switch_document(window.current_document - 1)
    assert len(window.viewer.guides) == 2
    window.structure_tool.clear_guides()
    assert window.viewer.guides == []


def test_own_display_scheme(window, app, tmp_path, monkeypatch):
    # one window, every change on the model at once, kept as a scheme, a file
    from azimuth.core import read_xyz
    from modules.compass.view import schemes

    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    errors = []
    monkeypatch.setattr(window, 'error', errors.append)
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0'))
    keys = ('display_schemes', 'start_scheme', 'bond_width', 'bond_color', 'atom_scale', 'palette', 'element_colors',
            'background', 'grid', 'show_bonds', 'multiple_bonds', 'atom_labels')
    saved = {k: window.preferences.value(k) for k in keys}
    before, own = window.scheme_tool.current_scheme(), dict(window.user_schemes)
    try:
        assert window.scheme_editor_action.text() == 'Свой вид…'
        editor = window.scheme_tool.open_scheme_editor()
        assert editor.scheme() == before and [editor.element.itemData(k) for k in (0, 1)] == ['H', 'O']  # the model's first
        editor.mode.setCurrentIndex(editor.mode.findData('sticks'))
        editor.bond_width.setValue(1.3)  # any width, not only the three of the menu
        editor.atom_scale.setValue(0.85)
        editor.background.setCurrentIndex(editor.background.findData('white'))
        editor.set_color('O', '#ff00aa')
        assert window.viewer.display_mode == 'sticks' and window.viewer.bond_width == 1.3
        assert window.viewer.atom_scale == 0.85 and window.viewer.background == 'white'
        assert window.viewer.palette['O'] == '#ff00aa' and editor.colors_list.count() == 1
        editor.start_box.setChecked(True)
        assert editor.save('Для статьи') == 'Для статьи' and window.scheme_tool.start_scheme() == 'Для статьи'
        assert schemes.same(window.user_schemes['Для статьи'], editor.scheme())
        target = tmp_path / 'mine.json'
        assert editor.export(str(target)) == len(window.user_schemes)
        # read back: a taken name gets « (2)»
        assert 'Для статьи (2)' in editor.import_file(str(target))
        bad = tmp_path / 'bad.json'
        bad.write_text('{}', encoding='utf-8')
        assert editor.import_file(str(bad)) is None and errors
        editor.set_color('O', None)
        assert 'O' not in editor.colors and window.viewer.palette['O'] != '#ff00aa'
        assert schemes.same(editor.revert(), before) and schemes.same(window.scheme_tool.current_scheme(), before)
        editor.close()
    finally:
        window.user_schemes = own
        for k, v in saved.items():
            if v is None:
                window.preferences.remove(k)
            else:
                window.preferences.setValue(k, v)
        window.scheme_tool.apply_scheme(before)


def test_protein_ribbon(window, app, monkeypatch):
    # ubiquitin of the PDB as a ribbon; the atoms of the chain hidden,
    # the water of the file stays; off again — the atoms back, no ribbon
    from pathlib import Path

    from modules.compass.chemistry.formats import read_pdb

    errors = []
    monkeypatch.setattr(window, 'error', errors.append)
    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    text = (Path(__file__).parents[1] / 'data' / 'protein' / '1ubq.pdb').read_text(encoding='utf-8')
    window.load_molecule(read_pdb(text))
    window.ribbon_action.setChecked(True)
    try:
        assert not errors and window.viewer.surface['kind'] == 'ribbon'
        hidden = window.viewer.hidden_atoms()
        waters = sum(1 for line in text.splitlines() if line.startswith('HETATM') and ' HOH ' in line)
        assert len(hidden) == len(window.molecule.atoms) - waters  # every atom of the chain, no water
        window.viewer.resize(500, 400)
        window.viewer.grab()
    finally:
        window.ribbon_action.setChecked(False)
    assert window.viewer.surface is None and not window.viewer.hidden_atoms()
    window.load_molecule(read_pdb('ATOM      1  O   HOH A   1       0.000   0.000   0.000  1.00  0.00           O\n'
                                  'ATOM      2  O   HOH A   2       3.000   0.000   0.000  1.00  0.00           O\nEND\n'))
    window.ribbon_action.setChecked(True)
    assert errors and not window.ribbon_action.isChecked()  # no chain: said, the switch off


def test_the_model_stays_when_the_drawer_closes_and_opens_at_once(window, app):
    # the drawer closed and opened again at once — the model ends where it was with the drawer open
    show_model(window, app)
    viewer = window.viewer
    viewer.set_inset(0, animate=False)
    start = viewer.pan.x()
    viewer.set_inset(200)  # opens: half of it to the right, smoothly
    viewer.set_inset(0)  # closed at once
    viewer.set_inset(200)  # and opened again
    motion = viewer._inset_motion
    if motion is not None:
        motion.setCurrentTime(motion.duration())
    app.processEvents()
    assert viewer.pan.x() == pytest.approx(start + 100, abs=0.5)
    viewer.set_inset(0, animate=False)


def test_the_axes_are_carried_when_allowed_and_put_back(window):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtTest import QTest

    viewer = window.viewer
    viewer.resize(600, 400)
    kept = window.preferences.value('axes_offset', ''), window.preferences.value('axes_movable', 'false')
    try:
        window.reset_axes_place()
        window.allow_axes_moving(False)
        window.axes_button.setChecked(True)
        window.toggle_axes()
        start = viewer.axes_origin()
        assert start == QPointF(600 - 52, 52) and not viewer.near_axes(start)  # not movable: the model is turned
        window.allow_axes_moving(True)
        assert viewer.near_axes(start)
        QTest.mousePress(viewer, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start.toPoint())
        QTest.mouseMove(viewer, QPoint(300, 200))
        QTest.mouseRelease(viewer, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(300, 200))
        assert abs(viewer.axes_origin().x() - 300) <= 1 and abs(viewer.axes_origin().y() - 200) <= 1
        assert window.preferences.value('axes_offset', '')  # kept
        moved = viewer.axes_offset
        viewer.axes_offset = None
        window.restore_axes_place()  # the next start
        assert viewer.axes_offset == moved and viewer.axes_movable
        window.reset_axes_place()
        assert viewer.axes_origin() == start and not window.preferences.value('axes_offset', '')
        # and moving them is off again (the owner, 2026-11-24): the axes no longer follow the mouse
        assert not viewer.axes_movable and not viewer.near_axes(start)
    finally:
        window.preferences.setValue('axes_offset', kept[0])
        window.preferences.setValue('axes_movable', kept[1])
        window.restore_axes_place()


def test_the_colour_picker_is_even_and_ok_is_blue(window):
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog, QDialog, QDialogButtonBox, QLineEdit, QPushButton, QVBoxLayout

    from azimuth.polish import blue_ok
    from modules.compass.actions.style_form import tidy_colour_dialog

    dialog = QColorDialog(QColor('#788897'), window)
    dialog.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
    tidy_colour_dialog(dialog)
    html = next(f for f in dialog.findChildren(QLineEdit) if f.maximumWidth() == f.minimumWidth())
    assert html.isHidden()  # «убери HTML»
    from modules.compass.actions.style_form import basic_colours

    assert QColorDialog.standardColor(0).rgb() == basic_colours()[0].rgb() and QColorDialog.standardColor(47).rgb() == basic_colours()[47].rgb()  # an HSL colour is kept as RGB
    assert basic_colours()[0].lightness() > basic_colours()[5].lightness()  # light at the top of a column
    # the field of hues takes the width of the right column
    from PySide6.QtWidgets import QSizePolicy, QWidget

    picker = next(w for w in dialog.findChildren(QWidget) if w.metaObject().className().endswith('QColorPicker'))
    assert picker.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
    # as in Chemcraft: the swatches first; «Выбрать вручную» opens the field of hues and the numbers beside them
    shower = next(w for w in dialog.findChildren(QWidget) if w.metaObject().className().endswith('QColorShower'))
    assert dialog.manual_part.isAncestorOf(shower) and dialog.manual_part.isAncestorOf(picker)
    from PySide6.QtWidgets import QGroupBox

    assert sorted(g.title() for g in dialog.findChildren(QGroupBox)) == sorted(['Основные цвета', 'Пользовательские цвета',
                                                                               'Свой цвет'])  # findChildren: the order
                                                                               # made # blocks in frames
    # the buttons are in the window (0.216.7x: in the column of the swatches, not a row of their own under everything)
    box = dialog.findChild(QDialogButtonBox)
    assert dialog.manual_part.isHidden() and box is not None and box.isVisibleTo(dialog)
    from PySide6.QtTest import QTest

    ok = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    dialog.show()
    QTest.qWait(30)
    ok_before = ok.mapTo(dialog, ok.rect().topLeft())
    size = dialog.size()
    dialog.manual_button.click()
    QTest.qWait(30)
    assert not dialog.manual_part.isHidden() and dialog.width() > size.width()
    assert abs(dialog.height() - size.height()) <= 2  # the height stays
    assert ok.mapTo(dialog, ok.rect().topLeft()) == ok_before  # OK and «Отмена» stay where they were
    dialog.manual_button.click()
    QTest.qWait(30)
    assert dialog.manual_part.isHidden() and dialog.size() == size  # the size of before
    dialog.hide()
    blue_ok(dialog)
    ok = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    assert ok.objectName() == 'primary'
    own = QDialog(window)
    layout = QVBoxLayout(own)
    plain, mine = QPushButton('Отмена'), QPushButton('OK')
    layout.addWidget(plain)
    layout.addWidget(mine)
    assert blue_ok(own) == [mine] and plain.objectName() != 'primary'
    dialog.deleteLater()
    own.deleteLater()


def test_the_own_colours_are_one_set_kept_between_starts(window):
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog

    from azimuth.settings import open_settings
    from modules.compass.actions.style_form import CUSTOM_KEY, keep_custom_colours, load_custom_colours

    kept = open_settings().value(CUSTOM_KEY, '')
    before = QColorDialog.customColor(0)
    try:
        QColorDialog.setCustomColor(0, QColor('#123456'))
        keep_custom_colours()
        QColorDialog.setCustomColor(0, QColor('#ffffff'))
        load_custom_colours()  # the next start
        assert QColorDialog.customColor(0).name() == '#123456'
    finally:
        QColorDialog.setCustomColor(0, before)
        open_settings().setValue(CUSTOM_KEY, kept)


def test_the_field_of_vtk_takes_the_theme_at_once(window, monkeypatch):
    # the owner, 2026-11-29: «поле в компасе при переключении темы переключается с задержкой» — the picture of VTK was
    # made at the next turn of the event loop, after the window had been grabbed for the wipe of the theme
    made = []

    class Native:
        active = True

        def refresh(self):
            made.append(window.viewer.dark)

        def schedule(self):
            pass

    monkeypatch.setattr(window.viewer, '_native', Native(), raising=False)
    theme = window.theme.currentIndex()
    try:
        window.theme.setCurrentIndex(1 - theme)
        assert made and made[-1] == (1 - theme == 1)  # made at once, in the new theme
    finally:
        window.viewer._native = None
        window.theme.setCurrentIndex(theme)


def test_stereochemistry_report_labels_and_the_warning_of_an_edit(window, app, monkeypatch):
    # «Инструменты → Стереохимия → Стереохимия (R/S, E/Z)…»: the report and the centres selected; «Вид → Стереодескрипторы»: the
    # labels drawn on the model; an edit that turns a centre over (a mirror image) is said in the notice
    from PySide6.QtWidgets import QTextBrowser, QToolButton

    from azimuth.core import Atom, Molecule

    def chfclbr(sign):
        corners = ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))
        return Molecule('CHFClBr', (Atom('C', 0.0, 0.0, 0.0), *(
            Atom(s, 0.6 * x * sign, 0.6 * y, 0.6 * z) for s, (x, y, z) in zip(('H', 'F', 'Cl', 'Br'), corners))),
                        ((0, 1, 1), (0, 2, 1), (0, 3, 1), (0, 4, 1)))

    window.load_molecule(chfclbr(1.0))
    found = window.structure_tool.show_stereo()
    assert set(found.centres) == {0} and set(window.viewer.selected) == {0}
    text = window._report_box.findChild(QTextBrowser).toPlainText()
    note = window._report_box.findChild(QToolButton, 'helpButton').help
    assert 'Стереоцентры (1)' in text and 'RDKit' in note and 'RDKit' not in text  # the note behind «?» (0.365.0)
    window._report_box.close()
    assert window.chem_actions['stereo'].text() == 'Стереохимия (R/S, E/Z)…'
    window.stereo_action.setChecked(True)
    window.toggle_stereo()
    assert window.viewer.show_stereo and window.viewer.stereo_labels().centres == found.centres
    window.viewer.grab()  # drawn without an error
    window.stereo_action.setChecked(False)
    window.toggle_stereo()
    said = []
    monkeypatch.setattr(window, 'notify', lambda text, ms=8000: said.append(text))
    window.model_menu_tool.edit_structure(chfclbr(-1.0), 'Оптимизировано.')
    assert said and '⚠ Конфигурация изменилась: C1' in said[-1] and said[-1].startswith('Оптимизировано.')


def test_a_large_structure_is_drawn_as_lines(window, app, monkeypatch):
    # 0.332.0: from LINES_FROM atoms the model is lines (no spheres, labels or hydrogen bonds) with a note
    from PySide6.QtGui import QColor

    from azimuth.core import Atom, Molecule
    from modules.compass.view import viewer_paint

    atoms = []
    for k in range(4):
        atoms += [Atom('O', 3.1 * k, 0, 0), Atom('H', 3.1 * k + 0.96, 0, 0), Atom('H', 3.1 * k - 0.24, 0.93, 0)]
    atoms.append(Atom('Na', 0, 5, 0))  # no bonds: a dot
    window.load_molecule(Molecule('water', tuple(atoms)))
    called = []
    monkeypatch.setattr(viewer_paint, 'draw_model', lambda *a: called.append('spheres'))
    window.viewer.resize(500, 400)
    window.viewer.grab()
    assert called == ['spheres']
    monkeypatch.setattr(viewer_paint, 'LINES_FROM', 10)
    called.clear()
    picture = window.viewer.grab().toImage()
    assert called == [] and viewer_paint.is_big(window.viewer)
    oxygen = QColor(window.viewer.palette['O'])
    reddish = [(x, y) for x in range(500) for y in range(400)
               if abs(picture.pixelColor(x, y).red() - oxygen.red()) < 8
               and abs(picture.pixelColor(x, y).green() - oxygen.green()) < 8]
    assert reddish  # the O ends of the bonds drawn as lines in the colour of O
