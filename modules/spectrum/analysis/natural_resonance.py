"""Resonance structures and their weights (an approximation of the natural resonance theory, NRT) for the NBO computed
here (natural_bonds.py): which Lewis structures the density is a mixture of, and the natural bond orders.

§1 THEORY
    Glendening, Weinhold, J. Comput. Chem. 19, 593 and 610 (1998): the density matrix D is written as a mixture of the
    density matrices Γ_α of Lewis structures α, D ≈ Σ w_α Γ_α, w_α ≥ 0, Σ w_α = 1; the weights minimise the
    least-squares (Frobenius) deviation ||D − Σ w_α Γ_α||; the natural bond order of a pair of atoms is b_AB =
    Σ w_α n_AB(α), n_AB(α) the number of bonds A–B in α, the valency of an atom the sum of its bond orders.
    The structures (as NRT takes them from the list of delocalisations): the reference — the Lewis structure of the
    NBO search — and the ones a strong donor–acceptor interaction E(2) ≥ THRESHOLD points to: a lone pair of X donating
    into the antibond of Y–Z (X a neighbour of Y) — X=Y one bond more, Y–Z one less, a lone pair more on Z (the amide
    N–C=O → N⁺=C–O⁻; H included: the hyperconjugative «no-bond» structure with a hydride H⁻), and the other Kekulé
    structure of a ring whose bonds alternate (benzene: its π bonds one place along the ring); up to DEPTH such steps
    from the reference. (A bond donating into an antibond — π → π* of a conjugated chain — would give the charge-
    separated C⁺…C⁻ structures, which least squares weighed above the Kekulé structures of divinylbenzene: not taken.) Γ_α = 2 Σ |b⟩⟨b| over the orbitals of α (one spin: 1 ×), made orthonormal: the
    cores, then the lone pairs of each atom (the largest eigenvectors of its block of D), then the bonds of each pair
    (of the two-centre block), each taken out of D (depletion) before the next — NBO for a structure given.
§2 ALGORITHM
    as §1; the weights by least squares on the simplex (an active set: the equality Σ w = 1 by a Lagrange multiplier,
    the negative weights removed until none is left). fit(w) = 1 − ||D − Σ w Γ||/||D − Γ_ref||.
§3 LIMITS
    An approximation: NBO 7 builds Γ_α with its full search of each structure ($CHOOSE) and weighs several reference
    structures in turn (multi-reference NRT); for formamide RHF/3-21G (the example «NRT» of the NBO 7 manual) this gives
    the amide 57.7 % (NBO 7: 69.4 %), the zwitterion N⁺=C–O⁻ 23.8 % (24.4 %), C≡O with two lone pairs on N 8.0 % (2.4 %),
    a no-bond structure with H⁻ 10.5 % (NBO 7: such ones 0.8–2.0 %), the bond orders C–N 1.26 (1.242), C–O 1.84
    (1.790), C–H 0.89 (0.967) — the picture and the leading structures, not the weights to a percent: the minor
    structures take more weight here. Closed shells only (one Part '' or a part
    of one spin, 1 × the projector).
§4 SPECIFICATION
    analyse(part, symbols, positions, threshold=THRESHOLD, depth=DEPTH) -> Resonance(structures (Structure(weight,
    lone_pairs {atom: n}, bonds {(a, b): n}, changes (text of what differs from the reference)) by weight),
    bond_orders {(a, b): b}, valencies {atom: v}, fit); ValueError: NBOs read from the output of the NBO program.
§7 TESTS tests/spectrum/test_nrt.py — formamide of the NBO 7 manual.
"""

from dataclasses import dataclass

import numpy as np

THRESHOLD = 5.0  # kcal/mol: the E(2) of an interaction that brings its resonance structure in
DEPTH = 2
SHOWN = 1e-3  # the smallest weight kept in the list


@dataclass(frozen=True)
class Structure:
    weight: float
    lone_pairs: dict
    bonds: dict
    changes: str


@dataclass(frozen=True)
class Resonance:
    structures: tuple
    bond_orders: dict
    valencies: dict
    fit: float


def _key(lone_pairs, bonds):
    return (tuple(sorted((a, n) for a, n in lone_pairs.items() if n)),
            tuple(sorted((p, n) for p, n in bonds.items() if n)))


def _reference(part):
    lone_pairs, bonds = {}, {}
    for o in part.orbitals.values():
        if o.kind == 'LP':
            lone_pairs[o.atoms[0]] = lone_pairs.get(o.atoms[0], 0) + 1
        elif o.kind == 'BD':
            pair = tuple(sorted(o.atoms))
            bonds[pair] = bonds.get(pair, 0) + 1
    return lone_pairs, bonds


