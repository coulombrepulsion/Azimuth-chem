"""Natural bond orbitals (NBO) and their donor–acceptor interactions E(2), computed here from the natural atomic orbitals
(natural.py) — without the NBO program; the result in the form of what nbo.py reads from its output, so the tab «NBO»
of Spectrum shows either.

§1 THEORY
    Foster, Weinhold, J. Am. Chem. Soc. 102, 7211 (1980); Reed, Curtiss, Weinhold, Chem. Rev. 88, 899 (1988). In the
    orthonormal NAO basis the density matrix is D_NAO = Bᵀ S D S B. One-centre blocks of D give the cores CR and the lone
    pairs LP (eigenvectors with occupancy above a threshold, 1.90 e for a pair — 0.90 for one spin of an open shell),
    two-centre blocks (atoms A and B) the bonds BD: an eigenvector b = c_A h_A + c_B h_B, h_A and h_B its normalized
    parts on the two atoms — the natural hybrid orbitals (NHO). What is found is taken out of D (depletion, D − n b bᵀ)
    before the next search. The hybrids of one atom are made orthogonal to each other (symmetrically, weighted by the
    occupancies of their orbitals, as the NAOs); in the basis {h_A, h_B} of a bond the 2 × 2 block of D gives the bond
    BD (the larger occupancy) and the antibond BD* (the other); the part of the NAO space of an atom its hybrids do not
    take — the Rydberg orbitals RY* (eigenvectors of D there). The Lewis structure is searched with thresholds 1.90,
    1.80 … 1.50 (half that for one spin) and the one leaving the least on the non-Lewis orbitals kept, as NBO does
    (a π bond of a ring has 1.6–1.7 e). The donor–acceptor energy of second order E(2) = −q_i F_ij² / (F_jj − F_ii),
    F the Fock matrix in the NBO basis (F_AO = S C ε Cᵀ S of the orbitals of the file, all of them), q_i the
    occupancy of a full donor (2, one spin: 1; not its real one — a π bond of a ring with 1.62 e gave 19.0 for the
    23.5 kcal/mol of NBO 7); printed from 0.50 kcal/mol (one spin: 0.25), as NBO.
§2 ALGORITHM
    as §1. The order of the search, as NBO: cores, then lone pairs atom by atom, then bonds over pairs of atoms
    (i < j) within 1.6 × the sum of their covalent radii (farther ones have no bond — and a search over all pairs of a
    large molecule is long); a pair gives up to three bonds (σ, π, π). The numbering of the orbitals: CR, LP, BD, then
    BD*, then RY*, each by atom (as NBO 7).
§4 SPECIFICATION
    analyse(orbital_set, npa=None, scheme='nbo7' | 'nbo3' (natural.analyse)) -> nbo.Analysis (its parts carry the
    NBOs in the basis of the file: Part.vectors); orbital_set(source, part, symbols, title='') -> OrbitalSet of the NBOs
    of a part (drawn on the model as any orbital) (version 'Азимут'); the parts '' (closed shell) or 'alpha', 'beta'.
§6 NOTES
    Three-centre bonds 3C (B–H–B, an allyl of one spin) over chains A–B–C of neighbours, searched on the density the
    two-centre bonds leave; the structure with them is kept when it holds more (the bonding 3C, the non-bonding 3Cn
    and the antibonding 3C* — the eigenvectors of the 3 × 3 block of the three hybrids). No resonance structures; a
    Lewis structure the search finds differently
    from NBO (another Kekulé structure of a ring) gives other orbitals of the same total. Checked against NBO 7.0.10
    (ORCA 5.0.4, cclib test data: the same wavefunctions — charges to 2e-5 e, occupancies of the NBOs to 3e-4 e, every
    E(2) to 0.07 kcal/mol) and NBO 3.1 (Gaussian 16, water): tests/spectrum/test_natural.py.
"""

import numpy as np

from modules.spectrum.analysis import natural, nbo

