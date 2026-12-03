"""Voronoi – Dirichlet polyhedra of the atoms of a crystal: the coordination number by faces, the solid angles of the
faces, the volume of an atom, G3 (as the «Voronoi – Dirichlet polyhedra» of ToposPro).

§1 THEORY
    The Voronoi – Dirichlet polyhedron (VDP) of an atom is the part of space nearer to it than to any other atom: the
    intersection of the half-spaces bounded by the planes bisecting the segments to its neighbours. Every face is a
    neighbour; the solid angle Ω of the face seen from the atom (a share of 4π) tells a strong contact from a weak one
    (Blatov, Shevchenko & Serezhkin 1995; Blatov, Crystallogr. Rev. 10, 249 (2004)) without radii or a distance cutoff.
    The polyhedra fill space: their volumes sum to the volume of the cell, their Ω to 4π each. R_sd — the radius of the
    sphere of the same volume; G3 — the dimensionless second moment ∫|r − r̄|² dV / (3 V^(5/3)), how near the polyhedron
    is to a sphere (0.07697): cube 1/12 = 0.08333 (primitive cubic), rhombic dodecahedron 0.078745 (fcc), truncated
    octahedron 0.078543 (bcc; Conway & Sloane 1999).
§2 ALGORITHM
    The neighbours of the atom within 12 Å (the cell around repeated), nearest first; a large cube is cut by the
    bisecting plane n·x ≤ d/2 of each (every face polygon clipped, the cut points make the new face) until the next
    plane lies farther than the farthest vertex — it cannot cut any more. Area and solid angle of a face by the
    triangles from its centre (solid angle of a triangle seen from the atom: Van Oosterom & Strackee 1983); faces of area below AREA_MIN (a plane touching an edge or a vertex) are not faces. The
    volume and the second moment by the tetrahedra atom — face triangle.
§4 SPECIFICATION
    polyhedra(crystal) -> (Polyhedron(label, symbol, index, cn, volume, rsd, g3, faces (Face(label, symbol, distance,
        area, omega %), … by Ω), rings — the polygons of the faces, Å from the atom), …) — one per independent atom (a
        site of the file), the first of its copies; model_faces(found, molecule, sites) -> [(symbol, polygons)] — the
        polyhedron put on the copy of its atom nearest the centre of the model (viewer.polyhedra);
    polyhedron(points, centre, labels) -> (faces, volume, g3) for Cartesian points; cell_volume_check — the sum of the
    volumes of all the atoms of the cell, for the tests.
§7 TESTS tests/compass/test_crystal_voronoi.py — rock salt (cubes, G3 1/12), CsCl (truncated octahedra, 14 faces),
    copper (rhombic dodecahedra), silicon (16 faces, a³/8), the volumes of benzoic acid sum to the cell.
§8' ROBUSTNESS / ERRORS
    ValueError: no atoms; more than MAX_ATOMS in the cell.
"""

from dataclasses import dataclass
from math import pi

from azimuth.i18n import tr

AREA_MIN = 1e-4  # Å², a smaller face is a plane touching an edge or a vertex
MAX_ATOMS = 2000


@dataclass(frozen=True)
class Face:
    label: str
    symbol: str
    distance: float
    area: float
    omega: float  # % of 4π


@dataclass(frozen=True)
class Polyhedron:
    label: str
    symbol: str
    index: int  # the atom of the cell
    cn: int
    volume: float
    rsd: float
    g3: float
    faces: tuple
    rings: tuple = ()  # the polygons of the faces, Å from the atom (for the model)


def _clip(faces, n, h, k, eps=1e-9):
    """The convex polyhedron (faces [(id, vertices in order)]) cut by the half-space n·x ≤ h; the cut is face k."""
    import numpy as np

    out, cut = [], []
    for fid, poly in faces:
        side = poly @ n - h
        if np.all(side <= eps):
            out.append((fid, poly))
            cut.extend(poly[np.abs(side) <= eps])
            continue
        if np.all(side >= -eps):
            continue
        kept = []
        for j in range(len(poly)):
            p, q, sp, sq = poly[j], poly[(j + 1) % len(poly)], side[j], side[(j + 1) % len(poly)]
            if sp <= eps:
                kept.append(p)
                if abs(sp) <= eps:
                    cut.append(p)
            if (sp < -eps and sq > eps) or (sp > eps and sq < -eps):
                x = p + (q - p) * (sp / (sp - sq))
                kept.append(x)
                cut.append(x)
        if len(kept) >= 3:
            out.append((fid, np.array(kept)))
    unique = []
    for x in cut:
        if not any(np.linalg.norm(x - y) < 1e-7 for y in unique):
            unique.append(x)
    if len(unique) >= 3:
        ring = np.array(unique)
        mid = ring.mean(axis=0)
        u = ring[0] - mid
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        out.append((k, ring[np.argsort(np.arctan2((ring - mid) @ w, (ring - mid) @ u))]))
    return out


def _solid(a, b, c):
    import numpy as np

    la, lb, lc = np.linalg.norm(a), np.linalg.norm(b), np.linalg.norm(c)
    num = abs(np.dot(a, np.cross(b, c)))
    den = la * lb * lc + np.dot(a, b) * lc + np.dot(a, c) * lb + np.dot(b, c) * la
    return 2 * np.arctan2(num, den)


