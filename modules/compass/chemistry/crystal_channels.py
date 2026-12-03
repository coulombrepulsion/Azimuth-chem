"""Channels for a moving ion: the largest sphere in a crystal and the largest sphere that passes through it along a,
b, c (as the channels of ToposPro and Di, Df of Zeo++).

§1 THEORY
    An ion migrates through a crystal where its sphere passes between the spheres of the framework atoms. The gap of a
    point g = min over the atoms (|r − R| − r_atom) is the radius of the largest sphere centred there. Di = 2·max g —
    the diameter of the largest sphere included anywhere (the largest cavity); Df along an axis — the diameter of the
    largest sphere that can travel through the whole crystal along it: 2·max over the paths along the axis of min g on
    the path, the bottleneck (the «window» between cavities). An ion of radius r passes along the axis when r ≤ Df/2.
    (Willems, Rycroft et al., Micropor. Mesopor. Mater. 149, 134 (2012); Blatov, Ilyushin et al., Acta Cryst. B 62,
    1010 (2006) — the same idea through Voronoi polyhedra.) The ion itself is not part of the framework: the atoms of
    the moving element are taken out (Li of a Li-ion cathode). Radii — van der Waals (Bondi) or ionic (Shannon, by
    formal oxidation states and coordination, crystal_energetics) — ionic radii suit ionic conductors.
    Oracle: atoms of radius R at the nodes of a cube of edge a — Di/2 = a√3/2 − R at the body centre, Df/2 = a/√2 − R
    along each edge (the bottleneck at the centre of a face).
§2 ALGORITHM
    The gaps on a periodic grid (crystal_voids._grid, _gaps). The nodes are added in the order of their gap from the
    largest; each joins the parts of its added neighbours (6 neighbours, across the faces of the grid with a step of
    the lattice) in a union–find that keeps the lattice offset of each node from the root of its part. A join of a part
    with itself with an offset ≠ 0 is a cycle through the next cell: the gap of the node being added is then Df/2 along
    the axes of the offset met for the first time. On the grid the values are exact at the nodes; the grid of n even
    nodes per edge contains the centres of the cell, of its faces and edges.
§4 SPECIFICATION
    channels(crystal, mobile=(), ionic=False, step=0.2) -> Channels(di, at (fractional), df {'a': Å | None, …},
        radii {symbol: Å}, step); passes(found, r) -> axes along which a sphere of radius r passes ('' none).
    ion_radius(crystal, symbol) -> the Shannon radius of the ion in this crystal, or None.
    reachable(found, r) -> 0/1 field of the grid: where the centre of the ion can be on a path through the crystal
        (for the surface on the model, channels_window.show_on_model).
§7 TESTS tests/compass/test_crystal_channels.py.
§8' ROBUSTNESS / ERRORS
    ValueError: no framework atoms left; ionic radii without formal oxidation states (a molecular crystal) or for an
    element missing from Shannon's table.
"""

from dataclasses import dataclass

import numpy as np

from azimuth.i18n import tr
from modules.compass.chemistry import crystal_voids as cv


@dataclass(frozen=True)
class Channels:
    di: float  # Å, diameter of the largest included sphere
    at: tuple  # its centre, fractional
    df: dict  # {'a': Å diameter of the largest sphere passing along a, or None}
    radii: dict  # {symbol: radius used, Å}
    step: float
    gaps: object = None  # the gaps on the grid (n₁, n₂, n₃), Å


def _ionic(crystal):
    from modules.compass.chemistry import crystal_energetics as ce

    states = ce.oxidation_states(crystal)
    atoms, shells = ce._coordination(crystal, states)
    numbers = {}
    for i, atom in enumerate(atoms):
        numbers.setdefault(atom[0], []).append(len(shells.get(i, [])))
    out = {}
    for symbol, cns in numbers.items():
        found = ce.shannon(symbol, states[symbol], max(set(cns), key=cns.count))
        if not found:
            raise ValueError(tr('Нет ионного радиуса Шеннона для {}.').format(ce.ion_name(symbol, states[symbol])))
        out[symbol] = found[0]
    return out


def ion_radius(crystal, symbol):
    try:
        return _ionic(crystal).get(symbol)
    except ValueError:
        return None


def _find(parent, offset, i):
    """The root of i; offset[i] becomes the lattice offset of i from the root (path compression)."""
    path = []
    while parent[i] != i:
        path.append(i)
        i = parent[i]
    total = (0, 0, 0)
    for j in reversed(path):  # nearest the root first: its offset to the root is the sum along the path
        o = offset[j]
        total = (total[0] + o[0], total[1] + o[1], total[2] + o[2])
        offset[j] = total
        parent[j] = i
    return i


