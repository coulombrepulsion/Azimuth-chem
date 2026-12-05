"""Surfaces of a protein: the solvent-accessible (SAS) and the molecular one (SES, the surface of Connolly), their areas
by residue and their colours — the hydrophobicity, the Coulomb potential, the kind of residue, the chain.

§1 THEORY
    The van der Waals spheres of the atoms (radii of Bondi, as Bio.PDB.SASA) and a probe — a sphere of water, 1.4 Å.
    SAS (Lee & Richards, 1971): the surface traced by the centre of the probe rolled over the atoms — the union of the
    spheres r + 1.4; its area by the method of Shrake & Rupley (J. Mol. Biol. 79, 351 (1973)): points spread evenly
    over each sphere (a golden spiral), those inside no other sphere are free, area = 4π(r + 1.4)² · free / all. The
    relative accessibility of a residue — its area over that of the residue in Gly-X-Gly (Tien et al., PLoS ONE 8,
    e80635 (2013), theoretical). SES (Richards, 1977; Connolly, 1983): the surface traced by the front of the probe —
    the spheres of the atoms where the probe touches them and the concave patches where it touches two or three at
    once; a point is inside it when no probe placed outside the atoms reaches it, i.e. it lies within the SAS and
    farther than 1.4 Å from every free position of the centre of the probe (the free points of the SAS).
    The colours, as Chimera: the hydrophobicity of Kyte & Doolittle (J. Mol. Biol. 157, 105 (1982)) of the residue
    under the point, −4.5 dark cyan … 0 white … +4.5 goldenrod; the Coulomb potential φ = 332.06 Σ q/(ε r) with
    ε = 4r (a dielectric growing with the distance, as «Coulombic» of ChimeraX), at 1.4 Å out from the surface, in
    kcal/(mol·e), −10 red … +10 blue; the charges — those of the groups at pH 7 (Asp, Glu −1 on their two O; Lys
    +1 on NZ; Arg +1 over NE, NH1, NH2; His neutral; the N end +1, the C end −1; ions from the PDB) — not the partial
    charges of a force field; the Poisson–Boltzmann potential (APBS) also screens by the ions of the solution.
§2 ALGORITHM
    sasa: neighbours by cells of a grid (no KD tree), the points of a sphere free when farther than r_j + 1.4 from
    every neighbour j (as Bio.PDB.SASA.ShrakeRupley, 100 points). fields: a grid (0.5 Å, coarser for big proteins);
    g = max_a (r_a + 1.4 − |p − a|) atom by atom in its box (the atom with the largest — the owner of the point);
    SAS = the level g = 0; SES: d = the distance to the nearest free point of the SAS (the free points in chunks, each
    on the nodes of its box, np.minimum.at), field = d inside the SAS, 0 outside, level 1.4. The isosurface —
    surfaces.isosurface (VTK flying edges). The colour of a vertex — by the owner of the nearest node.
§4 SPECIFICATION
    protein_atoms(molecule) -> [atom numbers] (amino acids; ValueError without); sasa(centres, radii, probe=1.4,
    points=100) -> per-atom areas; residue_areas(molecule) -> Areas(rows [(key, letter, area, relative)], total, polar,
    apolar); surface(molecule, kind='ses' | 'sas', step=None) -> Surface(cube, owner, atoms, level); colors(surface,
    mesh, molecule, mode) -> ((n, 3), legend); MODES.
§7 TESTS tests/compass/test_protein_surface.py — the areas of an isolated atom and two touching spheres; 1UBQ against
    Bio.PDB.SASA (artifacts/surface/biocheck.txt); the SES between the vdW and the SAS; the colours.
"""

from dataclasses import dataclass
from math import pi

import numpy as np

from azimuth.i18n import tr

PROBE = 1.4
RADII = {'H': 1.20, 'He': 1.40, 'C': 1.70, 'N': 1.55, 'O': 1.52, 'F': 1.47, 'Na': 2.27, 'Mg': 1.73, 'P': 1.80,
         'S': 1.80, 'Cl': 1.75, 'K': 2.75, 'Ca': 2.31, 'Ni': 1.63, 'Cu': 1.40, 'Zn': 1.39, 'Se': 1.90, 'Br': 1.85,
         'Cd': 1.58, 'I': 1.98, 'Hg': 1.55}  # Bondi (1964), as ATOMIC_RADII of Bio.PDB.SASA; others 2.0
