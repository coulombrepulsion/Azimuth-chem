"""The coarse surface of a moving view (viewer_surface.coarse_mesh, 0.309.3) — the owner, 2026-12-04: «при движении
молекулы с орбиталью появляются какие-то артефакты на орбитали»: the share of fine triangles grown over each other
gave spots; the coarse surface is whole."""

from types import SimpleNamespace

import numpy as np

from modules.compass.view.viewer_surface import SURFACE_MOVING, coarse_mesh, moving_meshes


def sphere(levels=5, radius=2.0):
    t = (1 + 5 ** 0.5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
         (8, 6, 7), (9, 8, 1)]
    v = [np.array(p, float) / np.linalg.norm(p) for p in v]
    for _ in range(levels):
        middle, faces = {}, []

        def mid(i, j):
            key = (min(i, j), max(i, j))
            if key not in middle:
                p = v[i] + v[j]
                v.append(p / np.linalg.norm(p))
                middle[key] = len(v) - 1
            return middle[key]

        for a, b, c in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            faces += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = faces
    vertices = np.array(v) * radius
    return SimpleNamespace(vertices=vertices, triangles=np.array(f), colors=np.tile((0.2, 0.4, 0.9), (len(v), 1)),
                           color='#3366e6')


def area(mesh):
    v, t = np.asarray(mesh.vertices), np.asarray(mesh.triangles)
    return 0.5 * np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1).sum()


def test_the_coarse_surface_is_whole_and_of_about_the_number_asked():
    fine = sphere()
    assert len(fine.triangles) == 20480
    coarse = coarse_mesh(fine, SURFACE_MOVING)
    assert 0.4 * SURFACE_MOVING < len(coarse.triangles) < 1.6 * SURFACE_MOVING
    # whole: (almost) every edge between two triangles — the grown share left holes
    edges = np.sort(np.concatenate([coarse.triangles[:, [0, 1]], coarse.triangles[:, [1, 2]],
                                    coarse.triangles[:, [2, 0]]]), axis=1)
    _, seen = np.unique(edges, axis=0, return_counts=True)
    assert (seen == 1).mean() < 0.02
    assert abs(area(coarse) / area(fine) - 1) < 0.05  # the same sphere, no folds over each other
    assert coarse.colors.shape == (len(coarse.vertices), 3)


def test_a_small_surface_stays_as_it_is_and_the_coarse_one_is_kept():
    small = sphere(levels=2)
    assert coarse_mesh(small, SURFACE_MOVING) is small
    surface = {'meshes': [sphere(), sphere(levels=4)]}
    first = moving_meshes(surface)
    assert moving_meshes(surface) is first  # made once per surface
    assert sum(len(m.triangles) for m in first) < 1.6 * SURFACE_MOVING