HARTREE_KCAL = 627.5095  # kcal/mol per hartree, as NBO
PRINTED = 0.5  # kcal/mol: the threshold of the table, as NBO
REACH = 1.6  # × the sum of the covalent radii: the pairs of atoms searched for bonds


def _covalent(symbol):
    from modules.compass.chemistry.builder import RADII

    return RADII.get(symbol, 1.5)


def _shares(vector, ls):
    weights = vector ** 2
    total = weights.sum()
    s, p, d = (float(weights[ls == l].sum() / total * 100) if total else 0.0 for l in (0, 1, 2))
    return s, p, d


def _hybrid_name(s, p, d):
    if s < nbo.PURE:  # almost no s: «p», not «sp11341» (the owner, 2026-12-14: a lone pair of O with 0.01 % s)
        return 'p' if p >= d else 'd'
    name = 's' if p < 0.5 and d < 0.5 else f'sp{p / s:.2f}'
    if d >= 0.5:
        name += f'd{d / s:.2f}'
    return name


def _search(dens, atoms_of, pairs, cores, full, threshold, triples=()):
    """One search of a Lewis structure at a threshold: [(kind, atoms, occupancy, vector in NAO)] of the Lewis orbitals
    and the density left."""
    d = dens.copy()
    found = []
    for atom, columns in cores.items():
        for c in columns:
            v = np.zeros(len(d))
            v[c] = 1.0
            found.append(('CR', (atom,), float(v @ d @ v), v))
            d -= found[-1][2] * np.outer(v, v)
    for atom, columns in atoms_of.items():
        block = d[np.ix_(columns, columns)]
        w, c = np.linalg.eigh(block)
        for k in np.argsort(-w):
            if w[k] < threshold:
                break
            v = np.zeros(len(d))
            v[columns] = c[:, k]
            found.append(('LP', (atom,), float(w[k]), v))
            d -= w[k] * np.outer(v, v)
    # the bonds: the eigenvectors of the two-centre blocks of the density without the cores and lone pairs — not
    # depleted by the other bonds (water: the two O–H bonds the same); a candidate is kept while its block, depleted
    # by the bonds kept before it, still holds the threshold (a ring: one π bond of each atom, a Kekulé structure)
    candidates = []
    for a, b in pairs:
        columns = atoms_of[a] + atoms_of[b]
        w, c = np.linalg.eigh(d[np.ix_(columns, columns)])
        for k in np.argsort(-w)[:3]:
            if w[k] < threshold:
                break
            v = np.zeros(len(d))
            v[columns] = c[:, k]
            if min(np.linalg.norm(v[atoms_of[a]]), np.linalg.norm(v[atoms_of[b]])) ** 2 < 0.05:
                continue  # almost all on one atom: not a bond
            candidates.append(((a, b), columns, float(w[k]), v, sum(1 for c in candidates if c[0] == (a, b))))
    # the σ bonds (the first of a pair) as they come; the π bonds (the second and third) by the largest set of them
    # the atoms can hold — a Kekulé structure of a ring, not the first π bond found blocking the others
    sigma = [c for c in candidates if c[4] == 0]
    pi = _kekule([c for c in candidates if c[4] > 0])
    # without and with three-centre bonds (B–H–B; NBO 7 found two 3C allyls in the β part of the cation of
    # divinylbenzene): the structure holding more
    variants = [_choose(sigma + pi, d, atoms_of, threshold)]
    if triples:
        variants.append(_choose(sigma + pi, d, atoms_of, threshold, triples))
    found += max(variants, key=lambda chosen: sum(f[2] for f in chosen) + 1e-6 * (len(chosen) == len(variants[0])))
    lewis = sum(f[2] for f in found)
    return found, full - lewis


