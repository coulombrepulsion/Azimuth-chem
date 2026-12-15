"""The Cartesian frame in which the symmetry axes of a lattice lie along x, y, z — for Quantum ESPRESSO.

§1 THEORY
    pw.x looks for the symmetry of a crystal among fixed Cartesian matrices only: the 24 rotations of the cube about
    x, y, z and its diagonals, the rotations of the hexagonal lattice about z and its twofold axes in the plane xy
    (set_sym_bl), each with the inversion. Azimuth lays every cell with a along x and b in the plane xy (crystal.Cell).
    A conventional cubic, tetragonal, orthorhombic or hexagonal cell then has its axes where pw.x looks; a primitive
    cell of a centred lattice does not: of the 48 operations of face-centred cubic silicon pw.x found 12 and took
    two to four times the k-points (the owner, 2026-12-15). The energy is the same; the run is longer.
§2 ALGORITHM
    The rotations of the lattice: the integer matrices W (entries −1, 0, 1) that keep the metric A·Aᵀ of the rows A;
    in Cartesian axes R = (A⁻¹·W·A)ᵀ, an improper one taken with the inversion. Each has an axis and an order 2, 3, 4
    or 6. The frame: three fourfold axes — x, y, z (cubic); else a sixfold or a threefold axis — z, a twofold axis
    across it — x (hexagonal, rhombohedral); else one fourfold axis — z, a twofold across it — x (tetragonal); else
    three twofold axes — x, y, z (orthorhombic); else one twofold axis — the nearest of x, y, z (monoclinic). Of the
    equal choices the one nearest to the frame as it is. A lattice whose rotations pw.x already finds is left alone:
    the input of a conventional cell is the same as before.
§3 APPLICATIONS
    modules/sextant/qe_inputs.pw_input: CELL_PARAMETERS. The atoms are written in crystal coordinates and do not
    change; what a run prints in Cartesian axes (the modes of dynmat.x) is in the frame of its CELL_PARAMETERS, read by
    qe.input_cell.
§4 SPECIFICATION
    aligned(rows) -> (rows in the new frame, 3 × 3 rotation F: v' = F·v); found(rows) -> (how many of the proper
    rotations of the lattice pw.x would find, how many there are).
§7 TESTS
    tests/sextant/test_lattice_frame.py.
"""

from itertools import product

import numpy as np

TOLERANCE = 1e-4


def lattice_rotations(rows):
    """The proper rotations of the lattice in Cartesian axes (the identity too)."""
    a = np.asarray(rows, float)
    metric = a @ a.T
    scale = float(np.trace(metric)) / 3
    w = np.array(list(product((-1, 0, 1), repeat=9)), float).reshape(-1, 3, 3)
    w = w[np.abs(np.abs(np.linalg.det(w)) - 1) < 1e-9]
    kept = w[np.abs(w @ metric @ np.transpose(w, (0, 2, 1)) - metric).max(axis=(1, 2)) < TOLERANCE * scale]
    inverse = np.linalg.inv(a)
    found_ = []
    for m in kept:
        r = (inverse @ m @ a).T
        if np.linalg.det(r) < 0:
            r = -r
        if not any(np.abs(r - q).max() < 1e-6 for q in found_):
            found_.append(r)
    return found_


def _axis(r):
    """(unit axis, order) of a proper rotation; (None, 1) of the identity."""
    cosine = (np.trace(r) - 1) / 2
    order = {1.0: 1, -1.0: 2, -0.5: 3, 0.0: 4, 0.5: 6}.get(round(float(cosine) * 2) / 2)
    if order in (None, 1):
        return None, 1
    values, vectors = np.linalg.eig(r)
    axis = np.real(vectors[:, int(np.argmin(np.abs(values - 1)))])
    return axis / np.linalg.norm(axis), order


def _hexagonal(r):
    """A rotation of the hexagonal set of pw.x: about z by 60°·k, or a twofold axis in the plane xy at 30°·k from x."""
    axis, order = _axis(r)
    if axis is None:
        return True
    if abs(abs(axis[2]) - 1) < 1e-5:
        return order in (2, 3, 6)
    if order == 2 and abs(axis[2]) < 1e-5:
        angle = float(np.degrees(np.arctan2(axis[1], axis[0]))) % 30
        return min(angle, 30 - angle) < 1e-3
    return False