OTHER = 2.0
MAX_ASA = {'A': 129, 'R': 274, 'N': 195, 'D': 193, 'C': 167, 'Q': 225, 'E': 223, 'G': 104, 'H': 224, 'I': 197,
           'L': 201, 'K': 236, 'M': 224, 'F': 240, 'P': 159, 'S': 155, 'T': 172, 'W': 285, 'Y': 263, 'V': 174}
KD = {'A': 1.8, 'R': -4.5, 'N': -3.5, 'D': -3.5, 'C': 2.5, 'Q': -3.5, 'E': -3.5, 'G': -0.4, 'H': -3.2, 'I': 4.5,
      'L': 3.8, 'K': -3.9, 'M': 1.9, 'F': 2.8, 'P': -1.6, 'S': -0.8, 'T': -0.7, 'W': -0.9, 'Y': -1.3, 'V': 4.2}
SIDE = {('ASP', 'OD1'): -0.5, ('ASP', 'OD2'): -0.5, ('GLU', 'OE1'): -0.5, ('GLU', 'OE2'): -0.5, ('LYS', 'NZ'): 1.0,
        ('ARG', 'NE'): 1 / 3, ('ARG', 'NH1'): 1 / 3, ('ARG', 'NH2'): 1 / 3}
IONS = {'NA': 1.0, 'K': 1.0, 'MG': 2.0, 'CA': 2.0, 'ZN': 2.0, 'MN': 2.0, 'FE': 2.0, 'CU': 2.0, 'CL': -1.0}
COULOMB = 332.0636  # kcal·Å/(mol·e²)
KINDS = {'ses': 'Молекулярная поверхность (SES)', 'sas': 'Поверхность, доступная растворителю (SAS)'}
MODES = {'plain': 'Один цвет', 'hydrophobic': 'Гидрофобность (Кайт — Дулиттл)',
         'coulomb': 'Кулоновский потенциал (ε = 4r)', 'type': 'Тип остатка', 'chain': 'Цепь'}
TYPES = {'acid': ('DE', (0.878, 0.353, 0.310)), 'base': ('KRH', (0.247, 0.498, 0.878)),
         'polar': ('STNQCY', (0.373, 0.702, 0.420)), 'apolar': ('AVLIMFWPGUO', (0.910, 0.886, 0.816))}
CHAINS = ((0.396, 0.639, 0.851), (0.906, 0.592, 0.333), (0.471, 0.749, 0.455), (0.851, 0.412, 0.494),
          (0.643, 0.533, 0.812), (0.890, 0.788, 0.345), (0.384, 0.769, 0.765), (0.769, 0.588, 0.467))
PLAIN = (0.72, 0.77, 0.82)
GRID_POINTS = 24_000_000  # the grid is made coarser than 0.5 Å above this
MAX_ATOMS = 120_000


def _sphere(n):
    """The golden spiral of Bio.PDB.SASA: n points on the unit sphere."""
    k = np.arange(n)
    z = 1 - 1.0 / n - 2.0 * k / n
    longitude = pi * (3 - 5 ** 0.5) * k
    r = np.sqrt(1 - z * z)
    return np.stack([np.cos(longitude) * r, np.sin(longitude) * r, z], axis=1)


def radius(symbol):
    return RADII.get(symbol, OTHER)


def protein_atoms(molecule):
    """The atoms of the amino acids (not water, ions, ligands)."""
    from modules.compass.chemistry.protein_align import ONE

    info = molecule.residues
    if not info:
        raise ValueError(tr('В структуре нет остатков (она не из PDB) — поверхность белка строить не по чему.'))
    out = [k for k, a in enumerate(info) if a is not None and a.residue.upper() in ONE]
    if not out:
        raise ValueError(tr('В структуре нет аминокислот.'))
    if len(out) > MAX_ATOMS:
        raise ValueError(tr('Белок больше {} атомов — поверхность не строится.').format(MAX_ATOMS))
    return out


def _cells(centres, size):
    keys = np.floor(centres / size).astype(np.int64)
    table = {}
    for k, key in enumerate(map(tuple, keys)):
        table.setdefault(key, []).append(k)
    return keys, table


