"""A slice of a crystal: the atoms or molecules between two parallel planes (hkl) a given thickness apart (as «Slicing»
of Mercury).

§1 THEORY
    The planes (hkl) are perpendicular to g = h a* + k b* + l c* (the reciprocal vectors, without 2π); a point r of the
    crystal is at the depth s = r · ĝ from the plane through the origin, and h x + k y + l z = s / d (x, y, z — fractions
    of the cell, d = 1/|g| the spacing). A slice is s₀ ≤ s ≤ s₀ + t: one layer of a layered crystal, the face (hkl) of a
    crystal seen from the inside, the sheet of molecules joined by hydrogen bonds — the motifs that a block of whole
    cells hides behind each other.
§2 ALGORITHM
    The block of n₁ × n₂ × n₃ cells as in crystal_packing.build_range (0 ≤ f ≤ n): its atoms, or with whole its
    molecules by their centroids (crystal_symmetry.molecules; the infinite parts by their atoms), kept when their depth
    is in [s₀, s₀ + t] (with EDGE). The two bounding planes are the sections of the block at h·f = s₀/d and (s₀ + t)/d
    (lattice_planes.section).
§3 APPLICATIONS
    modules/compass/actions/planes_window.py («Кристалл → Плоскости (hkl) в ячейке…», «Срез»);
    crystal_marks.build_slice.
§4 SPECIFICATION
    depths(crystal, hkl, n=(2, 2, 2)) -> (least, greatest) depth of the corners of the block, Å;
    cut(crystal, hkl, start, thickness, n=(2, 2, 2), whole=False, factor=None) -> Slice(molecule, hkl, start,
        thickness, spacing, planes) — planes: the two polygons (Cartesian, Å), either may be missing outside the block.
§6 NOTES
    The depth is from the plane through the origin of the cell, not from the first atom: the same numbers on every
    computer and in the manual.
§7 TESTS
    tests/compass/test_crystal_slice.py.
§8' ROBUSTNESS / ERRORS
    ValueError: indices (0 0 0) or above 9 in magnitude, thickness outside 0.1–50 Å, a block beyond 1–10 cells per
    axis, an empty slice (with the depths of the block), beyond MAX_ATOMS atoms.
"""

from dataclasses import dataclass
from itertools import product

import numpy as np

from azimuth.i18n import tr
from modules.compass.chemistry import lattice_planes

EDGE = 1e-4


@dataclass(frozen=True)
class Slice:
    molecule: object
    hkl: tuple
    start: float
    thickness: float
    spacing: float
    planes: tuple


def _normal(cell, hkl):
    if not any(hkl) or any(abs(int(x)) > 9 for x in hkl):
        raise ValueError(tr('Индексы Миллера — целые от −9 до 9, не все нули.'))
    rows = np.array(cell.vectors(), dtype=float)
    g = np.array(hkl, dtype=float) @ np.linalg.inv(rows).T
    return g / np.linalg.norm(g), rows


def _block(n):
    n = tuple(n)
    if len(n) != 3 or any(not isinstance(k, int) or not 1 <= k <= 10 for k in n):
        raise ValueError(tr('Число ячеек по каждой оси — от 1 до 10.'))
    return n


def depths(crystal, hkl, n=(2, 2, 2)):
    unit, rows = _normal(crystal.cell, hkl)
    n = _block(n)
    corners = np.array(list(product(*[(0.0, k) for k in n]))) @ rows @ unit
    return float(corners.min()), float(corners.max())


def cut(crystal, hkl, start, thickness, n=(2, 2, 2), whole=False, factor=None):
    from azimuth.core import MAX_ATOMS, Atom, Molecule
    from modules.compass.chemistry import crystal as cr
    from modules.compass.chemistry import crystal_packing as cp
    from modules.compass.chemistry import crystal_symmetry as cs

    hkl = tuple(int(x) for x in hkl)
    unit, rows = _normal(crystal.cell, hkl)
    n = _block(n)
    start, thickness = float(start), float(thickness)
    if not 0.1 <= thickness <= 50:
        raise ValueError(tr('Толщина среза — от 0,1 до 50 Å.'))
    lo, hi = (0.0, 0.0, 0.0), tuple(float(k) for k in n)
    shifts = cp._translations(lo, hi)
    step = rows @ unit  # the depth of a step of one cell along a, b, c

    def kept(f):
        s = float(np.dot(f, step))
        return cp._inside(f, lo, hi) and start - EDGE <= s <= start + thickness + EDGE

    picked = []
    if whole:
        packing = cs.molecules(crystal, factor)
        for part in packing.molecules:
            centre = [sum(f[k] for _, f in part) / len(part) for k in range(3)]
            for t in shifts:
                if kept([centre[k] + t[k] for k in range(3)]):
                    picked += [(symbol, [f[k] + t[k] for k in range(3)]) for symbol, f in part]
        loose = [atom for _, part in packing.frameworks for atom in part]
    else:
        loose = [(a[0], a[1:4]) for a in cr.unit_cell(crystal)]
    for symbol, f in loose:
        for t in shifts:
            g = [f[k] + t[k] for k in range(3)]
            if kept(g):
                picked.append((symbol, g))
    unique = {}
    for symbol, g in picked:
        unique.setdefault(tuple(round(x, 6) for x in g), (symbol, g))
    if not unique:
        least, greatest = depths(crystal, hkl, n)
        raise ValueError(tr('В срезе нет атомов: глубина в блоке — от {} до {} Å.').format(
            f'{least:.2f}', f'{greatest:.2f}'))
    if len(unique) > MAX_ATOMS:
        raise ValueError(tr('Получится {} атомов — больше {}. Уменьшите число ячеек.').format(len(unique), MAX_ATOMS))
    atoms = tuple(Atom(symbol, *crystal.cell.cartesian(g)) for symbol, g in unique.values())
    d = lattice_planes.spacing(crystal.cell, hkl)
    planes = tuple(p for p in (lattice_planes.section(crystal.cell, hkl, n, start / d),
                               lattice_planes.section(crystal.cell, hkl, n, (start + thickness) / d)) if p)
    label = '(' + ' '.join(str(x) for x in hkl) + ')'
    title = f'{crystal.title or "crystal"} {label} {start:g}…{start + thickness:g} Å'
    return Slice(Molecule(title, atoms, None), hkl, start, thickness, d, planes)
