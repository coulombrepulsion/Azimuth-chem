"""Bader charges of a crystal: the electron density on the grid of its cell divided into the basins of its maxima.

§1 THEORY
    In the theory of atoms in molecules (R. F. W. Bader, Atoms in Molecules, Oxford 1990) the atom is the basin of a
    maximum of the electron density ρ — the points whose path of the steepest ascent ends in it; the basins are bounded
    by the surfaces of zero flux of ∇ρ. The charge of an atom q = Z − N, N = ∫ρ over its basin; with a pseudopotential Z
    is the valence charge of it (Z_val of the pseudopotential: the core electrons are not in ρ). The on-grid method
    (G. Henkelman, A. Arnaldsson, H. Jónsson, Comput. Mater. Sci. 36, 354, 2006; W. Tang, E. Sanville, G. Henkelman,
    J. Phys.: Condens. Matter 21, 084204, 2009): from each point of the grid the step goes to the neighbour of the
    26 around it with the largest rise (ρ_n − ρ_0)/|r_n − r_0|; a point without a rising neighbour is a maximum. Its
    error comes from the directions of the grid (a few hundredths of e for a grid of ~0.1 Å, less on finer grids); the
    sums N over the cell equal ∫ρ exactly. With a pseudopotential the valence density alone may have a maximum away
    from the nuclei or none at a nucleus of a cation that gave away its electrons: the reference density for the
    basins (Tang et al.) is then the density with the cores (QE pp.x, plot_num = 21, PAW only), the charges still
    summed of the valence one. A maximum is the atom nearest to it (by the shortest image in the cell); one farther
    than NEAR from every atom is a non-nuclear maximum — its electrons go to that nearest atom and are reported.
§2 ALGORITHM
    read_cube(text) — a Gaussian cube (QE pp.x output_format = 6): the atoms and the origin, three axes of the grid
    (bohr), the values in the order of the axes, the last fastest. partition(rho, axes, atoms, reference=None):
    the cell = n_i · axis_i; for each of the 26 shifts the rise over the distance, the best one per point (numpy, the
    grid rolled periodically); the index of the point it goes to; then the pointers jumped (p ← p[p]) until no point
    moves — each point ends at its maximum (log₂ of the longest path steps). The maxima assigned to atoms by the
    nearest image; N_atom = Σ ρ · dV over its points, dV = det(axes); the volume of the basin = points · dV.
    charges(electrons, valence) — q = Z_val − N.
§4 SPECIFICATION
    Cube(atoms [(Z, (x, y, z) bohr)], origin (3,) bohr, axes 3×3 bohr (a row a step), values (n1, n2, n3));
    read_cube(text) -> Cube (ValueError); partition(rho, axes, atoms, reference=None) -> Basins(electrons (n_atoms,),
    volumes (n_atoms,) bohr³, maxima int, non_nuclear int, total float, distance float — the farthest maximum of an
    atom, bohr); charges(electrons, valence) -> [q].
§7 TESTS
    tests/compass/test_bader.py — Gaussians in a cell (the basins known), a cube written and read back; the NaCl of
    Quantum ESPRESSO (tests/data/qe/bader) when it is there.
"""

from dataclasses import dataclass

import numpy as np

BOHR = 0.529177210903  # Å
NEAR = 1.6  # bohr: a maximum farther than this from every atom is non-nuclear
SMALL = 0.01  # e: a maximum with fewer electrons in its basin is noise, not counted among the maxima


@dataclass(frozen=True)
class Cube:
    atoms: tuple  # ((Z, (x, y, z)) …) bohr
    origin: np.ndarray
    axes: np.ndarray  # 3 × 3, a row the step of one axis, bohr
    values: np.ndarray  # (n1, n2, n3)


@dataclass(frozen=True)
class Basins:
    electrons: np.ndarray  # per atom
    volumes: np.ndarray  # bohr³ per atom
    maxima: int
    non_nuclear: int
    total: float  # Σ ρ dV of the cell
    distance: float  # bohr: the farthest maximum that was given to an atom


def read_cube(text):
    lines = text.splitlines()
    try:
        head = lines[2].split()
        count = int(head[0])
        origin = np.array([float(v) for v in head[1:4]])
        sizes, axes = [], []
        for k in range(3):
            parts = lines[3 + k].split()
            sizes.append(int(parts[0]))
            axes.append([float(v) for v in parts[1:4]])
        if any(n < 0 for n in sizes):
            raise ValueError('сетка в ангстремах не поддерживается')
        atoms = []
        for k in range(abs(count)):
            parts = lines[6 + k].split()
            atoms.append((int(float(parts[0])), (float(parts[2]), float(parts[3]), float(parts[4]))))
        start = 6 + abs(count) + (1 if count < 0 else 0)
        values = np.array(' '.join(lines[start:]).split(), dtype=float)
    except (IndexError, ValueError) as exc:
        raise ValueError(f'файл cube не читается: {exc}') from None
    n = int(np.prod(sizes))
    if values.size < n or n == 0:
        raise ValueError(f'в файле cube {values.size} значений вместо {n}')
    return Cube(tuple(atoms), origin, np.array(axes), values[:n].reshape(sizes))