def _neighbours(i, keys, table):
    a, b, c = keys[i]
    out = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                out += table.get((a + dx, b + dy, c + dz), ())
    return out


def free_points(centres, radii, probe=PROBE, points=100):
    """[(free points of the sphere r + probe of each atom, their count)] (Shrake & Rupley)."""
    centres = np.asarray(centres, float)
    big = np.asarray(radii, float) + probe
    unit = _sphere(points)
    keys, table = _cells(centres, 2 * big.max() if len(big) else 1.0)
    out = []
    for i, (c, r) in enumerate(zip(centres, big)):
        dots = c + r * unit
        near = [j for j in _neighbours(i, keys, table) if j != i]
        if near:
            near = np.array(near)
            d = np.linalg.norm(centres[near] - c, axis=1)
            near = near[d < r + big[near]]
        free = np.ones(points, bool)
        for j in near:
            free &= ((dots - centres[j]) ** 2).sum(1) > big[j] ** 2
        out.append(dots[free])
    return out


def sasa(centres, radii, probe=PROBE, points=100):
    """The solvent-accessible area of each atom, Å²."""
    big = np.asarray(radii, float) + probe
    counts = np.array([len(f) for f in free_points(centres, radii, probe, points)], float)
    return 4 * pi * big ** 2 * counts / points


@dataclass(frozen=True)
class Areas:
    rows: tuple  # ((chain, number, insertion, residue), letter, area Å², relative or None)
    total: float
    polar: float  # of N, O, S and the H on them… simply: of the atoms that are not C or H on C
    apolar: float
    atoms: np.ndarray  # per atom of protein_atoms


def residue_areas(molecule, probe=PROBE, points=100):
    from modules.compass.chemistry.protein_align import ONE

    chosen = protein_atoms(molecule)
    centres = np.array([molecule.atoms[k].position for k in chosen], float)
    radii = np.array([radius(molecule.atoms[k].symbol) for k in chosen])
    area = sasa(centres, radii, probe, points)
    by = {}
    for k, a in zip(chosen, area):
        by.setdefault(molecule.residues[k].key, 0.0)
        by[molecule.residues[k].key] += float(a)
    rows = []
    for key, a in by.items():
        letter = ONE[key[3].upper()]
        top = MAX_ASA.get(letter)
        rows.append((key, letter, a, a / top if top else None))
    carbon = np.array([molecule.atoms[k].symbol == 'C' for k in chosen])
    apolar = float(area[carbon].sum())
    return Areas(tuple(rows), float(area.sum()), float(area.sum()) - apolar, apolar, area)


@dataclass(frozen=True)
class Surface:
    cube: object  # readers.cube.Cube: the field, its level
    owner: np.ndarray  # the atom (of the molecule) under each node, −1 far from all
    atoms: tuple  # the atoms of the protein (numbers in the molecule)
    level: float
    kind: str


