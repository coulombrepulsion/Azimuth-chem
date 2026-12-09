"""Natural atomic orbitals and the natural population analysis (NAO, NPA) of a wavefunction — computed here, without
the NBO program: the natural charges and electron configurations of any result with orbitals.

§1 THEORY
    Reed, Weinstock, Weinhold, J. Chem. Phys. 83, 735 (1985). The density operator in the basis of the atomic
    functions is the matrix P = S D S (D = Σ n_i C_i C_iᵀ, S the overlap). For each atom A and angular momentum l the
    block of P and of S over the functions of A with that l, averaged over the 2l + 1 components m (the atom is made
    spherical), gives by P̄ c = w S̄ c the pre-natural atomic orbitals and their occupancies w. They are orthogonal on
    one atom but not between atoms. The natural minimal basis (NMB) — the orbitals of the shells the free atom fills
    (1s; 1s 2s 2p for Li–Ne; … the d of a transition metal) — is orthogonalized symmetrically with weights w,
    O = W (W S W)^−1/2 (the occupancy-weighted symmetric orthogonalization, OWSO: the well occupied orbitals change
    least) — in NBO 5–7 the cores first and the valence orbitals, made orthogonal to them, after (scheme 'nbo7', by
    default: divinylbenzene as NBO 7.0.10 to 1e-5 e), in NBO 3.1 the whole NMB at once ('nbo3': water as NBO 3.1 of
    Gaussian 16 to 1e-5 e; the two differ by 0.004 e); the rest — the natural Rydberg basis (NRB) — is first made
    orthogonal to the NMB (Gram–Schmidt), its natural character restored (its m-averaged atomic blocks diagonalized
    again) and then made orthogonal among itself by OWSO with those occupancies (methylamine RHF/3-21G: the natural
    charges of the manual of NBO to 1e-5 e). In the orthonormal set so made, the averaged blocks of P are
    diagonalized once more (the «restoration of natural character»): the NAOs and their occupancies, which add up to N.
    The natural population of an atom is the sum of the occupancies of its NAOs, its natural charge Z_A − that (Z_A
    effective with an ECP: the electrons of the core are not counted, as NBO). An open shell: the NAOs of the total
    density; the spin density of an atom — the α minus the β populations of its NAOs. Cartesian d (f) shells hold an
    s (p) component r²: it is split off and counted with the s (p) functions of the atom, as NBO does.
§2 ALGORITHM
    as §1; the generalized eigenproblems by S̄^−1/2; OWSO by the eigenvectors of W S W, weights below 1e-8 raised
    to 1e-8. Core and valence among the NMB orbitals of an atom: by the energy of the NAO, ⟨φ|F|φ⟩ with the Fock
    matrix F = S C ε Cᵀ S of the orbitals (α for an open shell), the lowest are the core; without energies — by
    occupancy.
§4 SPECIFICATION
    Nao(atom (from 0), l, label 'Cor( 1s)' | 'Val( 2p)' | 'Ryd( 3s)', occupancy (of all its 2l + 1 components),
        energy hartree | None); Npa(symbols, charges, populations (core, valence, rydberg) per atom, configurations
        ('[core]2s( 1.10)2p( 2.89)'), spins | None, naos (tuple of Nao), basis (nbasis, nnao): the NAOs (each m) in
        the functions of the file, occupancies (nnao), owners (the atom of each column), labels ((atom, l, label) of
        each column)). minimal_shells(z) -> [(n, l)] of the natural minimal basis; valence_shells(z).
    analyse(orbital_set, scheme='nbo7' | 'nbo3') -> Npa. ValueError: an orbital set without overlap (MOPAC) or a basis this does not know.
    wiberg(orbital_set, npa) -> (W (natoms × natoms, zero diagonal), totals per atom) — the Wiberg bond indices in the
        NAO basis (0.374.0; NBO: BNDIDX): W_AB = Σ_{i∈A, j∈B} P_ij², P the density matrix in the NAOs (Wiberg,
        Tetrahedron 24, 1083, 1968); an open shell — 2 Σ (P^α_ij² + P^β_ij²) = Σ (P_ij² + P^s_ij²), P^s the spin
        density, which is P² for a closed shell. Methylamine RHF/3-21G as the manual of NBO to 1e-4.
§6 NOTES
    Checked against NBO 7.0.10 with ORCA 5.0.4 (cclib test data, the same wavefunctions: divinylbenzene B3LYP/STO-3G
    and its cation, charges and spin densities to 2e-5 e) and NBO 3.1 of Gaussian 16 (water, scheme 'nbo3', to
    1e-5 e) — tests/spectrum/test_natural.py.
"""

