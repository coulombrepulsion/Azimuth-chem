"""Carbon nanotubes by their chiral indices (n, m): «Правка → Геометрия → Нанотрубка…».

§1 THEORY
    A single-walled nanotube is a strip of graphene rolled up so that the chiral vector C = n a₁ + m a₂ of the
    honeycomb lattice (|a₁| = |a₂| = a = √3 · d(C–C), 60° apart) becomes the circumference: the diameter is
    D = |C| / π = a √(n² + nm + m²) / π. The translation vector along the axis T = t₁ a₁ + t₂ a₂ with t₁ = (2m + n)/d_R,
    t₂ = −(2n + m)/d_R, d_R = gcd(2m + n, 2n + m), the shortest lattice vector perpendicular to C; the cell of the tube
    (C × T) holds N = 4 (n² + nm + m²)/d_R atoms. (n, n) — armchair, (n, 0) — zigzag, the rest chiral; a tube is
    metallic when n − m is a multiple of 3 (in the simple zone-folding picture), a semiconductor otherwise.
    Dresselhaus, Dresselhaus & Eklund, «Science of Fullerenes and Carbon Nanotubes» (1996), ch. 19.
§2 ALGORITHM
    The atoms of graphene (two per cell, at 0 and (a₁ + a₂)/3) whose coordinates in the basis (C, T) are in [0, 1) ×
    [0, cells) — a search over the integer box spanned by the corners; each point (u|C|, v|T|) is rolled onto the
    cylinder: φ = 2π u, (R cos φ, R sin φ, v |T|), R = D/2. A finite tube (cells of T, the axis along z, centred) gets
    hydrogens on the carbons with two carbon neighbours: C–H 1.09 Å along the missing bond direction (the sum of the
    two bonds, reversed, kept on the surface of the cylinder); the carbons of the cut edge with one neighbour are
    taken away first (again, until none is left), as the usual open tube. A periodic tube is a Crystal (P 1, tetragonal
    cell a = b = D + vacuum, c = cells |T|), its atoms the same without hydrogens.
§3 APPLICATIONS
    modules/compass/actions/nanotube_actions.py.
§4 SPECIFICATION
    info(n, m) -> Info(n, m, diameter Å, period |T| Å, atoms per period, kind 'armchair' | 'zigzag' | 'chiral',
        metallic bool, angle — the chiral angle, ° from the zigzag direction);
    build(n, m, cells=4, hydrogens=True, bond=CC) -> Molecule; periodic(n, m, cells=1, vacuum=10.0, bond=CC) -> Crystal.
§6 NOTES
    Rolling shortens the bonds a little (the chord of the arc): 1.42 → 1.40 Å for (5, 5); a calculation optimizes the
    tube anyway.
§7 TESTS
    tests/compass/test_nanotube.py.
§8' ROBUSTNESS / ERRORS
    ValueError: n < 3 (thinner than 2 Å — no tube), m < 0, m > n (the same tube as (m, n) mirrored), n > 30, cells
    outside 1–40, vacuum outside 0–50 Å, or the tube above MAX_ATOMS atoms.
"""

from dataclasses import dataclass
from math import acos, cos, degrees, gcd, pi, sin, sqrt

import numpy as np

from azimuth.i18n import tr

CC = 1.42  # Å, C–C of graphene
CH = 1.09


@dataclass(frozen=True)
class Info:
    n: int
    m: int
    diameter: float
    period: float
    atoms: int
    kind: str
    metallic: bool
    angle: float


def _check(n, m, cells):
    if not (isinstance(n, int) and isinstance(m, int)) or n < 3 or m < 0 or m > n or n > 30:
        raise ValueError(tr('Индексы нанотрубки: целые 3 ≤ n ≤ 30 и 0 ≤ m ≤ n.'))
    if not isinstance(cells, int) or not 1 <= cells <= 40:
        raise ValueError(tr('Число периодов трубки — от 1 до 40.'))


def _vectors(n, m, bond):
    a = sqrt(3) * bond
    a1 = np.array([a * sqrt(3) / 2, a / 2])
    a2 = np.array([a * sqrt(3) / 2, -a / 2])
    dr = gcd(2 * m + n, 2 * n + m)
    t1, t2 = (2 * m + n) // dr, -(2 * n + m) // dr
    return a1, a2, n * a1 + m * a2, t1 * a1 + t2 * a2, (t1, t2), dr