def surface(molecule, kind='ses', step=None, probe=PROBE, points=150):
    """The grid of the SAS or the SES of the protein of molecule (§2)."""
    from modules.spectrum.readers.cube import Cube

    chosen = protein_atoms(molecule)
    centres = np.array([molecule.atoms[k].position for k in chosen], float)
    radii = np.array([radius(molecule.atoms[k].symbol) for k in chosen])
    big = radii + probe
    margin = big.max() + 1.5
    low, high = centres.min(0) - margin, centres.max(0) + margin
    if step is None:
        step = max(0.5, float(np.prod(high - low) / GRID_POINTS) ** (1 / 3))
    shape = tuple(int(np.ceil((high[k] - low[k]) / step)) + 1 for k in range(3))
    g = np.full(shape, -9.0, np.float32)
    owner = np.full(shape, -1, np.int64)
    for k, (c, r) in enumerate(zip(centres, big)):
        a = np.maximum(np.floor((c - r - low) / step).astype(int), 0)
        b = np.minimum(np.ceil((c + r - low) / step).astype(int) + 1, shape)
        axes = [low[d] + step * np.arange(a[d], b[d]) - c[d] for d in range(3)]
        value = r - np.sqrt(axes[0][:, None, None] ** 2 + axes[1][None, :, None] ** 2 + axes[2][None, None, :] ** 2)
        box = (slice(a[0], b[0]), slice(a[1], b[1]), slice(a[2], b[2]))
        better = value > g[box]
        g[box] = np.where(better, value, g[box])
        owner[box] = np.where(better, chosen[k], owner[box])
    if kind == 'sas':
        field, level = g + 1.0, 1.0
    else:
        dots = np.concatenate([f for f in free_points(centres, radii, probe, points) if len(f)] or [np.zeros((0, 3))])
        reach = int(np.ceil(probe / step)) + 1
        offsets = np.stack(np.meshgrid(*[np.arange(-reach, reach + 1)] * 3, indexing='ij'), -1).reshape(-1, 3)
        offsets = offsets[np.linalg.norm(offsets, axis=1) * step <= probe + 1.5 * step]
        d = np.full(g.size, 3 * probe, np.float32)
        dims = np.array(shape)
        for start in range(0, len(dots), 4000):
            part = dots[start:start + 4000]
            base = np.rint((part - low) / step).astype(np.int64)
            nodes = base[:, None, :] + offsets[None, :, :]
            ok = np.all((nodes >= 0) & (nodes < dims), axis=2)
            places = low + step * nodes
            dist = np.linalg.norm(places - part[:, None, :], axis=2)
            flat = np.ravel_multi_index(tuple(nodes[ok].T), shape)
            np.minimum.at(d, flat, dist[ok].astype(np.float32))
        field = np.where(g.ravel() > 0, d, 0.0).reshape(shape).astype(np.float32)
        level = probe
    cube = Cube(tr(KINDS[kind]), molecule, low, np.eye(3) * step, field[..., None], (1,), '')
    return Surface(cube, owner, tuple(chosen), level, kind)


def owners(s, vertices):
    """The atom under each vertex."""
    cube = s.cube
    step = float(cube.axes[0][0])
    index = np.rint((np.asarray(vertices, float) - cube.origin) / step).astype(int)
    index = np.clip(index, 0, np.array(s.owner.shape) - 1)
    found = s.owner[index[:, 0], index[:, 1], index[:, 2]]
    if np.any(found < 0):  # a vertex off the nodes kept: the nearest atom of the protein
        centres = np.array([cube.molecule.atoms[k].position for k in s.atoms])
        for v in np.nonzero(found < 0)[0]:
            found[v] = s.atoms[int(np.argmin(((centres - vertices[v]) ** 2).sum(1)))]
    return found


def charges(molecule):
    """(positions, charges) of the charged groups at pH 7 (§1)."""
    from modules.compass.chemistry.protein_align import ONE
    from modules.compass.chemistry.selection import residues as group

    info = molecule.residues
    out = {}
    first, last = {}, {}
    for key, atoms in group(info).items():
        name = key[3].upper()
        if name in ONE:
            first.setdefault(key[0], atoms)
            last[key[0]] = atoms
        elif name in IONS and len(atoms) == 1:
            out[atoms[0]] = IONS[name]
    for k, a in enumerate(info):
        if a is not None and (a.residue.upper(), a.name.upper()) in SIDE:
            out[k] = out.get(k, 0.0) + SIDE[(a.residue.upper(), a.name.upper())]
    for atoms in first.values():
        n = next((k for k in atoms if info[k].name.upper() == 'N'), None)
        if n is not None:
            out[n] = out.get(n, 0.0) + 1.0
    for atoms in last.values():
        ends = [k for k in atoms if info[k].name.upper() in ('O', 'OXT')]
        if any(info[k].name.upper() == 'OXT' for k in ends):
            for k in ends:
                out[k] = out.get(k, 0.0) - 1.0 / len(ends)
    keys = sorted(out)
    return np.array([molecule.atoms[k].position for k in keys], float).reshape(-1, 3), np.array([out[k] for k in keys])


def potential(points, molecule):
    """φ (kcal/(mol·e)) of the charged groups with ε = 4r at points."""
    where, q = charges(molecule)
    points = np.asarray(points, float)
    out = np.zeros(len(points))
    for start in range(0, len(points), 20000):
        part = points[start:start + 20000]
        r = np.linalg.norm(part[:, None, :] - where[None, :, :], axis=2)
        out[start:start + 20000] = COULOMB * (q[None, :] / (4 * np.maximum(r, 2.0) ** 2)).sum(1)
    return out