def _kekule(pi, limit=20000):
    """The largest set of π candidates in which an atom has no more π bonds than the most a pair of it offered (1 for a
    C=C, 2 for a C≡C); of several, the first in the order of the pairs (i < j), as NBO finds them — divinylbenzene:
    C1=C3, C2=C5, C4=C6, as NBO 7. A search with backtracking, taking a candidate before leaving it, at most limit
    steps (then the best found so far)."""
    if not pi:
        return []
    room = {}
    for (a, b), *_ in pi:
        offered = sum(1 for c in pi if c[0] == (a, b))
        room[a] = max(room.get(a, 0), offered)
        room[b] = max(room.get(b, 0), offered)
    order = list(range(len(pi)))
    best = [-1, []]
    steps = [0]

    def go(position, used, taken, count):
        steps[0] += 1
        if count > best[0]:
            best[0], best[1] = count, list(taken)
        if position == len(order) or steps[0] > limit:
            return
        if count + len(order) - position <= best[0]:
            return  # cannot do better
        k = order[position]
        a, b = pi[k][0]
        if used.get(a, 0) < room[a] and used.get(b, 0) < room[b]:
            used[a], used[b] = used.get(a, 0) + 1, used.get(b, 0) + 1
            taken.append(k)
            go(position + 1, used, taken, count + 1)
            taken.pop()
            used[a] -= 1
            used[b] -= 1
        go(position + 1, used, taken, count)

    go(0, {}, [], 0)
    return [pi[k] for k in sorted(best[1])]


def _choose(candidates, d, atoms_of, threshold, triples=()):
    """The bonds of the candidates in this order, each kept while the density without the ones kept before (D
    projected off their space Q) still holds the threshold on it; then the one-centre orbitals that density leaves
    above the threshold — the lone electron of a radical, a lone pair weaker than the threshold before the bonds."""
    n = len(d)
    q = np.zeros((n, 0))
    chosen = []

    def keep(kind, atoms, occ, v):
        nonlocal q
        w = v - q @ (q.T @ v)
        norm = np.linalg.norm(w)
        if norm > 1e-8:
            q = np.hstack([q, (w / norm)[:, None]])
        chosen.append((kind, atoms, occ, v))

    for atoms, columns, occ, v, _ in candidates:
        w = v - q @ (q.T @ v)
        if w @ d @ w < threshold:
            continue
        keep('BD', atoms, occ, v)
    for triple in triples:  # three-centre bonds on the density the two-centre ones left (B–H–B, an allyl of one spin)
        columns = [i for a in triple for i in atoms_of[a]]
        m = -q @ q[columns].T
        m[columns] += np.eye(len(columns))
        w, c = np.linalg.eigh(m.T @ d @ m)
        k = int(np.argmax(w))
        if w[k] < threshold:
            continue
        v = np.zeros(n)
        v[columns] = c[:, k]
        if min(np.linalg.norm(v[atoms_of[a]]) ** 2 for a in triple) < 0.05:
            continue  # on two of the atoms: a bond, not three-centre
        keep('3C', triple, float(w[k]), v)
    for atom, columns in atoms_of.items():
        while True:
            m = -q @ q[columns].T
            m[columns] += np.eye(len(columns))
            w, c = np.linalg.eigh(m.T @ d @ m)
            k = int(np.argmax(w))
            if w[k] < threshold:
                break
            v = np.zeros(n)
            v[columns] = c[:, k]
            keep('LP', (atom,), float(w[k]), v)
    return chosen


def _orthogonal(vectors, weights):
    """OWSO of columns already in an orthonormal basis (the metric is 1)."""
    return natural._owso(vectors, np.eye(vectors.shape[0]), weights)


