"""The Bravais lattice of a cell written without its symmetry (group P 1) — for the path through the Brillouin zone.

§1 THEORY
    The Brillouin zone and its points of high symmetry belong to the lattice, not to the group written in the file. A
    primitive cell of face-centred cubic silicon saved as «P 1» is still an fcc lattice: its zone is the truncated
    octahedron with X, L, W, K. Taken for a triclinic cell it got the path Γ–(½,0,0), Γ–(0,½,0), Γ–(0,0,½) labelled X,
    Y, Z — three points L of the fcc zone; the real X = (½, 0, ½) was not on the path (the owner, 2026-12-15).
§2 ALGORITHM
    The proper rotations of the lattice (lattice_frame.lattice_rotations: the integer matrices that keep the metric)
    and their axes. 24 rotations — cubic: the conventional edges are the shortest lattice vectors along the three
    fourfold axes; 8 — tetragonal: c along the fourfold axis, a along the twofold axes across it that hold the shorter
    lattice vectors, b — a turned by 90°; 12 — hexagonal: c along the sixfold axis, a along the shortest twofold axis
    across it, b — a turned by 120°; 4 — orthorhombic: the shortest vectors along the three twofold axes, in the order
    of the nearest edges of the cell. The centring by the volume V(conventional)/V(cell): 1 — P, 2 — I, 4 — F. The
    cell is taken as a primitive cell of its lattice: a translation between its own atoms (a supercell, a
    conventional cell saved as P 1) is not looked for — the path is that of the cell as it is computed.
§3 APPLICATIONS
    modules/sextant/qe_paths.path (bands and phonons of Quantum ESPRESSO, GPAW, MACE; the MCP server).
§4 SPECIFICATION
    conventional(rows) -> None | (kind 'cP' | 'cF' | 'cI' | 'tP' | 'tI' | 'hP' | 'oP', rows of the conventional cell,
    right-handed); None for a lattice with no path of its own here (rhombohedral, centred orthorhombic, monoclinic,
    triclinic).
§7 TESTS
    tests/sextant/test_lattice_kind.py.
"""

from itertools import product

import numpy as np

from modules.compass.chemistry.lattice_frame import _axis, _distinct, lattice_rotations

REACH = 3  # the integer combinations of the edges looked through for a lattice vector along an axis


def _along(rows, axis):
    """The shortest lattice vector along the unit axis (its sense), or None within REACH."""
    best = None
    for n in product(range(-REACH, REACH + 1), repeat=3):
        if not any(n):
            continue
        v = np.array(n, float) @ rows
        length = float(np.linalg.norm(v))
        if float(np.linalg.norm(np.cross(v, axis))) < 1e-4 * length and float(v @ axis) > 0:
            if best is None or length < float(np.linalg.norm(best)) - 1e-9:
                best = v
    return best


def _rotation(axis, degrees):
    t = np.radians(degrees)
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]], float)
    return np.eye(3) + np.sin(t) * k + (1 - np.cos(t)) * (k @ k)


def _whole(kind, cell, rows, centrings):
    if any(v is None for v in cell):
        return None
    cell = np.array(cell, float)
    if np.linalg.det(cell) < 0:
        cell[2] = -cell[2]
    ratio = abs(float(np.linalg.det(cell))) / abs(float(np.linalg.det(rows)))
    letter = centrings.get(round(ratio)) if abs(ratio - round(ratio)) < 1e-3 else None
    return (kind + letter, cell) if letter else None


def conventional(rows):
    rows = np.asarray(rows, float)
    rotations = lattice_rotations(rows)
    axes = {2: [], 3: [], 4: [], 6: []}
    for r in rotations:
        axis, order = _axis(r)
        if axis is not None and order in axes:
            axes[order].append(axis)
    axes = {order: _distinct(found) for order, found in axes.items()}
    count = len(rotations)
    if count == 24 and len(axes[4]) == 3:
        order = sorted(axes[4], key=lambda u: int(np.argmax(np.abs(u))))  # the axis nearest to x first
        return _whole('c', [_along(rows, u if u[int(np.argmax(np.abs(u)))] > 0 else -u) for u in order], rows,
                      {1: 'P', 2: 'I', 4: 'F'})
    if count == 8 and len(axes[4]) == 1:
        c = axes[4][0]
        across = [v for v in (_along(rows, u) for u in axes[2] if abs(float(u @ c)) < 1e-5) if v is not None]
        if not across:
            return None
        a = min(across, key=lambda v: float(np.linalg.norm(v)))
        return _whole('t', [a, _rotation(c, 90) @ a, _along(rows, c)], rows, {1: 'P', 2: 'I'})
    if count == 12 and len(axes[6]) == 1:
        c = axes[6][0]
        across = [v for v in (_along(rows, u) for u in axes[2] if abs(float(u @ c)) < 1e-5) if v is not None]
        if not across:
            return None
        a = min(across, key=lambda v: float(np.linalg.norm(v)))
        return _whole('h', [a, _rotation(c, 120) @ a, _along(rows, c)], rows, {1: 'P'})
    if count == 4 and len(axes[2]) == 3:
        left, cell = list(axes[2]), []
        for edge in rows:  # the axis nearest to each edge of the cell, in the order a, b, c
            u = max(left, key=lambda w: abs(float(w @ edge)))
            left = [w for w in left if w is not u]
            cell.append(_along(rows, u if float(u @ edge) > 0 else -u))
        return _whole('o', cell, rows, {1: 'P'})
    return None