def polyhedron(points, centre):
    """(faces [(k, area, Ω sr, polygon)], volume, G3) of the polyhedron of centre among the Cartesian points (k — index of the
    neighbour in points), or None when the points do not close it."""
    import numpy as np

    rel = np.asarray(points, dtype=float) - np.asarray(centre, dtype=float)
    d = np.linalg.norm(rel, axis=1)
    order = [int(k) for k in np.argsort(d) if d[k] > 1e-6]
    if not order:
        return None
    big = 2 * d[order[-1]]
    faces = []
    for axis in range(3):
        for sign in (1, -1):
            n = np.zeros(3)
            n[axis] = sign
            u, w = np.roll(n, 1) * sign, np.roll(n, 2)
            if np.dot(np.cross(u, w), n) < 0:
                w = -w
            faces.append((-1, np.array([big * (n + u + w), big * (n - u + w), big * (n - u - w), big * (n + u - w)])))
    for k in order:
        if d[k] / 2 > max(np.linalg.norm(p, axis=1).max() for _, p in faces) + 1e-9:
            break
        faces = _clip(faces, rel[k] / d[k], d[k] / 2, k)
    if any(fid < 0 for fid, _ in faces):
        return None
    out, volume, moment, first = [], 0.0, 0.0, np.zeros(3)
    for k, ring in faces:
        mid = ring.mean(axis=0)
        area = omega = 0.0
        for j in range(len(ring)):
            p, q = ring[j], ring[(j + 1) % len(ring)]
            area += np.linalg.norm(np.cross(p - mid, q - mid)) / 2
            omega += _solid(mid, p, q)
            v = abs(np.dot(mid, np.cross(p, q))) / 6
            volume += v
            first += v * (mid + p + q) / 4
            moment += v / 20 * (mid @ mid + p @ p + q @ q + (mid + p + q) @ (mid + p + q))
        if area >= AREA_MIN:
            out.append((k, area, omega, tuple(tuple(float(x) for x in v) for v in ring)))
    centroid = first / volume
    g3 = (moment - volume * centroid @ centroid) / (3 * volume ** (5 / 3))
    return out, volume, g3


def _environment(crystal):
    """(atoms of the cell, Cartesian points of the cell and its neighbours, their atom of the cell, the rows)."""
    import numpy as np

    from modules.compass.chemistry import crystal as cr

    atoms = cr.unit_cell(crystal)
    if not atoms:
        raise ValueError(tr('В ячейке нет атомов.'))
    if len(atoms) > MAX_ATOMS:
        raise ValueError(tr('В ячейке больше {} атомов.').format(MAX_ATOMS))
    rows = np.array(crystal.cell.vectors(), dtype=float)
    frac = np.array([a[1:4] for a in atoms], dtype=float)
    volume = abs(np.linalg.det(rows))
    widths = [volume / np.linalg.norm(np.cross(rows[(k + 1) % 3], rows[(k + 2) % 3])) for k in range(3)]
    span = max(8.0, 3 * (volume / len(atoms)) ** (1 / 3))  # Å around the cell
    reach = [int(np.ceil(span / w)) for w in widths]
    shifts = np.array([(i, j, k) for i in range(-reach[0], reach[0] + 1) for j in range(-reach[1], reach[1] + 1)
                       for k in range(-reach[2], reach[2] + 1)], dtype=float)
    points = ((frac[None, :, :] + shifts[:, None, :]) @ rows).reshape(-1, 3)
    owner = np.tile(np.arange(len(atoms)), len(shifts))
    return atoms, points, owner, frac @ rows


def _one(atoms, points, owner, centres, i):
    import numpy as np

    near = np.linalg.norm(points - centres[i], axis=1) < 12.0
    found = polyhedron(points[near], centres[i])
    if found is None:
        raise ValueError(tr('Полиэдр атома {} не замкнулся: слишком мало соседей.').format(atoms[i][4]))
    faces, volume, g3 = found
    which = owner[near]
    out, rings = [], []
    for k, area, omega, ring in faces:
        rings.append(ring)
        j = int(which[k])
        out.append(Face(atoms[j][4], atoms[j][0], float(np.linalg.norm(points[near][k] - centres[i])), float(area),
                        float(omega / (4 * pi) * 100)))
    out.sort(key=lambda f: (-f.omega, f.distance))
    return Polyhedron(atoms[i][4], atoms[i][0], i, len(out), float(volume), float((3 * volume / (4 * pi)) ** (1 / 3)),
                      float(g3), tuple(out), tuple(rings))


def polyhedra(crystal):
    atoms, points, owner, centres = _environment(crystal)
    seen, out = set(), []
    for i, atom in enumerate(atoms):
        if atom[4] in seen:
            continue
        seen.add(atom[4])
        out.append(_one(atoms, points, owner, centres, i))
    return tuple(out)


def all_volumes(crystal):
    """The volumes of the polyhedra of every atom of the cell (their sum is the volume of the cell)."""
    atoms, points, owner, centres = _environment(crystal)
    return [_one(atoms, points, owner, centres, i).volume for i in range(len(atoms))]


def model_faces(found, molecule, sites):
    """[(symbol, polygons)] — the polyhedron found on the copy of its atom (sites: crystal.model_sites of the model)
    nearest the centre of the model, or [] when the model has no copy of it."""
    import numpy as np

    xyz = np.array([a.position for a in molecule.atoms], dtype=float)
    copies = [k for k, site in enumerate(sites) if site and site[0] == found.label]
    if not copies:
        return []
    centre = xyz.mean(axis=0)
    k = min(copies, key=lambda m: float(np.linalg.norm(xyz[m] - centre)))
    polygons = [[tuple(xyz[k] + np.array(v)) for v in ring] for ring in found.rings]
    return [(found.symbol, polygons)]