def info(n, m, bond=CC):
    _check(n, m, 1)
    a1, a2, c, t, _, dr = _vectors(n, m, bond)
    kind = 'armchair' if n == m else 'zigzag' if m == 0 else 'chiral'
    angle = degrees(acos((2 * n + m) / (2 * sqrt(n * n + n * m + m * m))))
    return Info(n, m, float(np.linalg.norm(c) / pi), float(np.linalg.norm(t)), 4 * (n * n + n * m + m * m) // dr,
                kind, (n - m) % 3 == 0, angle)


def _rolled(n, m, cells, bond):
    a1, a2, c, t, (t1, t2), _ = _vectors(n, m, bond)
    basis = np.array([c, t]).T  # columns C, T
    inverse = np.linalg.inv(basis)
    corners = [np.zeros(2), np.array([n, m]), cells * np.array([t1, t2]), np.array([n, m]) + cells * np.array([t1, t2])]
    lo = np.floor(np.min(corners, axis=0)).astype(int) - 1
    hi = np.ceil(np.max(corners, axis=0)).astype(int) + 1
    shift = (a1 + a2) / 3
    length, radius = float(np.linalg.norm(t)), float(np.linalg.norm(c) / (2 * pi))
    points = []
    for i in range(lo[0], hi[0] + 1):
        for j in range(lo[1], hi[1] + 1):
            for extra in (np.zeros(2), shift):
                p = i * a1 + j * a2 + extra
                u, v = inverse @ p
                if -1e-9 <= u < 1 - 1e-9 and -1e-9 <= v < cells - 1e-9:
                    phi = 2 * pi * u
                    points.append((radius * cos(phi), radius * sin(phi), v * length))
    return np.array(points), radius, length


def build(n, m, cells=4, hydrogens=True, bond=CC):
    from azimuth.core import MAX_ATOMS, Atom, Molecule

    _check(n, m, cells)
    xyz, radius, length = _rolled(n, m, cells, bond)
    while True:  # a carbon of the cut edge with one neighbour (zigzag and chiral ends) is not part of the tube
        d = np.linalg.norm(xyz[:, None, :] - xyz[None, :, :], axis=2)
        near = (d > 0.1) & (d < bond * 1.15)
        keep = near.sum(axis=1) >= 2
        if keep.all():
            break
        xyz = xyz[keep]
    xyz[:, 2] -= xyz[:, 2].mean()  # the middle of the tube at z = 0
    atoms = [Atom('C', *map(float, p)) for p in xyz]
    if hydrogens:
        for i in range(len(xyz)):
            k = int(near[i].sum())
            if k >= 3 or k == 0:
                continue
            out = -(xyz[near[i]] - xyz[i]).sum(axis=0)
            radial = np.array([xyz[i][0], xyz[i][1], 0.0]) / radius
            out -= radial * (out @ radial)  # on the surface of the cylinder
            out /= np.linalg.norm(out)
            atoms.append(Atom('H', *map(float, xyz[i] + CH * out)))
    if len(atoms) > MAX_ATOMS:
        raise ValueError(tr('Получится {} атомов — больше {}. Уменьшите число периодов.').format(len(atoms), MAX_ATOMS))
    kind = info(n, m, bond).kind
    return Molecule(f'CNT ({n},{m}) {kind} × {cells}', tuple(atoms), None)


def periodic(n, m, cells=1, vacuum=10.0, bond=CC):
    from modules.compass.chemistry import crystal as cr

    _check(n, m, cells)
    if not 0 <= vacuum <= 50:
        raise ValueError(tr('Вакуум — от 0 до 50 Å.'))
    xyz, radius, length = _rolled(n, m, cells, bond)
    side = 2 * radius + vacuum
    cell = cr.Cell(side, side, cells * length)
    sites = tuple(cr.Site(f'C{k + 1}', 'C', (x + side / 2) / side, (y + side / 2) / side, z / (cells * length))
                  for k, (x, y, z) in enumerate(xyz))
    return cr.Crystal(f'CNT ({n},{m})', cell, sites, (cr.operation('x, y, z'),), 'P 1', (), 1, f'C{len(sites)}', 1)
