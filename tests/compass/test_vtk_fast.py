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
    from modules.compass.view.vtk_view import FrameWatch

    monkeypatch.setattr(crash_report, 'log_dir', lambda: tmp_path)
    watch = FrameWatch(None)
    for _ in range(10):  # ten frames of a drag: 30 + 20 + 40 + 25 ms
        watch.cpu(0.030, 0.020, 492, True)
        watch.gl(0.040)
        watch.overlay(0.025)
    assert watch.report().startswith('Компас · VTK: 492 атомов, кадров 10, кадр 115 мс')
    watch.cpu(0.001, 0.001, 492, False)  # the movement ended: the full frame
    text = (tmp_path / 'slow.log').read_text(encoding='utf-8')
    assert 'кадр 115 мс (сцена 30, объекты VTK 20, OpenGL 40, слой подписей 25)' in text
    quick = FrameWatch(None)
    quick.cpu(0.005, 0.005, 10, True)
    quick.gl(0.005)
    quick.cpu(0.005, 0.005, 10, False)
    assert (tmp_path / 'slow.log').read_text(encoding='utf-8') == text  # a quick one is not written