from dataclasses import dataclass
from math import comb

import numpy as np

from modules.spectrum.analysis.gto import _metric, cartesian, pure_order, solid_harmonic

FLOOR = 1e-8  # the smallest weight of OWSO
LETTERS = 'spdfghi'
# the natural minimal basis (NMB): the shells of the free atom up to its valence shell — all ns and np of its period
# (the p of Li, Be, Na, Mg … too: NBO counts them as valence), a filled or filling (n−1)d and (n−2)f; the np of a
# transition metal is Rydberg (its valence is ns (n−1)d)
NOBLE = (0, 2, 10, 18, 36, 54, 86, 118)
D_FROM = {4: 21, 5: 39, 6: 57, 7: 89}  # the first element whose (period − 1)d is in the minimal basis
F_FROM = {6: 57, 7: 89}  # … whose (period − 2)f is


def _transition(z):
    return 21 <= z <= 30 or 39 <= z <= 48 or 57 <= z <= 80 or 89 <= z <= 112


def minimal_shells(z):
    """[(n, l)] of the natural minimal basis of the element z."""
    period = next(k for k in range(1, len(NOBLE)) if z <= NOBLE[k])
    shells = [(n, 0) for n in range(1, period + 1)]
    shells += [(n, 1) for n in range(2, period + 1) if not (n == period and _transition(z))]
    shells += [(n, 2) for n in range(3, period) if n < period - 1 or z >= D_FROM.get(period, 10 ** 3)]
    shells += [(n, 3) for n in range(4, period - 1) if n < period - 2 or z >= F_FROM.get(period, 10 ** 3)]
    return sorted(shells, key=lambda s: (s[1], s[0]))


def valence_shells(z):
    period = next(k for k in range(1, len(NOBLE)) if z <= NOBLE[k])
    out = {(period, 0)}
    if period > 1:
        out.add((period, 1) if not _transition(z) else (period - 1, 2))
    if F_FROM.get(period, 10 ** 3) <= z and (57 <= z <= 71 or 89 <= z <= 103):
        out.add((period - 2, 3))
    return out


def _core_removed(z, electrons):
    """The shells (n, l) an ECP of this many electrons takes away: the lowest ones, in the order of their energy
    (1s 2s 2p 3s 3p 3d 4s 4p 4d 4f 5s 5p 5d — by n, then l, as the cores of the ECPs are cut: 2, 10, 28, 46, 60, 78)."""
    removed = []
    for n, l in sorted({(n, l) for n in range(1, 8) for l in range(0, min(n, 4))}):
        if electrons <= 0:
            break
        removed.append((n, l))
        electrons -= 2 * (2 * l + 1)
    return removed


@dataclass(frozen=True)
class Nao:
    atom: int
    l: int
    label: str
    occupancy: float  # of all its 2l + 1 components
    energy: float | None


@dataclass(frozen=True, eq=False)
class Npa:
    symbols: tuple
    charges: tuple
    populations: tuple  # (core, valence, rydberg) per atom
    configurations: tuple
    spins: tuple | None
    naos: tuple
    basis: np.ndarray
    occupancies: np.ndarray
    owners: np.ndarray
    labels: tuple = ()  # (atom, l, label of its NAO) of every column of basis


def _split(shell):
    """The functions of a shell as (l, m-index, coefficients over the functions of the shell): a pure shell as it is,
    a Cartesian shell of l ≥ 2 as its 2l + 1 pure parts and r² times the pure parts of l − 2 (and r⁴ … of l − 4)."""
    l = shell.l
    if l < 2 or shell.pure:
        return [(l, k, np.eye(shell.size)[k]) for k in range(shell.size)]
    monomials = cartesian(l)
    metric = _metric(monomials)
    scale = np.sqrt(np.diag(metric))  # a Cartesian function is its monomial / √D_kk
    rows = []
    for lower in range(l, -1, -2):
        power = (l - lower) // 2
        for k, m in enumerate(pure_order(lower)):
            poly = {}
            for mono, c in solid_harmonic(lower, m).items():  # times (x² + y² + z²)^power
                for i in range(power + 1):
                    for j in range(power + 1 - i):
                        key = (mono[0] + 2 * i, mono[1] + 2 * j, mono[2] + 2 * (power - i - j))
                        poly[key] = poly.get(key, 0.0) + c * comb(power, i) * comb(power - i, j)
            vector = np.array([poly.get(mono, 0.0) for mono in monomials])
            vector /= np.sqrt(vector @ metric @ vector)
            rows.append((lower, k, vector * scale))
    return rows