def _part(npa, dens, fock, spin, symbols, molecule, scale, three=False):  # noqa: C901 — one search, as §2
    """One spin (or the whole closed shell): the NBOs, their occupancies, energies and the E(2)."""
    n = len(dens)
    ls = np.array([l for _, l, _ in npa.labels])
    owners = np.array([a for a, _, _ in npa.labels])
    natoms = len(symbols)
    atoms_of = {a: [int(i) for i in np.where((owners == a) & ~np.array([lab.startswith('Cor')
                                                                        for _, _, lab in npa.labels]))[0]]
                for a in range(natoms)}
    cores = {a: [int(i) for i in np.where((owners == a) & np.array([lab.startswith('Cor')
                                                                    for _, _, lab in npa.labels]))[0]]
             for a in range(natoms)}
    valence_of = [label.startswith('Val') for _, _, label in npa.labels]
    positions = np.array([at.position for at in molecule.atoms])
    pairs = [(a, b) for a in range(natoms) for b in range(a + 1, natoms)
             if np.linalg.norm(positions[a] - positions[b]) <= REACH * (_covalent(symbols[a]) + _covalent(symbols[b]))]
    full = float(np.trace(dens))
    near = {a: set() for a in range(natoms)}
    for a, b in pairs:
        near[a].add(b)
        near[b].add(a)
    # chains A–B–C of neighbours (the atoms of a three-centre bond, in the order of their numbers)
    triples = sorted({tuple(sorted((a, b, c))) for b in range(natoms) for a in near[b] for c in near[b] if a < c}) \
        if three else []
    best = None
    for threshold in (1.90, 1.80, 1.70, 1.60, 1.50):
        found, left = _search(dens, atoms_of, pairs, cores, full, threshold * scale, triples)
        if best is None or left < best[1] - 1e-6:
            best = (found, left)
    found = best[0]
    # the hybrids of every atom, orthogonalized together (weighted by the occupancies of their orbitals)
    hybrids = {a: [] for a in range(natoms)}  # (index of the found orbital, vector on the atom)
    for k, (kind, ats, occ, v) in enumerate(found):
        for a in ats:
            part = np.zeros(n)
            columns = cores[a] + atoms_of[a]
            part[columns] = v[columns]
            norm = np.linalg.norm(part)
            if norm > 1e-8:
                hybrids[a].append((k, part / norm, occ))
    nho = {}
    rydberg = []
    for a, items in hybrids.items():
        columns = cores[a] + atoms_of[a]
        if items:
            vectors = np.array([h for _, h, _ in items]).T[columns]
            weights = np.array([w for _, _, w in items])
            vectors = _orthogonal(vectors, weights)
            for (k, _, _), column in zip(items, vectors.T):
                h = np.zeros(n)
                h[columns] = column
                nho[(k, a)] = h
            taken = vectors
        else:
            taken = np.zeros((len(columns), 0))
        # the rest of the space of the atom: Rydberg orbitals, by the density there
        rest = np.eye(len(columns)) - taken @ taken.T
        w, c = np.linalg.eigh(rest)
        complement = c[:, w > 0.5]
        if complement.shape[1]:
            # its valence part (the directions mostly on the valence NAOs) — the empty valence orbitals LV (the p of
            # a carbocation), the rest — Rydberg RY*; each diagonalized by the density
            valence = np.array([1.0 if valence_of[i] else 0.0 for i in columns])
            ww, cc = np.linalg.eigh(complement.T @ (valence[:, None] * complement))
            for kind, space in (('LV', complement @ cc[:, ww > 0.5]), ('RY*', complement @ cc[:, ww <= 0.5])):
                if not space.shape[1]:
                    continue
                w2, c2 = np.linalg.eigh(space.T @ dens[np.ix_(columns, columns)] @ space)
                for k in np.argsort(-w2):
                    v = np.zeros(n)
                    v[columns] = space @ c2[:, k]
                    rydberg.append((a, v, kind))
    lewis, star = [], []
    for k, (kind, ats, occ, v) in enumerate(found):
        if kind == 'BD':
            a, b = ats
            basis = np.array([nho[(k, a)], nho[(k, b)]]).T
            block = basis.T @ dens @ basis
            w, c = np.linalg.eigh(block)
            if c[0, 1] < 0:
                c[:, 1] = -c[:, 1]
            lewis.append(('BD', ats, basis @ c[:, 1], c[:, 1], k))
            anti = c[:, 0] * (1 if c[0, 0] > 0 else -1)
            star.append(('BD*', ats, basis @ anti, anti, k))
        elif kind == '3C':  # three hybrids: the bonding 3C, the non-bonding 3Cn and the antibonding 3C*
            basis = np.array([nho[(k, a)] for a in ats]).T
            w, c = np.linalg.eigh(basis.T @ dens @ basis)
            c = c * np.where(c.sum(axis=0) < 0, -1.0, 1.0)
            lewis.append(('3C', ats, basis @ c[:, 2], c[:, 2], k))
            star.append(('3Cn', ats, basis @ c[:, 1], c[:, 1], k))
            star.append(('3C*', ats, basis @ c[:, 0], c[:, 0], k))
        else:
            lewis.append((kind, ats, nho[(k, ats[0])], None, k))
    order = {'CR': 0, 'LP': 1, 'BD': 2, '3C': 3}
    # by the occupancy within a pair: of C=O of formamide the π bond is BD(1) and the σ BD(2) — as NBO 7 numbers them
    # (its manual; tests/spectrum/test_nlmo.MANUAL). Which is σ and which π is said by the hybrids (headless_nbo: «bond»)
    lewis.sort(key=lambda t: (order[t[0]], t[1], -float(t[2] @ dens @ t[2])))
    index_of, counter = {}, {}
    for kind, ats, _, _, k in lewis:  # BD(1), BD(2) … of a pair; LP(1), LP(2) … of an atom
        counter[(kind, ats)] = counter.get((kind, ats), 0) + 1
        index_of[k] = counter[(kind, ats)]
    star.sort(key=lambda t: ({'BD*': 0, '3Cn': 1, '3C*': 2}[t[0]], t[1], index_of[t[4]]))
    rydberg_index = {}
    tail = []
    for a, v, kind in sorted(rydberg, key=lambda t: (t[2] != 'LV', t[0])):
        rydberg_index[a] = rydberg_index.get(a, 0) + 1
        tail.append((kind, (a,), v, None, None))
    everything = lewis + star + tail
    indices = [index_of[e[4]] for e in lewis + star] + [0] * len(tail)
    count = {}
    for position, e in enumerate(tail):
        count[(e[0], e[1])] = count.get((e[0], e[1]), 0) + 1
        indices[len(lewis) + len(star) + position] = count[(e[0], e[1])]
    vectors = np.array([e[2] for e in everything]).T
    occupancy = np.einsum('ij,jk,ki->i', vectors.T, dens, vectors)
    energies = np.einsum('ij,jk,ki->i', vectors.T, fock, vectors) if fock is not None else None
    orbitals = {}
    for number, (kind, ats, v, coefficients, _) in enumerate(everything, start=1):
        index = indices[number - 1]
        centers = []
        for j, a in enumerate(ats):
            columns = cores[a] + atoms_of[a]
            part = v[columns]
            share = float(coefficients[j] ** 2 * 100) if coefficients is not None else None
            s_, p_, d_ = _shares(part, ls[columns])
            centers.append(nbo.Center(a, symbols[a], share, _hybrid_name(s_, p_, d_), s_, p_, d_))
        orbitals[number] = nbo.Nbo(number, kind, index, ats, float(occupancy[number - 1]),
                                   None if energies is None else float(energies[number - 1]), tuple(centers))
    interactions = []
    if fock is not None:
        f = vectors.T @ fock @ vectors
        for i in range(len(lewis)):
            for j in range(len(lewis), len(everything)):
                gap = f[j, j] - f[i, i]
                if gap <= 1e-6:
                    continue
                e2 = 2.0 * scale * f[i, j] ** 2 / gap * HARTREE_KCAL  # q_i of a full donor (2; one spin: 1), as NBO
                if e2 >= PRINTED * scale:  # one spin: from 0.25, as NBO
                    interactions.append(nbo.Interaction(i + 1, j + 1, round(float(e2), 2), round(float(gap), 2),
                                                        round(float(abs(f[i, j])), 3), 'within unit 1'))
    interactions.sort(key=lambda x: -x.e2)
    return nbo.Part(spin, orbitals, tuple(interactions), npa.basis @ vectors, vectors, dens, npa.basis, owners, cores,
                    atoms_of)


