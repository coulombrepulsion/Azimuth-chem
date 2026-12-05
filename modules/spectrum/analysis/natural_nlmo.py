"""Natural localized molecular orbitals (NLMO) of the NBO computed here (natural_bonds.py): each Lewis NBO with the
«tail» of its delocalization — the semi-localized orbitals that are exactly occupied.

§1 THEORY
    Reed, Weinhold, J. Chem. Phys. 83, 1736 (1985); the manual of NBO 7, «NLMO». An NBO of the Lewis structure holds a
    little less than a pair (the amide lone pair of nitrogen 1.75 e); what it lacks sits on the non-Lewis NBOs it
    donates to (the C=O antibond: its E(2)). The NLMO of a Lewis NBO takes that part back: in the orthonormal basis
    of the NBOs the density matrix P is brought to block form — no element between a Lewis NBO i and a non-Lewis
    NBO j — by 2 × 2 Jacobi rotations of the two orbitals, tan 2θ = 2 P_ij / (P_ii − P_jj), the one of i keeping the
    larger occupancy; a rotation undoes a little of the earlier ones, so the sweeps go on until the largest such
    element is below TOLERANCE. For the density of one determinant (P idempotent) the Lewis orbitals are then exactly
    occupied (2 e, one spin 1 e) and are the NLMOs: an orthonormal set spanning the occupied space, each from one NBO —
    «% from parent NBO» the square of its coefficient on that NBO (the formamide of the manual: the bonds 99.4–99.96,
    LP(1) N 90.3 — 10 % on the C=O antibond: the amide resonance). The atomic contributions are the squares of its NAO
    coefficients summed by atom.
§2 ALGORITHM
    compute(part): P = Vᵀ D V (V the NBOs in the NAO basis, D the density there — Part.nao, Part.density); a sweep
    rotates every pair (i Lewis, j non-Lewis) whose |P_ij| > TOLERANCE, the largest first; at most SWEEPS sweeps. The
    vectors in the basis of the file: Part.basis @ V @ T. A density of a correlated method (not idempotent) leaves the
    Lewis block not diagonal: its largest element is said (off_diagonal), as NBO prints it.
§4 SPECIFICATION
    compute(part) -> Nlmos(spin, items (Nlmo(number, parent (nbo.Nbo), occupancy, parent_share %, atoms ((atom,
    %), …) the largest first)), vectors (in the basis of the file, a column each), off_diagonal, sweeps);
    orbital_set(source, nlmos, symbols) -> OrbitalSet (drawn on the model as any orbital). ValueError: NBOs read from
    the output of the NBO program (no vectors).
§7 TESTS tests/spectrum/test_nlmo.py — formamide RHF/3-21G of the example «NLMO» of the NBO 7 manual.
"""

from dataclasses import dataclass

import numpy as np

from modules.spectrum.analysis import nbo

TOLERANCE = 1e-10
SWEEPS = 200
SHOWN = 0.01  # % — the smallest atomic contribution kept in the list


@dataclass(frozen=True)
class Nlmo:
    number: int  # of the parent NBO
    parent: object  # nbo.Nbo
    occupancy: float
    parent_share: float  # %
    atoms: tuple  # ((atom index, %), …), the largest first


@dataclass(frozen=True)
class Nlmos:
    spin: str
    items: tuple
    vectors: object
    off_diagonal: float
    sweeps: int


def compute(part):
    if getattr(part, 'nao', None) is None or getattr(part, 'density', None) is None:
        raise ValueError('у этих NBO нет векторов: они прочитаны из вывода программы NBO, а не посчитаны здесь')
    v = np.asarray(part.nao, dtype=float)
    p = v.T @ np.asarray(part.density, dtype=float) @ v
    numbers = sorted(part.orbitals)
    lewis = np.array([nbo.lewis(part.orbitals[k].kind) for k in numbers])
    lw, nl = np.where(lewis)[0], np.where(~lewis)[0]
    t = np.eye(len(numbers))
    sweeps = 0
    for sweeps in range(1, SWEEPS + 1):
        block = np.abs(p[np.ix_(lw, nl)])
        if not block.size or block.max() < TOLERANCE:
            break
        found = np.argwhere(block > TOLERANCE)
        order = np.argsort(-block[found[:, 0], found[:, 1]])
        for a, b in found[order]:
            i, j = lw[a], nl[b]
            pij = p[i, j]
            if abs(pij) < TOLERANCE:
                continue
            theta = 0.5 * np.arctan2(2.0 * pij, p[i, i] - p[j, j])
            c, s = np.cos(theta), np.sin(theta)
            pi, pj = p[:, i].copy(), p[:, j].copy()  # the columns, then the rows (P symmetric)
            p[:, i], p[:, j] = c * pi + s * pj, -s * pi + c * pj
            ri, rj = p[i, :].copy(), p[j, :].copy()
            p[i, :], p[j, :] = c * ri + s * rj, -s * ri + c * rj
            ti, tj = t[:, i].copy(), t[:, j].copy()
            t[:, i], t[:, j] = c * ti + s * tj, -s * ti + c * tj
    lewis_block = p[np.ix_(lw, lw)]
    off = float(np.abs(lewis_block - np.diag(np.diag(lewis_block))).max()) if len(lw) > 1 else 0.0
    off = max(off, float(np.abs(p[np.ix_(lw, nl)]).max()) if lw.size and nl.size else 0.0)
    nao = v @ t[:, lw]
    owners = np.asarray(part.owners)
    items = []
    for column, i in enumerate(lw):
        weights = nao[:, column] ** 2
        shares = {}
        for atom in np.unique(owners):
            share = float(weights[owners == atom].sum() * 100.0)
            if share >= SHOWN:
                shares[int(atom)] = share
        items.append(Nlmo(numbers[i], part.orbitals[numbers[i]], float(p[i, i]), float(t[i, i] ** 2 * 100.0),
                          tuple(sorted(shares.items(), key=lambda x: -x[1]))))
    return Nlmos(part.spin, tuple(items), np.asarray(part.basis) @ nao, off, sweeps)


def orbital_set(source, nlmos, symbols, title=''):
    """The NLMOs as an OrbitalSet of the result: number of the parent NBO, the label «NLMO …» as the symmetry."""
    from dataclasses import replace

    from modules.spectrum.analysis.orbitals import Orbital

    orbitals = tuple(Orbital(n.number, nlmos.spin or 'alpha', n.parent.energy if n.parent.energy is not None else 0.0,
                             n.occupancy, 'NLMO ' + nbo.label(n.parent, symbols)) for n in nlmos.items)
    return replace(source, title=title or 'NLMO', orbitals=orbitals, coefficients=np.asarray(nlmos.vectors),
                   source='NLMO', unlisted=None, point_group='', symmetry_source='program')