def _inverse_sqrt(m):
    w, v = np.linalg.eigh((m + m.T) / 2)
    w = np.clip(w, 1e-12, None)
    return (v / np.sqrt(w)) @ v.T


def _owso(vectors, s, weights):
    """Occupancy-weighted symmetric orthogonalization of the columns of vectors in the metric s: T = W (W M W)^−1/2
    with M = Vᵀ S V, by the polar factor of A = M^1/2 W (M^1/2 T = U Vᵀ for A = U Σ Vᵀ) — the same matrix, but
    stable when weights are near zero (Rydberg orbitals)."""
    if vectors.shape[1] == 0:
        return vectors
    metric = vectors.T @ s @ vectors
    w, v = np.linalg.eigh((metric + metric.T) / 2)
    w = np.clip(w, 1e-14, None)
    half, inverse = (v * np.sqrt(w)) @ v.T, (v / np.sqrt(w)) @ v.T
    u, _, vt = np.linalg.svd(half * np.clip(weights, FLOOR, None)[None, :])
    return vectors @ (inverse @ u @ vt)


def _blocks(groups, p, s):
    """For every (atom, l) group — m-components × radial functions of index arrays — the m-averaged blocks diagonalized:
    returns the columns (in the current basis) and occupancies per m."""
    columns, occupancies, keys = [], [], []
    size = p.shape[0]
    for key, rows in groups.items():
        rows = np.array(rows)  # (2l + 1, nradial)
        pbar = np.mean([p[np.ix_(r, r)] for r in rows], axis=0)
        sbar = np.mean([s[np.ix_(r, r)] for r in rows], axis=0)
        half = _inverse_sqrt(sbar)
        w, c = np.linalg.eigh(half @ pbar @ half)
        c = half @ c
        for k in np.argsort(-w):
            for r in rows:
                column = np.zeros(size)
                column[r] = c[:, k]
                columns.append(column)
                occupancies.append(w[k])
                keys.append(key)
    return np.array(columns).T, np.array(occupancies), keys


def _restored(vectors, keys, p, s):
    """The columns (one per m of an (atom, l) group, in the order of keys) made natural again within each group: the
    m-averaged blocks of P and S over them diagonalized (_blocks); the same number of columns, in the same order of
    groups, and their occupancies."""
    groups, count = {}, {}
    for position, key in enumerate(keys):
        k = count.get(key, 0) % (2 * key[1] + 1)
        count[key] = count.get(key, 0) + 1
        groups.setdefault(key, [[] for _ in range(2 * key[1] + 1)])[k].append(position)
    t, w, order = _blocks(groups, vectors.T @ p @ vectors, vectors.T @ s @ vectors)
    where = {}
    for column, key in enumerate(order):
        where.setdefault(key, []).append(column)
    used, take = {}, []
    for key in keys:
        k = used.get(key, 0)
        used[key] = k + 1
        take.append(where[key][k])
    return vectors @ t[:, take], w[take]


def _fock(orbital_set, s):
    """F = S C ε Cᵀ S of the α (or restricted) orbitals — all of them, the empty ones too; None when the file lists
    only some (the occupied ones of MOPAC)."""
    own = [k for k, o in enumerate(orbital_set.orbitals) if o.spin != 'beta']
    if len(own) < s.shape[0] or orbital_set.unlisted is not None:
        return None
    c = orbital_set.coefficients[:, own]
    e = np.array([orbital_set.orbitals[k].energy for k in own])
    sc = s @ c
    return (sc * e) @ sc.T