def _with_three(npa, dens, fock, spin, symbols, molecule, scale):
    """The structure of one- and two-centre orbitals; three-centre bonds are searched only when it leaves an empty
    valence orbital LV holding a quarter of a pair or more (as NBO goes on to three centres only when the two-centre
    structure has low-occupancy Lewis orbitals) — a conjugated ring does not turn into allyls (benzaldehyde with them
    lost its π bonds)."""
    part = _part(npa, dens, fock, spin, symbols, molecule, scale)
    if max((o.occupancy for o in part.orbitals.values() if o.kind == 'LV'), default=0.0) < 0.5 * scale:
        return part
    other = _part(npa, dens, fock, spin, symbols, molecule, scale, three=True)
    held = lambda p: sum(o.occupancy for o in p.orbitals.values() if nbo.lewis(o.kind))  # noqa: E731
    return other if held(other) > held(part) + 1e-6 else part


def orbital_set(source, part, symbols, title=''):
    """The NBOs of a part as an OrbitalSet of the result (the same basis and atoms): number, the spin ('alpha' for a
    closed shell), the NBO energy, its occupancy, the label as the symmetry — drawn on the model as any orbital."""
    from dataclasses import replace

    from modules.spectrum.analysis.orbitals import Orbital

    if part.vectors is None:
        raise ValueError('these NBOs have no coefficients (read from an output, not computed here)')
    orbitals = tuple(Orbital(o.number, part.spin or 'alpha', o.energy if o.energy is not None else 0.0,
                             o.occupancy, nbo.label(o, symbols)) for o in part.orbitals.values())
    return replace(source, title=title or 'NBO', orbitals=orbitals, coefficients=np.asarray(part.vectors),
                   source='NBO', unlisted=None, point_group='', symmetry_source='program')