def _scale(values, limit, low, high):
    t = np.clip(np.asarray(values, float) / limit, -1, 1)[:, None]
    white = np.ones(3)
    return np.where(t < 0, white + (white - np.array(low)) * t, white + (np.array(high) - white) * t)


DARKCYAN, GOLDENROD = (0.0, 0.545, 0.545), (0.855, 0.647, 0.125)
RED, BLUE = (0.843, 0.188, 0.184), (0.173, 0.392, 0.784)


def colors(s, mesh, molecule, mode):
    """((n, 3) colours 0–1 of the vertices of mesh, legend) — legend: (left colour, right colour, left text, right
    text, unit) of a scale or None."""
    from modules.compass.chemistry.protein_align import ONE

    if mode not in MODES:
        raise ValueError(mode)
    n = len(mesh.vertices)
    if mode == 'plain':
        return np.tile(PLAIN, (n, 1)), None
    if mode == 'coulomb':
        atoms = owners(s, mesh.vertices)
        centres = np.array([molecule.atoms[k].position for k in atoms])
        normals = np.asarray(mesh.normals, float)
        out = np.sign(((mesh.vertices - centres) * normals).sum(1))[:, None]
        out[out == 0] = 1.0
        values = potential(mesh.vertices + PROBE * out * normals, molecule)
        return _scale(values, 10.0, RED, BLUE), (RED, BLUE, '−10', '+10', tr('ккал/(моль·e)'))
    info = molecule.residues
    atoms = owners(s, mesh.vertices)
    letters = [ONE.get(info[k].residue.upper(), 'X') for k in atoms]
    if mode == 'hydrophobic':
        values = np.array([KD.get(x, 0.0) for x in letters])
        return _scale(values, 4.5, DARKCYAN, GOLDENROD), (DARKCYAN, GOLDENROD, '−4,5', '+4,5', tr('гидрофобность'))
    if mode == 'type':
        table = {x: rgb for letters_, rgb in TYPES.values() for x in letters_}
        return np.array([table.get(x, PLAIN) for x in letters]), None
    names = sorted({info[k].chain for k in s.atoms})
    index = {c: k for k, c in enumerate(names)}
    return np.array([CHAINS[index[info[k].chain] % len(CHAINS)] for k in atoms]), None


def report(areas, title, top=15):
    lines = [tr('Площадь, доступная растворителю (Шрейк — Рапли, зонд 1,4 Å, радиусы Бонди): {:.0f} Å²').format(areas.total),
             tr('неполярная (атомы C): {:.0f} Å² ({:.0f} %); полярная: {:.0f} Å² ({:.0f} %)').format(
                 areas.apolar, 100 * areas.apolar / max(areas.total, 1e-9), areas.polar,
                 100 * areas.polar / max(areas.total, 1e-9)),
             tr('остатков: {}; открытых (больше 25 % своей площади): {}; спрятанных (меньше 5 %): {}').format(
                 len(areas.rows), sum(1 for r in areas.rows if r[3] is not None and r[3] > 0.25),
                 sum(1 for r in areas.rows if r[3] is not None and r[3] < 0.05)), '',
             tr('Самые открытые остатки:')]
    ranked = sorted((r for r in areas.rows if r[3] is not None), key=lambda r: -r[3])[:top]
    for key, letter, area, rel in ranked:
        lines.append(f'  {key[3]} {key[1]}{key[2]} {key[0]}'.rstrip() + f'   {area:6.1f} Å²   {100 * rel:5.0f} %')
    lines += ['', tr('Относительная площадь — к остатку в Gly-X-Gly (Tien и др., 2013). Вся таблица — «Сохранить CSV…».')]
    return '\n'.join(lines)


def csv_text(areas):
    lines = ['chain,number,insertion,residue,letter,sasa_A2,relative']
    for key, letter, area, rel in areas.rows:
        lines.append(f'{key[0]},{key[1]},{key[2]},{key[3]},{letter},{area:.2f},' + ('' if rel is None else f'{rel:.3f}'))
    return '\n'.join(lines) + '\n'
