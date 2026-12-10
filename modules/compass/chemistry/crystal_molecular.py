"""A molecular crystal from a molecule (0.375.0, the owner: «можно сделать возможность создания своего кристалла
молекулярного — делать молекулу и задавать пространственную группу симметрии с параметрами ячейки»).

§1 PURPOSE
    «Новый кристалл…» (crystal_builder.py) takes the atoms of the asymmetric unit in fractional coordinates — fine for
    NaCl, hopeless for a molecule of thirty atoms. Here the molecule of a tab (Cartesian, Å) is put into the cell as the
    asymmetric unit: its centre (the mean of its atoms) at a fractional point, its orientation as in the tab; the
    operations of the space group make the other molecules of the cell.
§2 ALGORITHM
    asymmetric_atoms: f = (r − r̄)·M⁻¹ + centre, M — the rows of the cell vectors (crystal._cell_vectors), so that
    r = f·M. packing: every operation of the group applied to the fractional coordinates of the molecule gives a
    copy; a copy that falls on the molecule itself (every atom on an atom of its element, 0.1 Å, modulo the lattice —
    the molecule on a special position whose symmetry it has) is the molecule; the others, kept once each, are the
    Z molecules of the cell. Contacts: every atom of the molecule against every atom of every copy shifted by the
    lattice vectors −2…2 (the molecule itself without shift excluded); the shortest distance and the smallest ratio
    d / (R_i + R_j) of the radii of Bondi (molecular_size.BONDI; 1.8 Å for an element without one).
    fit_cell: the free lengths of the cell (crystal_builder.free) multiplied by one factor s, the molecule refitted
    into each cell; the smallest s on a grid 0.25…8 (×1.06) whose smallest ratio reaches TARGET, then bisection.
§3 APPLICATIONS
    modules/compass/actions/crystal_builder_window.py: «Молекула из вкладки…», «Центр молекулы», «Подобрать ячейку»,
    the line «Молекул в ячейке … ближайший контакт …»; «Построить → Молекулярный кристалл…» of both pages of Compass.
§4 SPECIFICATION
    asymmetric_atoms(molecule, cell, centre) -> [crystal_builder.Atom]; molecule — [(symbol, x, y, z)] in Å.
    packing(entry, cell, atoms) -> Packing(z, shortest, ratio, pair) — pair: (symbol, symbol) of the shortest ratio.
    fit_cell(entry, cell, molecule, centre, target=TARGET) -> Cell | None (None — no factor up to 8 is enough).
§6 NOTES
    TARGET 0.8: the shortest contacts of organic crystals are about 0.8–0.9 of the sum of the radii of Bondi
    (H…H ≈ 2.0–2.2 Å, the hydrogen bonds O–H…O shorter); a cell fitted so is a start for an optimization of the cell
    (Секстант: CP2K or Quantum ESPRESSO, «Оптимизация ячейки»), not a crystal structure.
§7 TESTS tests/compass/test_crystal_molecular.py.
"""

from dataclasses import dataclass

import numpy as np

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_builder as cb
from modules.compass.chemistry import space_groups
from modules.compass.chemistry.molecular_size import BONDI

TARGET = 0.8
SAME = 0.1  # Å: a copy whose atoms all lie on atoms of the molecule is the molecule
RANGE = (-2, -1, 0, 1, 2)


@dataclass(frozen=True)
class Packing:
    z: int
    shortest: float
    ratio: float
    pair: tuple


def _matrix(cell):
    return np.array(cr._cell_vectors(cell.a, cell.b, cell.c, cell.alpha, cell.beta, cell.gamma), dtype=float)


def asymmetric_atoms(molecule, cell, centre=(0.25, 0.25, 0.25)):
    """The molecule [(symbol, x, y, z) Å] as the atoms of the asymmetric unit: its centre at the fractional point."""
    if not molecule:
        raise ValueError('no atoms')
    r = np.array([[float(x), float(y), float(z)] for _, x, y, z in molecule])
    f = (r - r.mean(axis=0)) @ np.linalg.inv(_matrix(cell)) + np.array(centre, dtype=float)
    return [cb.Atom(symbol, float(a), float(b), float(c)) for (symbol, *_), (a, b, c) in zip(molecule, f)]


def _copies(entry, atoms):
    """The fractional coordinates of the molecule after every operation of the group (n × 3 each)."""
    f = np.array([[a.x, a.y, a.z] for a in atoms])
    out = []
    for text in space_groups.operations(entry):
        rows, shifts = cr.operation(text)
        out.append(f @ np.array(rows, dtype=float).T + np.array([float(s) for s in shifts]))
    return out


def _same(m, symbols, first, second):
    """second is first moved by a lattice vector with its atoms permuted among atoms of one element."""
    shift = np.round(second.mean(axis=0) - first.mean(axis=0))
    moved = (second - shift) @ m
    here = first @ m
    for i, point in enumerate(moved):
        d = np.linalg.norm(here - point, axis=1)
        if not any(d[j] < SAME and symbols[j] == symbols[i] for j in range(len(symbols))):
            return False
    return True


def packing(entry, cell, atoms):
    """Z and the shortest contact between the molecule and the others of the crystal (§2)."""
    m = _matrix(cell)
    symbols = [a.symbol for a in atoms]
    copies = _copies(entry, atoms)
    original = copies[0]  # the first operation is x,y,z
    distinct = [original]
    for copy in copies[1:]:
        if not any(_same(m, symbols, kept, copy) for kept in distinct):
            distinct.append(copy)
    radii = np.array([BONDI.get(s, 1.8) for s in symbols])
    sums = radii[:, None] + radii[None, :]
    here = original @ m
    shortest, ratio, pair = None, None, ('', '')
    for k, copy in enumerate(distinct):
        for i in RANGE:
            for j in RANGE:
                for n in RANGE:
                    if k == 0 and i == j == n == 0:
                        continue
                    there = (copy + np.array([i, j, n], dtype=float)) @ m
                    d = np.linalg.norm(here[:, None, :] - there[None, :, :], axis=2)
                    q = d / sums
                    low = float(d.min())
                    if shortest is None or low < shortest:
                        shortest = low
                    a, b = np.unravel_index(int(q.argmin()), q.shape)
                    if ratio is None or q[a, b] < ratio:
                        ratio, pair = float(q[a, b]), (symbols[a], symbols[b])
    return Packing(len(distinct), float(shortest), float(ratio), pair)


def _scaled(entry, cell, s):
    free = cb.free(entry)
    lengths = {k: getattr(cell, k) * (s if k in free else 1.0) for k in ('a', 'b', 'c')}
    return cb.cell(entry, lengths['a'], lengths['b'], lengths['c'], cell.alpha, cell.beta, cell.gamma)


def fit_cell(entry, cell, molecule, centre=(0.25, 0.25, 0.25), target=TARGET):
    """The cell with its free lengths scaled so that the shortest contact reaches target of the sum of the radii."""
    def ratio(s):
        scaled = _scaled(entry, cell, s)
        return packing(entry, scaled, asymmetric_atoms(molecule, scaled, centre)).ratio

    s, low = 0.25, None
    while s <= 8.0:
        if ratio(s) >= target:
            break
        low, s = s, s * 1.06
    else:
        return None
    if low is not None:
        high = s
        for _ in range(25):
            mid = (low + high) / 2
            if ratio(mid) >= target:
                high = mid
            else:
                low = mid
        s = high
    return _scaled(entry, cell, s)
