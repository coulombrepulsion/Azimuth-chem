"""An adsorbate on a slab — an atom or a small molecule over a top, bridge or hollow site of the upper face — and the
adsorption energy from three calculations: «Кристалл → Ячейка и решётка → Адсорбция на поверхности…».

§1 THEORY
    On a close-packed face a species sits over an atom (top, one bond), between two (bridge) or in a hollow of three
    (fcc — no atom of the second layer below it; hcp — an atom of the second layer below) or of four atoms (the (100)
    face). The adsorption energy E_ads = E(slab + adsorbate) − E(slab) − E(adsorbate) (negative — bound), each by the
    same method, cutoff and k-points; the molecule alone in a box of the same size. The sites are compared by E_ads
    (Nørskov et al., «Fundamental Concepts in Heterogeneous Catalysis», 2014, ch. 4).
§2 ALGORITHM
    The upper layer: the atoms of the cell within LAYER Å of the highest; with their images by the in-plane vectors
    A₁, A₂ of the slab (surface.slab: A₁ along x, the plane xy, the vacuum along z). top — over an atom; bridge — the
    middle of two atoms at the nearest distance (× 1.15); hollow — the centre of the circle through three atoms (sides
    ≤ 1.75 × the nearest distance — the diagonal of the rectangle of a (110) face) with no atom of the layer inside it
    (as a Delaunay triangle): the centroid of a triangle of a (111) face, the middle of a square of a (100) face; it
    is «hcp» when an atom of the second layer lies under it (within 0.5 Å in the plane), «fcc» otherwise; the atoms
    around it at the same distance give its order (3 or 4). A site per kind and elements is kept (the first found).
    place(): the bonding atom of the adsorbate (the first of ADSORBATES) at the height where its distance to the atoms
    of the site is the sum of the covalent radii (Cordero 2008, as the bonds of the program), the molecule upright
    (along z); a site wider than the bond (the trough of a (110) face) gets the atom 0.5 Å over the plane.
§4 SPECIFICATION
    ADSORBATES {name: ((symbol, x, y, z), …)} (an element symbol alone is also accepted); sites(slab) -> [AdSite(kind,
    label, point (x, y, z) Å — on the plane of the upper atoms, atoms (indices of the cell), distance Å to them)];
    place(slab, site, adsorbate, height=None) -> (Crystal, distance Å); adsorption_energy(total, slab, adsorbate) -> eV.
§7 TESTS tests/compass/test_crystal_adsorption.py.
§8' ROBUSTNESS / ERRORS
    ValueError: a cell whose third vector is not out of the plane (not a slab), no vacuum above the face (the
    adsorbate would touch the next slab), an unknown adsorbate.
"""

from dataclasses import dataclass, replace
from itertools import combinations

import numpy as np

from azimuth.i18n import tr

LAYER = 0.6  # Å
ADSORBATES = {
    'CO': (('C', 0.0, 0.0, 0.0), ('O', 0.0, 0.0, 1.15)),
    'NO': (('N', 0.0, 0.0, 0.0), ('O', 0.0, 0.0, 1.15)),
    'OH': (('O', 0.0, 0.0, 0.0), ('H', 0.0, 0.0, 0.97)),
    'H2O': (('O', 0.0, 0.0, 0.0), ('H', 0.76, 0.0, 0.59), ('H', -0.76, 0.0, 0.59)),
    'NH3': (('N', 0.0, 0.0, 0.0), ('H', 0.94, 0.0, 0.38), ('H', -0.47, 0.814, 0.38), ('H', -0.47, -0.814, 0.38)),
}


@dataclass(frozen=True)
class AdSite:
    kind: str  # 'top' | 'bridge' | 'hollow-fcc' | 'hollow-hcp' | 'hollow-4'
    label: str
    point: tuple
    atoms: tuple
    distance: float


def _radius(symbol):
    from modules.spectrum.analysis import contacts

    return float({**contacts.HEAVY, **contacts.COVALENT}.get(symbol, 1.5))


def _layers(slab):
    from modules.compass.chemistry import crystal as cr

    rows = np.array(slab.cell.vectors(), dtype=float)
    if abs(rows[0][2]) > 1e-6 or abs(rows[1][2]) > 1e-6 or rows[2][2] < 1.0:
        raise ValueError(tr('Это не пластина: два первых вектора ячейки должны лежать в плоскости xy (постройте '
                            '«Поверхность (hkl)»).'))
    cell = cr.unit_cell(slab)
    xyz = np.array([np.array(f[1:4], dtype=float) @ rows for f in cell])
    symbols = [f[0] for f in cell]
    return rows, xyz, symbols


