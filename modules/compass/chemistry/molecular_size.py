"""The size of a molecule: the van der Waals volume, the surface areas, the effective diameter.

§1 PURPOSE
    «Calculate effective size / molecular area» of Chemcraft's Tools, for Compass («Инструменты → Объём и площадь
    поверхности…»): how big the molecule is — for a cavity of a solvent model, a diffusion estimate, the comparison
    of two conformers.
§1 THEORY
    The molecule is the union of spheres of the van der Waals radii of Bondi (J. Phys. Chem. 1964, 68, 441); the
    f elements and those he has no radius for — of Alvarez (Dalton Trans. 2013, 42, 8617, Table 1: from the contacts
    of the CSD; those of ROUGH are in brackets there, estimates from a few contacts). His uranium (2.71 Å) is taken
    and not Bondi's 1.86: beside Np 2.82 and Pu 2.81 the actinides stay on one scale. An element in neither table —
    1.8 Å, and missing() names it: the number is told to be a guess. Volume V: the points of a cubic grid of step h inside at least one sphere, times
    h³ (the error falls as h; 0.1 Å gives about 0.5 % for small molecules). Surface (Shrake & Rupley, J. Mol. Biol.
    1973, 79, 351): POINTS points spread evenly over every sphere of radius r + probe (a Fibonacci sphere); a point
    inside no other such sphere is on the surface, and the area is 4π(r + probe)² × the share of such points. With
    probe 0 — the van der Waals surface; with 1.4 Å — the solvent-accessible surface (SASA, water). The effective
    diameter is that of the sphere of the same volume: d = (6V/π)^(1/3). The area of one atom is that of its own
    points; its open share is the area over that of its whole sphere, 4π(r + probe)²: 0 — a probe reaches it nowhere
    (a metal closed by its ligands), 1 — a lone atom.
§4 SPECIFICATION
    BONDI, ALVAREZ {symbol: Å}; radius(symbol); missing(molecule), rough(molecule) -> [symbols]; volume(molecule,
    step=0.1) -> Å³; atom_areas(molecule, probe=WATER, points=POINTS) -> [AtomArea(index, symbol, radius, area,
    share)]; area(molecule, probe=0.0, points=POINTS) -> Å²; size(molecule, step=0.1, probe=WATER) -> {'volume',
    'area', 'sasa', 'diameter', 'atoms'}. X (dummy) atoms left out. BONDI alone is what the model is drawn with and
    what the contacts of crystals are measured by: ALVAREZ is not for them.
§7 TESTS
    tests/compass/test_molecular_size.py: one atom (4/3 π r³, 4π r²), two overlapping spheres (the lens formula), and
    two far apart (twice one); the areas of the atoms sum to the whole, a closed atom has none; the radii.
"""

from dataclasses import dataclass
from math import pi, sqrt

import numpy as np

BONDI = {'H': 1.20, 'He': 1.40, 'Li': 1.82, 'C': 1.70, 'N': 1.55, 'O': 1.52, 'F': 1.47, 'Ne': 1.54, 'Na': 2.27,
         'Mg': 1.73, 'Si': 2.10, 'P': 1.80, 'S': 1.80, 'Cl': 1.75, 'Ar': 1.88, 'K': 2.75, 'Ni': 1.63, 'Cu': 1.40,
         'Zn': 1.39, 'Ga': 1.87, 'As': 1.85, 'Se': 1.90, 'Br': 1.85, 'Kr': 2.02, 'Pd': 1.63, 'Ag': 1.72, 'Cd': 1.58,
         'In': 1.93, 'Sn': 2.17, 'Te': 2.06, 'I': 1.98, 'Xe': 2.16, 'Pt': 1.75, 'Au': 1.66, 'Hg': 1.55, 'Tl': 1.96,
         'Pb': 2.02, 'U': 1.86}