def _bottlenecks(gaps):
    """{axis index: the gap at which a part of the grid first joins itself through the next cell along it}."""
    n = gaps.shape
    flat = gaps.ravel()
    values = flat.tolist()
    parent = list(range(flat.size))
    offset = [(0, 0, 0)] * flat.size
    active = [False] * flat.size
    found = {}
    s0, s1 = n[1] * n[2], n[2]
    moves = []
    for axis in range(3):
        for sign in (1, -1):
            moves.append((axis, sign, tuple(sign if a == axis else 0 for a in range(3))))
    for node in np.argsort(-flat, kind='stable').tolist():
        active[node] = True
        index = [node // s0, (node // s1) % n[1], node % n[2]]
        for axis, sign, unit in moves:
            k = index.copy()
            k[axis] += sign
            step = (0, 0, 0)
            if k[axis] == n[axis] or k[axis] < 0:
                k[axis] %= n[axis]
                step = unit
            other = k[0] * s0 + k[1] * s1 + k[2]
            if not active[other]:
                continue
            ru, rv = _find(parent, offset, node), _find(parent, offset, other)
            ou = offset[node] if node != ru else (0, 0, 0)
            ov = offset[other] if other != rv else (0, 0, 0)
            rel = (ou[0] + step[0] - ov[0], ou[1] + step[1] - ov[1], ou[2] + step[2] - ov[2])
            if ru != rv:  # other = node + step: rv sits at ou + step − ov from ru
                parent[rv] = ru
                offset[rv] = rel
            else:
                for a in range(3):
                    if rel[a] != 0 and a not in found:
                        found[a] = values[node]
        if len(found) == 3:
            break
    return found


def channels(crystal, mobile=(), ionic=False, step=0.2):
    from modules.compass.chemistry import crystal as cr
    from modules.spectrum.analysis.contacts import VDW

    if not 0.05 <= step <= 1.0:
        raise ValueError('a grid step of 0.05–1 Å')
    mobile = {m.strip().capitalize() for m in mobile if m and m.strip()}
    part = cr.main_part(crystal)
    table = _ionic(part) if ionic else None
    atoms = [a for a in cr.unit_cell(part) if a[0] != 'X' and a[0] not in mobile]
    if not atoms:
        raise ValueError(tr('Без подвижных ионов в ячейке не осталось атомов каркаса.'))
    radii = {a[0]: (table[a[0]] if ionic else VDW.get(a[0], cv.DEFAULT_RADIUS)) for a in atoms}
    rows = np.array(part.cell.vectors(), dtype=float)
    n, step = cv._grid(rows, step)
    n = [k + k % 2 for k in n]  # even: the centres of the faces and of the cell are nodes
    f = np.stack(np.meshgrid(*[np.arange(k) / k for k in n], indexing='ij'), axis=-1).reshape(-1, 3)
    reach = max(radii.values()) + 0.5 * float(np.linalg.norm(rows.sum(axis=0))) + 1.0
    gaps = cv._gaps(atoms, rows, f @ rows, reach, [radii[a[0]] for a in atoms]).reshape(n)
    best = int(np.argmax(gaps))
    at = tuple(float(x) for x in f[best])
    found = _bottlenecks(gaps)
    df = {'abc'[a]: (2 * found[a] if a in found and found[a] > 0 else None) for a in range(3)}
    return Channels(float(2 * gaps.ravel()[best]), at, df, radii, step, gaps)


def passes(found, r):
    return ''.join(axis for axis in 'abc' if found.df[axis] is not None and found.df[axis] / 2 >= r - 1e-9)


def reachable(found, r):
    """The nodes of the grid where the centre of a sphere of radius r can be and from which it goes on through the
    whole crystal (a part of {g ≥ r} that joins itself through the next cell): a 0/1 field (n₁, n₂, n₃); the cavities
    the sphere cannot leave are not in it."""
    gaps = found.gaps
    n = gaps.shape
    flat = gaps.ravel()
    inside = flat >= r - 1e-9
    parent = list(range(flat.size))
    offset = [(0, 0, 0)] * flat.size
    channel = set()
    s0, s1 = n[1] * n[2], n[2]
    for node in np.nonzero(inside)[0].tolist():
        index = [node // s0, (node // s1) % n[1], node % n[2]]
        for axis in range(3):  # the neighbours ahead (+1); those behind joined this node when they were met
            k = index.copy()
            k[axis] += 1
            step = (0, 0, 0)
            if k[axis] == n[axis]:
                k[axis] = 0
                step = tuple(1 if a == axis else 0 for a in range(3))
            other = k[0] * s0 + k[1] * s1 + k[2]
            if not inside[other]:
                continue
            ru, rv = _find(parent, offset, node), _find(parent, offset, other)
            ou = offset[node] if node != ru else (0, 0, 0)
            ov = offset[other] if other != rv else (0, 0, 0)
            rel = (ou[0] + step[0] - ov[0], ou[1] + step[1] - ov[1], ou[2] + step[2] - ov[2])
            if ru != rv:
                parent[rv] = ru
                offset[rv] = rel
                if rv in channel:
                    channel.add(ru)
            elif rel != (0, 0, 0):
                channel.add(ru)
    roots = {node: _find(parent, offset, node) for node in np.nonzero(inside)[0].tolist()}
    field = np.zeros(flat.size)
    for node, root in roots.items():
        if root in channel:
            field[node] = 1.0
    return field.reshape(n)