def _moves(structure, part, neighbours, symbols, threshold):
    """The structures one step away, as the strong interactions E(2) of the NBOs point to."""
    lone_pairs, bonds = structure
    strong = []
    for x in part.interactions:
        if x.e2 < threshold:
            continue
        donor, acceptor = part.orbitals.get(x.donor), part.orbitals.get(x.acceptor)
        if donor is None or acceptor is None or acceptor.kind != 'BD*' or donor.kind not in ('LP', 'BD'):
            continue
        strong.append((donor, acceptor))
    out = []
    for donor, acceptor in strong:
        y_z = tuple(sorted(acceptor.atoms))
        if bonds.get(y_z, 0) < 1:
            continue
        for y, z in (y_z, y_z[::-1]):
            if donor.kind == 'LP':
                x = donor.atoms[0]
                if x in y_z or y not in neighbours[x] or lone_pairs.get(x, 0) < 1:
                    continue
                if lone_pairs.get(z, 0) >= (1 if symbols[z] == 'H' else 4):
                    continue
                lp, bd = dict(lone_pairs), dict(bonds)
                lp[x] -= 1
                lp[z] = lp.get(z, 0) + 1
                pair = tuple(sorted((x, y)))
                bd[pair] = bd.get(pair, 0) + 1
                bd[y_z] -= 1
                if bd[pair] <= 3:
                    out.append((lp, bd))
    return out


def _rings(neighbours, natoms, longest=8):
    """The simple cycles of even length (4…longest) of the graph of neighbours, each once (a tuple of atoms in order)."""
    found = set()

    def walk(path):
        last = path[-1]
        for nxt in neighbours[last]:
            if nxt == path[0] and len(path) >= 4 and len(path) % 2 == 0:
                ring = tuple(path)
                k = ring.index(min(ring))
                ring = ring[k:] + ring[:k]
                if ring[1] > ring[-1]:
                    ring = (ring[0],) + ring[1:][::-1]
                found.add(ring)
            elif nxt > path[0] and nxt not in path and len(path) < longest:
                walk(path + [nxt])

    for start in range(natoms):
        walk([start])
    return sorted(found)


def _kekule_moves(structure, rings):
    """The other Kekulé structure of every ring whose bonds alternate π, no π: the π bonds moved one place along it."""
    lone_pairs, bonds = structure
    out = []
    for ring in rings:
        edges = [tuple(sorted((ring[k], ring[(k + 1) % len(ring)]))) for k in range(len(ring))]
        multiple = [bonds.get(e, 0) >= 2 for e in edges]
        for phase in (0, 1):
            if all(multiple[k] == (k % 2 == phase) for k in range(len(edges))) and all(bonds.get(e, 0) >= 1 for e in edges):
                bd = dict(bonds)
                for k, e in enumerate(edges):
                    bd[e] += -1 if k % 2 == phase else 1
                out.append((dict(lone_pairs), bd))
    return out


def _density(part, lone_pairs, bonds, scale):
    """Γ of a structure: its orbitals found on D in the order cores → lone pairs → bonds, made orthonormal."""
    d = np.array(part.density, dtype=float)
    n = len(d)
    cores = part.core_columns
    vectors = []
    for columns in cores.values():
        for c in columns:
            v = np.zeros(n)
            v[c] = 1.0
            vectors.append(v)
            d -= float(v @ d @ v) * np.outer(v, v)
    valence = part.valence_columns
    for atom, count in sorted(lone_pairs.items()):
        if count <= 0:
            continue
        columns = valence[atom]
        w, c = np.linalg.eigh(d[np.ix_(columns, columns)])
        for k in np.argsort(-w)[:count]:
            v = np.zeros(n)
            v[columns] = c[:, k]
            vectors.append(v)
            d -= w[k] * np.outer(v, v)
    for (a, b), count in sorted(bonds.items()):
        if count <= 0:
            continue
        columns = valence[a] + valence[b]
        w, c = np.linalg.eigh(d[np.ix_(columns, columns)])
        for k in np.argsort(-w)[:count]:
            v = np.zeros(n)
            v[columns] = c[:, k]
            vectors.append(v)
            d -= w[k] * np.outer(v, v)
    m = np.array(vectors).T
    e, u = np.linalg.eigh(m.T @ m)
    m = m @ u @ np.diag(1.0 / np.sqrt(np.maximum(e, 1e-12))) @ u.T
    return 2.0 * scale * (m @ m.T)