def sites(slab):
    rows, xyz, symbols = _layers(slab)
    top = xyz[:, 2].max()
    upper = [k for k in range(len(xyz)) if xyz[k, 2] >= top - LAYER]
    second = [k for k in range(len(xyz)) if top - LAYER - 3.0 < xyz[k, 2] < top - LAYER]
    if second:
        level = max(xyz[k, 2] for k in second)
        second = [k for k in second if xyz[k, 2] >= level - LAYER]
    shifts = [i * rows[0] + j * rows[1] for i in range(-2, 3) for j in range(-2, 3)]
    plane = [(k, xyz[k] + s) for k in upper for s in shifts]
    below = [xyz[k] + s for k in second for s in shifts]
    points = np.array([p for _, p in plane])
    owners = [k for k, _ in plane]
    d = np.linalg.norm(points[:, None, :2] - points[None, :, :2], axis=2)
    nearest = float(d[d > 0.1].min())
    inside = lambda p: all(-1e-6 <= f < 1 - 1e-6 for f in (np.linalg.solve(rows[:2, :2].T, p[:2])))  # noqa: E731
    found, seen = [], set()

    def keep(kind, point, members):
        elements = '–'.join(sorted(symbols[owners[m]] for m in members))
        key = (kind, elements)
        if key in seen:
            return
        seen.add(key)
        distance = float(np.linalg.norm(points[members[0], :2] - point[:2]))
        labels = '–'.join(f'{symbols[owners[m]]}{owners[m] + 1}' for m in members)
        found.append(AdSite(kind, f'{kind} {labels}', (float(point[0]), float(point[1]), float(top)),
                            tuple(owners[m] for m in members), distance))

    for m in range(len(points)):
        if inside(points[m]):  # an image of an upper atom over the cell (the layer may stand off the cell in xy)
            keep('top', points[m], [m])
    for a, b in combinations(range(len(points)), 2):
        if d[a, b] <= nearest * 1.15:
            middle = (points[a] + points[b]) / 2
            if inside(middle):
                keep('bridge', middle, [a, b])
    for a, b, c in combinations(range(len(points)), 3):
        if max(d[a, b], d[a, c], d[b, c]) > nearest * 1.75:
            continue
        p, q, r = points[a, :2], points[b, :2], points[c, :2]
        det = 2 * (p[0] * (q[1] - r[1]) + q[0] * (r[1] - p[1]) + r[0] * (p[1] - q[1]))
        if abs(det) < 1e-9:
            continue
        ux = ((p @ p) * (q[1] - r[1]) + (q @ q) * (r[1] - p[1]) + (r @ r) * (p[1] - q[1])) / det
        uy = ((p @ p) * (r[0] - q[0]) + (q @ q) * (p[0] - r[0]) + (r @ r) * (q[0] - p[0])) / det
        centre = np.array([ux, uy, top])
        radius = float(np.linalg.norm(p - centre[:2]))
        around = np.linalg.norm(points[:, :2] - centre[:2], axis=1)
        if (around < radius - 1e-3).any() or not inside(centre):
            continue
        members = [int(k) for k in np.where(np.abs(around - radius) < 1e-3)[0]]
        if len(members) >= 4:
            kind = 'hollow-4'
        else:
            under = any(np.linalg.norm(x[:2] - centre[:2]) < 0.5 for x in below)
            kind = 'hollow-hcp' if under else 'hollow-fcc'
        keep(kind, centre, members)
    order = {'top': 0, 'bridge': 1, 'hollow-fcc': 2, 'hollow-hcp': 3, 'hollow-4': 4}
    return sorted(found, key=lambda s: (order[s.kind], s.label))


def _species(adsorbate):
    from azimuth.core import Z

    name = str(adsorbate).strip()
    if name in ADSORBATES:
        return ADSORBATES[name]
    element = name.capitalize()
    if element in Z:
        return ((element, 0.0, 0.0, 0.0),)
    raise ValueError(tr('Неизвестный адсорбат: {} (есть атомы и {}).').format(adsorbate, ', '.join(ADSORBATES)))


def place(slab, site, adsorbate, height=None):
    from modules.compass.chemistry import crystal as cr

    rows, xyz, symbols = _layers(slab)
    species = _species(adsorbate)
    bond = _radius(species[0][0]) + _radius(symbols[site.atoms[0]])
    lift = float(height) if height is not None else float(np.sqrt(max(bond ** 2 - site.distance ** 2, 0.25)))
    base = np.array(site.point) + np.array([0.0, 0.0, lift])
    top_of_cell = rows[2][2]
    highest = base[2] + max(z for *_, z in species)
    if top_of_cell - highest < 3.0:
        raise ValueError(tr('Над поверхностью мало вакуума ({} Å) — постройте пластину с большим вакуумом.').format(
            f'{top_of_cell - highest:.1f}'))
    inverse = np.linalg.inv(rows)
    cell = cr.unit_cell(slab)
    sites_ = [cr.Site(label, symbol, fx, fy, fz) for symbol, fx, fy, fz, label in cell]
    shift = np.floor((base @ inverse)[:2] + 1e-9)  # one lattice shift for the whole adsorbate: it stays in one piece
    for symbol, x, y, z in species:
        f = (base + np.array([x, y, z])) @ inverse
        f[:2] -= shift
        sites_.append(cr.Site(f'{symbol}{len(sites_) + 1}', symbol, *map(float, f)))
    distance = float(np.sqrt(site.distance ** 2 + lift ** 2))
    name = adsorbate if adsorbate in ADSORBATES else str(adsorbate).capitalize()
    made = replace(slab, title=f'{slab.title or "slab"} + {name} ({site.kind})', sites=tuple(sites_),
                   operations=(cr.operation('x, y, z'),), space_group='P 1', number=1, formula_sum='', formula_z=0)
    return made, distance


def adsorption_energy(total, slab, adsorbate):
    return float(total) - float(slab) - float(adsorbate)
