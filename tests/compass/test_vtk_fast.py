"""0.286.1: the VTK view of Compass with a large molecule — the actors kept from frame to frame, coarse spheres and
tubes while the view moves, the time of slow movements written to slow.log."""

import pytest

pytest.importorskip('vtkmodules')

from modules.compass.view import vtk_model  # noqa: E402


def scene(n=40):
    spheres = [(10.0 * i, 20.0, 0.0, 6.0, (200, 50, 50)) for i in range(n)]
    rods = [((10.0 * i, 20.0, 0.0), (10.0 * (i + 1), 20.0, 0.0), 2.0, (200, 50, 50), (60, 60, 200), (0.5, 0.5))
            for i in range(n - 1)]
    return spheres, rods


def test_the_actors_are_kept_and_take_the_new_data():
    keep = vtk_model.SceneActors()
    spheres, rods = scene()
    first = keep.update(spheres, rods, 100)
    moved = [(x + 1.0, y, z, r, c) for x, y, z, r, c in spheres]
    second = keep.update(moved, rods, 100)
    assert [id(a) for a in first] == [id(a) for a in second]  # the same two actors, not made anew
    data = second[0].GetMapper().GetInput()
    assert data.GetNumberOfPoints() == len(spheres) and data.GetPoint(0)[0] == pytest.approx(1.0)
    second[1].GetMapper().Update()
    assert second[1].GetMapper().GetInput().GetNumberOfPoints() > 0
    assert keep.update([], [], 100) == []


def test_a_moving_view_draws_coarser_spheres_and_tubes():
    keep = vtk_model.SceneActors()
    spheres, rods = scene()
    kit = vtk_model.kit()

    def triangles(actors):
        sphere = actors[0].GetMapper().GetInputConnection(1, 0).GetProducer()
        sphere.Update()
        actors[1].GetMapper().Update()
        return sphere.GetOutput().GetNumberOfPolys(), actors[1].tube.GetNumberOfSides()

    still = triangles(keep.update(spheres, rods, 100, fast=False))
    moving = triangles(keep.update(spheres, rods, 100, fast=True))
    assert still[1] == vtk_model.TUBE_SIDES and moving[1] == vtk_model.FAST_TUBE_SIDES
    assert moving[0] * 4 < still[0]  # 20 × 14 against 48 × 32
    assert kit['sphere'] is not kit['fast_sphere']
    assert triangles(keep.update(spheres, rods, 100, fast=False)) == still  # back to the full ones


def test_a_slow_movement_is_written_down(monkeypatch, tmp_path):
    from azimuth import crash_report
    from modules.compass.view.frame_watch import FrameWatch

    monkeypatch.setattr(crash_report, 'log_dir', lambda: tmp_path)
    now = [0.0]
    watch = FrameWatch()
    watch.clock = lambda: now[0]
    for _ in range(11):  # eleven frames of a drag, 0.125 s apart: 8 frames a second
        watch.frame(True, 492, 'VTK в окне')
        watch.part('сцена', 0.030)
        watch.part('OpenGL', 0.040)
        now[0] += 0.125
    assert watch.rate() == pytest.approx(8.0)
    assert watch.report() == ('Компас · VTK в окне: 492 атомов, кадров 11, 8.0 кадра/с, рисование кадра 70 мс '
                              '(сцена 30, OpenGL 40)')
    watch.frame(False, 492, 'VTK в окне')  # the movement ended: the full frame
    text = (tmp_path / 'slow.log').read_text(encoding='utf-8')
    assert 'Компас · VTK в окне: 492 атомов, кадров 11, 8.0 кадра/с' in text

    quick = FrameWatch()
    quick.clock = lambda: now[0]
    for _ in range(30):  # 50 frames a second, 5 ms each: not written
        quick.frame(True, 10, 'встроенная графика')
        quick.part('рисование', 0.005)
        now[0] += 0.02
    quick.frame(False, 10, 'встроенная графика')
    assert (tmp_path / 'slow.log').read_text(encoding='utf-8') == text

    # fast drawing but few frames a second (the time goes between the frames): slow too
    sparse = FrameWatch()
    sparse.clock = lambda: now[0]
    for _ in range(5):
        sparse.frame(True, 492, 'VTK в окне')
        sparse.part('сцена', 0.010)
        now[0] += 0.2
    assert sparse.slow()


def test_the_fit_of_the_camera_is_computed_once_for_a_structure(monkeypatch):
    # 0.286.2: the cover of the ornament asked camera() for every atom, and camera() measured every atom — O(n²) a
    # frame, 320 ms for 492 atoms; the centre and the spread are kept for the structure now
    from PySide6.QtWidgets import QApplication

    from azimuth.core import Atom, Molecule
    from modules.compass.view import viewer
    from modules.compass.view.viewer import MoleculeView

    QApplication.instance() or QApplication([])
    view = MoleculeView()
    view.resize(600, 400)
    atoms = tuple(Atom('C', 1.5 * i, 0.3 * (i % 3), 0.0) for i in range(60))
    view.set_molecule(Molecule('chain', atoms))
    measured = []
    real = viewer.dist
    monkeypatch.setattr(viewer, 'dist', lambda a, b: measured.append(1) or real(a, b))
    first = view.camera()
    for k in range(len(atoms)):
        view.atom_radius(k)
    assert len(measured) == len(atoms)  # one measuring of the structure, not one per atom
    assert view.camera() == first
    view.set_molecule(Molecule('shorter', atoms[:30]))
    assert view.camera() != first and len(measured) == len(atoms) + 30  # a new structure — measured again
    view.display_mode = 'spacefill'
    view.camera()
    assert len(measured) == len(atoms) + 60  # the radii of spacefill change the spread
    view.close()