def _simplex_least_squares(gammas, d):
    """w ≥ 0, Σ w = 1 minimising ||d − Σ w Γ|| (an active set)."""
    a = np.array([g.ravel() for g in gammas]).T
    b = d.ravel()
    active = list(range(len(gammas)))
    while True:
        part = a[:, active]
        k = len(active)
        kkt = np.block([[part.T @ part, np.ones((k, 1))], [np.ones((1, k)), np.zeros((1, 1))]])
        x = np.linalg.lstsq(kkt, np.concatenate([part.T @ b, [1.0]]), rcond=None)[0][:k]
        if (x >= -1e-12).all():
            w = np.zeros(len(gammas))
            w[active] = np.clip(x, 0.0, None)
            return w / w.sum()
        kept = [active[i] for i in range(k) if x[i] > 1e-12]
        active = kept or [active[int(np.argmax(x))]]


def _changes(reference, structure, symbols):
    """What differs from the reference, in words: «N3–C4 +1, C4–O5 −1, НП O5 +1, НП N3 −1»."""
    (lp0, bd0), (lp, bd) = reference, structure
    name = lambda a: f'{symbols[a]}{a + 1}'  # noqa: E731
    out = []
    for pair in sorted(set(bd0) | set(bd)):
        delta = bd.get(pair, 0) - bd0.get(pair, 0)
        if delta:
            out.append(f'{name(pair[0])}–{name(pair[1])} {delta:+d}'.replace('-', '−'))
    for atom in sorted(set(lp0) | set(lp)):
        delta = lp.get(atom, 0) - lp0.get(atom, 0)
        if delta:
            out.append(f'НП {name(atom)} {delta:+d}'.replace('-', '−'))
    return ', '.join(out)


def analyse(part, symbols, positions, threshold=THRESHOLD, depth=DEPTH):
    if getattr(part, 'density', None) is None or getattr(part, 'core_columns', None) is None:
        raise ValueError('у этих NBO нет матрицы плотности: они прочитаны из вывода программы NBO')
    from modules.spectrum.analysis.natural_bonds import REACH, _covalent

    scale = 0.5 if part.spin in ('alpha', 'beta') else 1.0
    positions = np.asarray(positions, dtype=float)
    natoms = len(symbols)
    neighbours = {a: {b for b in range(natoms) if b != a and np.linalg.norm(positions[a] - positions[b])
                      <= REACH * (_covalent(symbols[a]) + _covalent(symbols[b]))} for a in range(natoms)}
    reference = _reference(part)
    structures = [reference]
    seen = {_key(*reference)}
    frontier = [reference]
    rings = _rings(neighbours, natoms)
    for _ in range(depth):
        found = []
        for s in frontier:
            for t in _moves(s, part, neighbours, symbols, threshold) + _kekule_moves(s, rings):
                if _key(*t) not in seen:
                    seen.add(_key(*t))
                    found.append(t)
        structures += found
        frontier = found
    d = np.array(part.density, dtype=float)
    gammas = [_density(part, lp, bd, scale) for lp, bd in structures]
    weights = _simplex_least_squares(gammas, d)
    error = np.linalg.norm(d - sum(w * g for w, g in zip(weights, gammas)))
    error0 = np.linalg.norm(d - gammas[0])
    orders, valencies = {}, {a: 0.0 for a in range(natoms)}
    for w, (_, bd) in zip(weights, structures):
        for pair, count in bd.items():
            if count:
                orders[pair] = orders.get(pair, 0.0) + w * count
                valencies[pair[0]] += w * count
                valencies[pair[1]] += w * count
    kept = sorted(((w, s) for w, s in zip(weights, structures) if w >= SHOWN), key=lambda t: -t[0])
    out = tuple(Structure(float(w), {a: n for a, n in lp.items() if n}, {p: n for p, n in bd.items() if n},
                          _changes(reference, (lp, bd), symbols)) for w, (lp, bd) in kept)
    return Resonance(out, {p: float(b) for p, b in orders.items() if b > 1e-3}, valencies,
                     float(1.0 - error / error0) if error0 > 0 else 1.0)


def label_of(structure, symbols):
    """The structure in a line: its bonds of order > 1 and its lone pairs — «N3=C4, O5: 3 НП»."""
    name = lambda a: f'{symbols[a]}{a + 1}'  # noqa: E731
    marks = {2: '=', 3: '≡'}
    bonds = [f'{name(a)}{marks[n]}{name(b)}' for (a, b), n in sorted(structure.bonds.items()) if n > 1]
    pairs = [f'{name(a)}: {n} НП' for a, n in sorted(structure.lone_pairs.items()) if n]
    return ', '.join(bonds + pairs) or '—'