ALVAREZ = {'Be': 1.98, 'B': 1.91, 'Al': 2.25, 'Ca': 2.62, 'Sc': 2.58, 'Ti': 2.46, 'V': 2.42, 'Cr': 2.45, 'Mn': 2.45,
           'Fe': 2.44, 'Co': 2.40, 'Ge': 2.29, 'Rb': 3.21, 'Sr': 2.84, 'Y': 2.75, 'Zr': 2.52, 'Nb': 2.56, 'Mo': 2.45,
           'Tc': 2.44, 'Ru': 2.46, 'Rh': 2.44, 'Sb': 2.47, 'Cs': 3.48, 'Ba': 3.03, 'La': 2.98, 'Ce': 2.88,
           'Pr': 2.92, 'Nd': 2.95, 'Sm': 2.90, 'Eu': 2.87, 'Gd': 2.83, 'Tb': 2.79, 'Dy': 2.87, 'Ho': 2.81,
           'Er': 2.83, 'Tm': 2.79, 'Yb': 2.80, 'Lu': 2.74, 'Hf': 2.63, 'Ta': 2.53, 'W': 2.57, 'Re': 2.49, 'Os': 2.48,
           'Ir': 2.41, 'Bi': 2.54, 'Rn': 2.40, 'Ac': 2.80, 'Th': 2.93, 'Pa': 2.88, 'U': 2.71, 'Np': 2.82, 'Pu': 2.81,
           'Am': 2.83, 'Cm': 3.05, 'Bk': 3.40, 'Cf': 3.05, 'Es': 2.70}
ROUGH = ('Ac', 'Pa', 'Cm', 'Bk', 'Cf', 'Es')
DEFAULT = 1.8
POINTS = 960
WATER = 1.4  # Å, the probe of the solvent-accessible surface


@dataclass(frozen=True)
class AtomArea:
    index: int  # in molecule.atoms
    symbol: str
    radius: float
    area: float
    share: float  # of the sphere of the atom with the probe


def radius(symbol):
    return ALVAREZ.get(symbol) or BONDI.get(symbol, DEFAULT)


def _symbols(molecule, wanted):
    return [s for s in dict.fromkeys(a.symbol for a in molecule.atoms) if s != 'X' and wanted(s)]


def missing(molecule):
    """The elements of the molecule without a radius in either table."""
    return _symbols(molecule, lambda s: s not in ALVAREZ and s not in BONDI)


def rough(molecule):
    return _symbols(molecule, lambda s: s in ROUGH)


def _spheres(molecule):
    chosen = [a for a in molecule.atoms if a.symbol != 'X']
    if not chosen:
        raise ValueError('no atoms')
    return np.array([a.position for a in chosen], float), np.array([radius(a.symbol) for a in chosen], float)


def volume(molecule, step=0.1):
    centres, radii = _spheres(molecule)
    low, high = (centres - radii[:, None]).min(0), (centres + radii[:, None]).max(0)
    axes = [np.arange(low[k] + step / 2, high[k], step) for k in range(3)]
    inside = 0
    gx, gy = np.meshgrid(axes[0], axes[1], indexing='ij')
    plane = np.stack([gx.ravel(), gy.ravel()], axis=1)
    for z in axes[2]:  # one plane at a time: memory stays small for a protein-sized box
        hit = np.zeros(len(plane), bool)
        for c, r in zip(centres, radii):
            if abs(z - c[2]) >= r:
                continue
            d2 = (plane[:, 0] - c[0]) ** 2 + (plane[:, 1] - c[1]) ** 2 + (z - c[2]) ** 2
            hit |= d2 < r * r
        inside += int(hit.sum())
    return inside * step ** 3


def _sphere_points(n):
    k = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * k / n)
    theta = pi * (1 + sqrt(5)) * k
    return np.stack([np.cos(theta) * np.sin(phi), np.sin(theta) * np.sin(phi), np.cos(phi)], axis=1)


def atom_areas(molecule, probe=WATER, points=POINTS):
    centres, radii = _spheres(molecule)
    kept = [k for k, a in enumerate(molecule.atoms) if a.symbol != 'X']
    grown = radii + probe
    unit = _sphere_points(points)
    out = []
    for i, (c, r) in enumerate(zip(centres, grown)):
        dots = c + r * unit
        gaps = np.linalg.norm(centres - c, axis=1)
        for j in np.argsort(gaps):  # the nearest first: they take most of the points, few are left for the others
            if j == i or gaps[j] >= r + grown[j]:
                continue
            dots = dots[((dots - centres[j]) ** 2).sum(1) >= grown[j] ** 2]
            if not len(dots):
                break
        share = len(dots) / points
        out.append(AtomArea(kept[i], molecule.atoms[kept[i]].symbol, float(radii[i]), float(4 * pi * r * r * share),
                            share))
    return out


def area(molecule, probe=0.0, points=POINTS):
    return sum(a.area for a in atom_areas(molecule, probe, points))


def size(molecule, step=0.1, probe=WATER):
    v = volume(molecule, step)
    return {'volume': v, 'area': area(molecule), 'sasa': area(molecule, probe),
            'diameter': (6 * v / pi) ** (1 / 3), 'atoms': sum(a.symbol != 'X' for a in molecule.atoms)}