def analyse(orbital_set, scheme='nbo7'):
    if orbital_set.zdo:
        raise ValueError('NAO need the overlap of the basis; MOPAC (NDDO) has none')
    shells = orbital_set.shells
    symbols = tuple(a.symbol for a in orbital_set.molecule.atoms)
    s_ao = orbital_set.overlap()
    nbasis = s_ao.shape[0]
    # the functions of the analysis: pure parts (with the r² parts of Cartesian shells) by atom, l, m
    x = np.zeros((nbasis, nbasis))
    labels = []  # (atom, l, m)
    offset = column = 0
    for shell in shells:
        for l, k, vector in _split(shell):
            x[offset:offset + shell.size, column] = vector
            labels.append((shell.centre, l, k))
            column += 1
        offset += shell.size
    groups = {}
    for index, (atom, l, k) in enumerate(labels):
        groups.setdefault((atom, l), [[] for _ in range(2 * l + 1)])[k].append(index)
    c, weights = orbital_set.occupied()
    density = (c * weights) @ c.T
    s = x.T @ s_ao @ x
    p = x.T @ s_ao @ density @ s_ao @ x
    # 1. pre-NAOs
    t1, w1, keys1 = _blocks(groups, p, s)
    # which of them are the minimal basis: the most occupied of each atom and l, as many as its shells of the NMB
    nmb = np.zeros(len(w1), bool)
    counts, cores = {}, {}
    for atom, l in groups:
        z = _element(symbols[atom])
        removed = _core_removed(z, z - int(round(orbital_set.charges[atom])))
        own = [(n, ll) for n, ll in minimal_shells(z) if ll == l and (n, ll) not in removed]
        counts[(atom, l)] = len(own)
        cores[(atom, l)] = sum(1 for shell in own if shell not in valence_shells(z))
    seen = {}
    for index, key in enumerate(keys1):
        rank = seen.get(key, 0) // (2 * key[1] + 1)
        seen[key] = seen.get(key, 0) + 1
        nmb[index] = rank < counts[key]
    # 2. the interatomic orthogonalization
    if scheme == 'nbo3':  # the whole minimal basis by OWSO at once (NBO 3.1 of Gaussian)
        minimal = _owso(t1[:, nmb], s, w1[nmb])
    else:  # NBO 5–7: the cores first (OWSO), the valence orbitals made orthogonal to them (Gram–Schmidt), then OWSO
        core = np.zeros(len(w1), bool)
        seen = {}
        for index, key in enumerate(keys1):
            rank = seen.get(key, 0) // (2 * key[1] + 1)
            seen[key] = seen.get(key, 0) + 1
            core[index] = rank < cores[key]
        cvec = _owso(t1[:, core], s, w1[core])
        valence = nmb & ~core
        vvec = t1[:, valence] - cvec @ (cvec.T @ s @ t1[:, valence])
        both = np.zeros_like(t1)
        both[:, core], both[:, valence] = cvec, _owso(vvec, s, w1[valence])
        minimal = both[:, nmb]
    rydberg = t1[:, ~nmb]
    if rydberg.shape[1]:
        rydberg = rydberg - minimal @ (minimal.T @ s @ rydberg)
        # their natural character restored before the OWSO: the m-averaged blocks of each atom and l diagonalized
        # again, the occupancies the weights (with the plain ⟨r|P|r⟩ the charges of methylamine RHF/3-21G were off
        # those of the manual of NBO by 1e-3 e; so they are as printed there)
        rydberg, occupancy = _restored(rydberg, [keys1[k] for k in np.flatnonzero(~nmb)], p, s)
        rydberg = _owso(rydberg, s, occupancy)
    n = np.zeros_like(t1)
    n[:, nmb], n[:, ~nmb] = minimal, rydberg
    # 3. the natural character restored: the averaged blocks in the orthonormal set
    second = {}
    counter = {}
    for index, key in enumerate(keys1):
        k = counter.get(key, 0) % (2 * key[1] + 1)
        counter[key] = counter.get(key, 0) + 1
        second.setdefault(key, [[] for _ in range(2 * key[1] + 1)])[k].append(index)
    pn = n.T @ p @ n
    sn = n.T @ s @ n
    t2, w2, keys2 = _blocks(second, pn, sn)
    basis = x @ n @ t2  # the NAOs in the functions of the file
    fock = _fock(orbital_set, s_ao)
    energies = np.einsum('ij,jk,ki->i', basis.T, fock, basis) if fock is not None else None
    return _summary(orbital_set, symbols, basis, w2, keys2, energies, counts, s_ao)


def _element(symbol):
    from azimuth.core import Z

    return Z[symbol]