# the 26 neighbours of a point: the shifts along the three axes
SHIFTS = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) != (0, 0, 0)]


def _ascent(reference, axes):
    """The flat index of the point each point steps to (itself at a maximum)."""
    shape = reference.shape
    best = np.zeros(shape)
    target = np.arange(reference.size).reshape(shape)
    index = target.copy()
    for shift in SHIFTS:
        length = float(np.linalg.norm(np.asarray(shift, float) @ axes))
        # the value of the neighbour at +shift seen from each point: the grid rolled by −shift
        neighbour = np.roll(reference, tuple(-s for s in shift), axis=(0, 1, 2))
        rise = (neighbour - reference) / length
        better = rise > best
        if better.any():
            best[better] = rise[better]
            target[better] = np.roll(index, tuple(-s for s in shift), axis=(0, 1, 2))[better]
    return target.ravel()


def _cell_distance(points, centre, cell):
    """The shortest distance (bohr) of each of points (m, 3) to centre over the images of the cell."""
    inverse = np.linalg.inv(cell)
    delta = (points - centre) @ inverse
    delta -= np.round(delta)
    return np.linalg.norm(delta @ cell, axis=1)


def partition(rho, axes, atoms, reference=None, origin=None):
    rho = np.asarray(rho, float)
    axes = np.asarray(axes, float)
    guide = rho if reference is None else np.asarray(reference, float)
    if guide.shape != rho.shape:
        raise ValueError('опорная плотность на другой сетке')
    pointer = _ascent(guide, axes)
    for _ in range(64):  # pointer jumping: log2 of the longest path
        jumped = pointer[pointer]
        if np.array_equal(jumped, pointer):
            break
        pointer = jumped
    roots, owner = np.unique(pointer, return_inverse=True)
    shape = rho.shape
    cell = axes * np.array(shape)[:, None]
    origin = np.zeros(3) if origin is None else np.asarray(origin, float)
    grid = np.array(np.unravel_index(roots, shape)).T  # (m, 3) indices of the maxima
    places = origin + grid @ axes
    centres = np.array([p for _z, p in atoms], float)
    if not len(centres):
        raise ValueError('в ячейке нет атомов')
    distances = np.array([_cell_distance(places, c, cell) for c in centres])  # (atoms, maxima)
    nearest = distances.argmin(axis=0)
    gap = distances.min(axis=0)
    dv = abs(float(np.linalg.det(axes)))
    weight = np.bincount(owner, weights=rho.ravel(), minlength=len(roots)) * dv
    points = np.bincount(owner, minlength=len(roots))
    electrons = np.bincount(nearest, weights=weight, minlength=len(centres))
    volumes = np.bincount(nearest, weights=points * dv, minlength=len(centres))
    real = weight > SMALL  # a maximum of the noise of a flat density (vacuum, the far tails) is not counted
    return Basins(electrons, volumes, int(real.sum()), int(((gap > NEAR) & real).sum()), float(weight.sum()),
                  float(gap[real].max()) if real.any() else 0.0)


def charges(electrons, valence):
    return [float(z) - float(n) for z, n in zip(valence, electrons)]


def valences(pw_text):
    """{element: Z_val} of the table «atomic species   valence    mass     pseudopotential» of pw.out (the label of a
    species — Fe1, Fe2 of a magnetic order — taken to its element)."""
    import re

    found = {}
    block = re.search(r'atomic species\s+valence\s+mass\s+pseudopotential\s*\n(.*?)(?:\n\s*\n)', pw_text or '', re.S)
    if not block:
        return found
    for line in block.group(1).splitlines():
        parts = line.split()
        if len(parts) >= 2:
            element = re.match(r'[A-Z][a-z]?', parts[0])
            try:
                if element:
                    found.setdefault(element.group(0), float(parts[1]))
            except ValueError:
                continue
    return found


def write_cube(atoms, axes, values, origin=(0.0, 0.0, 0.0), title='Azimuth'):
    """A Gaussian cube of the values (n1, n2, n3) — for the tests and for a density computed here."""
    values = np.asarray(values, float)
    lines = [title, 'density', f'{len(atoms):5d} ' + ' '.join(f'{v:12.6f}' for v in origin)]
    for n, axis in zip(values.shape, np.asarray(axes, float)):
        lines.append(f'{n:5d} ' + ' '.join(f'{v:12.6f}' for v in axis))
    for z, (x, y, w) in atoms:
        lines.append(f'{int(z):5d} {float(z):12.6f} {x:12.6f} {y:12.6f} {w:12.6f}')
    flat = values.reshape(values.shape[0] * values.shape[1], values.shape[2])
    for row in flat:
        for k in range(0, len(row), 6):
            lines.append(' '.join(f'{v:13.5E}' for v in row[k:k + 6]))
    return '\n'.join(lines) + '\n'