def _cubic(r):
    """A rotation of the cube about x, y, z: a matrix of 0 and ±1."""
    return bool(np.abs(np.abs(r) - np.round(np.abs(r))).max() < 1e-6)


def found(rows):
    """(how many proper rotations of the lattice pw.x would find in this frame, how many there are)."""
    rotations = lattice_rotations(rows)
    return sum(1 for r in rotations if _cubic(r) or _hexagonal(r)), len(rotations)


def _distinct(axes):
    kept = []
    for v in axes:
        if not any(abs(abs(float(v @ u)) - 1) < 1e-5 for u in kept):
            kept.append(v)
    return kept


def _nearest(frames):
    """Of the frames (rows x, y, z) the right-handed one nearest to the axes as they are."""
    best = None
    for f in frames:
        f = np.array(f, float)
        if np.linalg.det(f) < 0:
            f[1] = -f[1]
        for sx, sz in product((1, -1), repeat=2):  # the same axes the other way; y follows
            g = np.array([sx * f[0], sx * sz * f[1], sz * f[2]])
            if best is None or np.trace(g) > np.trace(best) + 1e-9:
                best = g
    return best


def frame(rows):
    """The rotation F (its rows — the new x, y, z in the old axes); the identity when nothing is to be gained."""
    rotations = lattice_rotations(rows)
    if all(_cubic(r) or _hexagonal(r) for r in rotations):
        return np.eye(3)
    by_order = {2: [], 3: [], 4: [], 6: []}
    for r in rotations:
        axis, order = _axis(r)
        if axis is not None:
            by_order[order].append(axis)
    four, six, three = (_distinct(by_order[n]) for n in (4, 6, 3))
    two = _distinct(by_order[2] + four + six)  # a fourfold or a sixfold axis is a twofold one too
    frames = []
    if len(four) >= 3:
        frames = [(four[i], four[j], four[k]) for i, j, k in product(range(len(four)), repeat=3) if len({i, j, k}) == 3]
    elif six or len(three) == 1 or len(four) == 1:
        z = (six or four or three)[0]
        frames = [(x, np.cross(z, x), z) for x in two if abs(float(x @ z)) < 1e-5]
    else:
        frames = [(u, v, w) for u in two for v in two for w in two
                  if abs(float(u @ v)) < 1e-5 and abs(float(u @ w)) < 1e-5 and abs(float(v @ w)) < 1e-5]
        if not frames and two:
            z = two[0]
            k = int(np.argmax(np.abs(z)))  # the Cartesian axis nearest to the twofold one
            z = z if z[k] >= 0 else -z
            target = np.zeros(3)
            target[k] = 1.0
            v = np.cross(z, target)
            s, c = float(np.linalg.norm(v)), float(z @ target)
            if s < 1e-9:
                return np.eye(3)
            u = v / s
            kx = np.array([[0, -u[2], u[1]], [u[2], 0, -u[0]], [-u[1], u[0], 0]])
            return np.eye(3) + s * kx + (1 - c) * kx @ kx  # Rodrigues: the twofold axis onto the Cartesian one
    chosen = _nearest(frames) if frames else None
    return chosen if chosen is not None else np.eye(3)


def aligned(rows):
    """(the rows of the cell in the frame of pw.x, the rotation F); the rows as given and the identity when the frame
    is right already or a new one would find no more."""
    a = np.asarray(rows, float)
    f = frame(a)
    if np.allclose(f, np.eye(3), atol=1e-9):
        return a, np.eye(3)
    # the axes of a cell given with rounded lengths and angles are not across each other to the last digit: the
    # nearest rotation, so that the lengths and the angles of the cell stay as they are
    u, _, vt = np.linalg.svd(f)
    f = u @ vt
    turned = a @ f.T
    if found(turned)[0] <= found(a)[0]:
        return a, np.eye(3)
    turned[np.abs(turned) < 1e-10] = 0.0
    return turned, f