def _summary(orbital_set, symbols, basis, occupancy, keys, energies, counts, s_ao):
    natoms = len(symbols)
    naos, owners, per_nao = [], [], []
    columns = {}
    for index, key in enumerate(keys):
        columns.setdefault(key, []).append(index)
    chosen = []  # (key, rank, columns of its m)
    for key, idx in columns.items():
        width = 2 * key[1] + 1
        for rank in range(len(idx) // width):
            chosen.append((key, rank, idx[rank * width:(rank + 1) * width]))
    level = lambda cols: None if energies is None else float(np.mean(energies[cols]))  # noqa: E731
    for atom in range(natoms):
        z = _element(symbols[atom])
        removed = _core_removed(z, z - int(round(orbital_set.charges[atom])))
        valence = valence_shells(z)
        minimal = [sh for sh in minimal_shells(z) if sh not in removed]
        top = max(n for n, _ in valence)
        for l in range(0, 7):
            own = [c for c in chosen if c[0] == (atom, l)]
            if not own:
                continue
            count = counts[(atom, l)]
            nmb, rest = own[:count], own[count:]
            order = (lambda c: level(c[2])) if energies is not None else (lambda c: -occupancy[c[2]].sum())
            names = sorted(n for n, ll in minimal if ll == l)
            for (key, rank, cols), n in zip(sorted(nmb, key=order), names):
                kind = 'Val' if (n, l) in valence else 'Cor'
                per_nao.append((atom, l, n, kind, cols))
            start = (names[-1] + 1) if names else max(l + 1, top - 1)  # the d of C: 3d; of Cs: 5d
            for k, (key, rank, cols) in enumerate(sorted(rest, key=order)):
                per_nao.append((atom, l, start + k, 'Ryd', cols))
    per_nao.sort(key=lambda t: (t[0], {'Cor': 0, 'Val': 1, 'Ryd': 2}[t[3]], t[2], t[1]))
    populations = np.zeros((natoms, 3))
    shells = {}
    order_columns = []
    for atom, l, n, kind, cols in per_nao:
        occ = float(occupancy[cols].sum())
        naos.append(Nao(atom, l, f'{kind}( {n}{LETTERS[l]})', occ, level(cols)))
        owners.extend([atom] * len(cols))
        order_columns.extend(cols)
        populations[atom, {'Cor': 0, 'Val': 1, 'Ryd': 2}[kind]] += occ
        if kind != 'Cor':
            shells.setdefault(atom, {}).setdefault((n, l), 0.0)
            shells[atom][(n, l)] += occ
    charges = tuple(float(orbital_set.charges[a] - populations[a].sum()) for a in range(natoms))
    configurations = []
    for atom in range(natoms):
        has_core = any(k.atom == atom and k.label.startswith('Cor') for k in naos)
        parts = [f'{n}{LETTERS[l]}({v:5.2f})' for (n, l), v in sorted(shells.get(atom, {}).items())
                 if v >= 0.005]
        configurations.append(('[core]' if has_core else '') + ''.join(parts))
    basis = basis[:, order_columns]
    labels = [(nao.atom, nao.l, nao.label) for nao in naos for _ in range(2 * nao.l + 1)]
    spins = None
    if orbital_set.unrestricted:
        c, w = orbital_set.occupied(spin=True)
        spin_density = (c * w) @ c.T
        on_naos = np.einsum('ij,jk,ki->i', basis.T, s_ao @ spin_density @ s_ao, basis)
        spins = tuple(float(v) for v in np.bincount(np.array(owners), weights=on_naos, minlength=natoms))
    return Npa(symbols, charges, tuple(tuple(map(float, r)) for r in populations), tuple(configurations), spins,
               tuple(naos), basis, np.array(occupancy)[order_columns], np.array(owners), tuple(labels))


def wiberg(orbital_set, npa):
    """The Wiberg bond indices in the NAO basis (§4): (W, totals) — W[A, B] and the sum of a row (the valence)."""
    s_ao = orbital_set.overlap()
    c, w = orbital_set.occupied()
    on_naos = npa.basis.T @ s_ao @ ((c * w) @ c.T) @ s_ao @ npa.basis
    squares = on_naos ** 2
    if orbital_set.unrestricted:
        c, w = orbital_set.occupied(spin=True)
        squares = squares + (npa.basis.T @ s_ao @ ((c * w) @ c.T) @ s_ao @ npa.basis) ** 2
    natoms = len(npa.symbols)
    owners = np.asarray(npa.owners)
    pick = np.zeros((natoms, len(owners)))
    pick[owners, np.arange(len(owners))] = 1.0
    bonds = pick @ squares @ pick.T
    np.fill_diagonal(bonds, 0.0)
    return bonds, bonds.sum(axis=1)