def analyse(orbital_set, npa=None, scheme='nbo7'):
    npa = npa or natural.analyse(orbital_set, scheme)
    s_ao = orbital_set.overlap()
    b = npa.basis
    symbols = npa.symbols
    parts = []
    if orbital_set.unrestricted:
        for spin in ('alpha', 'beta'):
            own = [k for k, o in enumerate(orbital_set.orbitals) if o.spin == spin]
            c = orbital_set.coefficients[:, own]
            occ = np.array([orbital_set.orbitals[k].occupation for k in own])
            e = np.array([orbital_set.orbitals[k].energy for k in own])
            dens = b.T @ s_ao @ ((c * occ) @ c.T) @ s_ao @ b
            sc = s_ao @ c
            fock = b.T @ ((sc * e) @ sc.T) @ b if len(own) == s_ao.shape[0] else None
            parts.append(_with_three(npa, dens, fock, spin, symbols, orbital_set.molecule, 0.5))
    else:
        c, w = orbital_set.occupied()
        dens = b.T @ s_ao @ ((c * w) @ c.T) @ s_ao @ b
        fock_ao = natural._fock(orbital_set, s_ao)
        fock = b.T @ fock_ao @ b if fock_ao is not None else None
        parts.append(_with_three(npa, dens, fock, '', symbols, orbital_set.molecule, 1.0))
    try:
        wiberg = natural.wiberg(orbital_set, npa)[0]  # 0.374.0
    except (ValueError, np.linalg.LinAlgError):
        wiberg = None
    return nbo.Analysis(npa.charges, symbols, npa.configurations, tuple(parts), 'Азимут', npa.spins, wiberg)
