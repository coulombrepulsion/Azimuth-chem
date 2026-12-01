"""The irreducible representations of the orbitals, from the orbitals themselves: those ORCA with UseSym did not label
(it labels in «ORBITAL ENERGIES» the occupied orbitals and the first ten virtual ones only) — complete; and, for any
program (Gaussian, Molden, ORCA without UseSym, GAMESS …), from the point group of the molecule — from_geometry,
degenerate representations (e, t) of the non-abelian groups too; label() — what the orbital window shows.

§1 THEORY
    An orbital ψ of a non-degenerate irreducible representation Γ of an abelian group (ORCA labels in D2h and its
    subgroups) obeys ψ(R r) = χ_Γ(R) ψ(r) with χ = ±1 for every operation R. ORCA keeps the molecule with the
    elements along the axes through the origin (its «Symmetry-perfected Cartesians»), so R is a diagonal matrix: C₂(z)
    diag(−1, −1, 1), σ(xz) diag(1, −1, 1), i −1 … The characters of Γ — the table of the group
    (azimuth/character_tables.py, Cotton, the same names of the classes).
§2 ALGORITHM
    The values of all the orbitals at SAMPLE points about the atoms (gto.basis_at @ coefficients) and at their images;
    χ(R) — the ratio where |ψ| is above a tenth of its largest value, accepted when every ratio is within TOLERANCE of
    +1 or of −1; the representation — the row of the table with those characters. The labels ORCA printed are the
    check: when the representation found for any of them differs, or a group's classes are not along the axes as
    named, nothing is added (the frame is not the one assumed). The others get the representation and the number of
    their kind in the order of energy within the spin — as ORCA numbers them (3a₁ is the third a₁).
    from_geometry: the group and its operations (3×3, about the centre of mass) of Compass (symmetry.analyze, whole —
    all the atoms); the conjugacy classes of the operations matched to the classes of the table by size, kind and
    angle; classes alike in these by the rule of Mulliken (J. Chem. Phys. 23, 1997 (1955)) — C2v: the plane with more
    atoms (ties: the heavier) is σv′(yz), so a planar molecule lies in yz; D2, D2h: z through the most atoms, a planar
    molecule perpendicular to x; C4v: σv through more atoms; D4h, D6h: C₂′ through more atoms — and then by the
    products of the operations (χ(ab) = χ(a) χ(b) for the one-dimensional representations: σv and σd of D4h, D6h, the
    planes of D2h); a tie that no rule breaks — no labels. The orbitals within DEGENERATE in energy are one set;
    χ(R) = tr D, ψ(R⁻¹ r) = ψ(r) D fitted over the points (one orbital: ⟨ψ|Rψ⟩/⟨ψ|ψ⟩); the set must be closed under
    every R (residual within FIT) and reduce to one irreducible representation, otherwise it is cut at its largest
    gap in energy and tried again; what no cut separates (orbitals of different kinds equal in energy, mixed by the
    program) is one set of several representations when it is closed under the group — a composite label, each
    representation its own number (5e₁+5e₃). Numbers by kind in the order of energy, a
    degenerate set one number (1e).
§4 SPECIFICATION
    complete(orbital_set) -> OrbitalSet (all the orbitals labelled, or the same set);
    characters(orbital_set, operations) -> (norbitals, noperations) array of ±1 or 0 (not an eigenfunction); OPERATIONS {class label: 3×3 matrix};
    table(name) -> Table (classes, irreps, merged) | None; Linear(name, operations).identify(characters) -> index | None;
    from_geometry(orbital_set, tol=0.1) -> (OrbitalSet with point_group, symmetry_source 'azimuth' | the same set,
    group | ''); assign_classes(name, operations, positions, atomic numbers) -> {class of the table: [operations]} |
    None; label(orbital_set) -> OrbitalSet (the labels of the file kept, «a» of C1 or none — from the geometry).
§6 NOTES
    The groups outside the handbook (C₃, S₄, C₃h, T, Th, I, Ih, C₅v, C₆v, D₄, D₅h, D₄d …) take the tables of the
    symmetry engine (table): a pair of complex conjugate representations there is one real one with the summed
    characters (as real orbitals carry it, n halved in the reduction), and classes such as C₃ and C₃², which only the
    complex characters tell apart, may be given either way. Linear molecules (C∞v, D∞h — Compass models them by a 12-fold
    axis): Linear — |λ| from the character of the turn by 30°, σ⁻ by the plane through the axis, g/u by i. Not labelled:
    more than symmetry.MAX_ATOMS atoms, a geometry symmetric beyond the tolerance of Compass (0.1 Å). Non-planar C2v and D2h have no single convention in the
    books: B₁ and B₂ (B₂ and B₃) may be swapped against another book — the window says the axes are Mulliken's.
§7 TESTS tests/spectrum/test_orbital_symmetry.py, test_orbital_symmetry_geometry.py.
"""

import re
from dataclasses import dataclass, replace
from functools import cache

import numpy as np

from modules.spectrum.analysis import gto

SAMPLE = 48
TOLERANCE = 1e-3
OPERATIONS = {
    'E': np.eye(3), 'i': -np.eye(3),
    'C₂': np.diag([-1.0, -1.0, 1.0]), 'C₂(z)': np.diag([-1.0, -1.0, 1.0]), 'C₂(y)': np.diag([-1.0, 1.0, -1.0]),
    'C₂(x)': np.diag([1.0, -1.0, -1.0]),
    'σh': np.diag([1.0, 1.0, -1.0]), 'σ(xy)': np.diag([1.0, 1.0, -1.0]), 'σ(xz)': np.diag([1.0, -1.0, 1.0]),
    'σ(yz)': np.diag([-1.0, 1.0, 1.0]), 'σv(xz)': np.diag([1.0, -1.0, 1.0]), "σv'(yz)": np.diag([-1.0, 1.0, 1.0]),
}


def characters(orbital_set, operations):
    rng = np.random.default_rng(20261201)
    centres = np.asarray(orbital_set.centres, dtype=float)
    points = centres[rng.integers(len(centres), size=SAMPLE)] + rng.normal(scale=1.2, size=(SAMPLE, 3))
    psi = gto.basis_at(orbital_set.shells, centres, points) @ orbital_set.coefficients
    found = np.zeros((psi.shape[1], len(operations)))
    for k, R in enumerate(operations):
        moved = gto.basis_at(orbital_set.shells, centres, points @ R.T) @ orbital_set.coefficients
        for n in range(psi.shape[1]):
            big = np.abs(psi[:, n]) > 0.1 * np.abs(psi[:, n]).max()
            ratio = moved[big, n] / psi[big, n]
            for sign in (1.0, -1.0):
                if big.any() and np.all(np.abs(ratio - sign) < TOLERANCE):
                    found[n, k] = sign
    return found


def _kind(label):
    """«3a₁» -> «a₁»."""
    return label.lstrip('0123456789')


def complete(orbital_set):
    from azimuth import character_tables
    from modules.spectrum.readers.orbital_files import mulliken

    group = character_tables.GROUPS.get(orbital_set.point_group)
    orbitals = orbital_set.orbitals
    if group is None or all(o.symmetry for o in orbitals) or not any(o.symmetry for o in orbitals):
        return orbital_set
    labels = [label for _, label, _, _ in group.classes]
    if any(label not in OPERATIONS for label in labels):
        return orbital_set
    chi = characters(orbital_set, [OPERATIONS[label] for label in labels])
    names = {tuple(float(x) for x in characters_): mulliken(name) for name, characters_, _ in group.irreps}
    kinds = [names.get(tuple(row)) for row in chi]
    if any(o.symmetry and _kind(o.symmetry) != kind for o, kind in zip(orbitals, kinds)):
        return orbital_set  # the frame or the group is not the one assumed: ORCA's labels are kept as they are
    counts, done = {}, []
    for o, kind in zip(orbitals, kinds):
        if kind is None:
            done.append(o)
            continue
        counts[(o.spin, kind)] = counts.get((o.spin, kind), 0) + 1
        label = f'{counts[(o.spin, kind)]}{kind}'
        if o.symmetry and o.symmetry != label:
            return orbital_set  # ORCA numbers otherwise: keep its labels
        done.append(replace(o, symmetry=label))
    return replace(orbital_set, orbitals=tuple(done))


# -- the representations without the program's help: the group of the molecule found by Compass --------------------
DEGENERATE = 1e-4  # Eh: orbitals closer in energy are one degenerate set
FIT = 1e-2  # the largest residual of R ψ = ψ D over the set, relative — above it the set is not closed under R
ON_ELEMENT = 0.1  # Å: an atom on an axis or in a plane


@dataclass(frozen=True)
class Table:
    """A character table as azimuth/character_tables.Group, and which representations are a merged pair."""
    classes: tuple  # (count, label, kind 'E' | 'C' | 'S', angle°)
    irreps: tuple  # (name, characters, functions)
    merged: tuple  # per representation: two complex conjugate ones as one real (characters summed, dimension 2)


@cache
def table(name):
    """The table of the group `name` or None: the handbook's (azimuth/character_tables.py, Cotton) or, for the other
    groups Compass finds (C₃, S₄, C₃h, T, Th, I, Ih, C₅v, C₆v, D₄, D₅h, D₄d …), the one of the symmetry engine of the
    Atlas page — the complex pairs there merged into one real representation, as real orbitals carry them."""
    from azimuth import character_tables
    from azimuth.symmetry_engine.symmetry import CT

    group = character_tables.GROUPS.get(name)
    if group is not None:
        return Table(group.classes, group.irreps, (False,) * len(group.irreps))
    ct = CT.get(name)
    if ct is None:
        return None
    classes = tuple((c['n'], c['tex'], *_kind_angle(np.array(c['M'], dtype=float))) for c in ct['classes'])
    irreps = tuple((_plain(i['lab']), tuple(float(x) for x in i['chi']), '') for i in ct['irreps'])
    return Table(classes, irreps, tuple(bool(i['merged']) for i in ct['irreps']))


LINEAR = ('C∞v', 'D∞h')
LAMBDA = 'σπδφγη'  # |λ| = 0, 1, 2 … — the projection of the angular momentum on the axis


class Linear:
    """The representations of a linear molecule from its 12-fold model group (symfind: C∞v as C₁₂v, D∞h as D₁₂h), one
    operation per «class»: |λ| from the character of the rotation by 30° (1 for σ, 2 cos 30°λ for a pair), σ⁻ from the
    plane through the axis, g/u from the inversion."""

    def __init__(self, name, ops):
        self.inversion = name == 'D∞h'
        self.classes = tuple((1, '', *_kind_angle(R)) for R in ops)
        self.turn = next(k for k, R in enumerate(ops) if _kind_angle(R) == ('C', 30))
        axis = _axis(ops[self.turn])
        self.plane = next(k for k, R in enumerate(ops) if _kind_angle(R) == ('S', 0) and abs(_axis(R) @ axis) < 1e-6)
        self.centre = next((k for k, R in enumerate(ops) if _same(R, -np.eye(3))), None)
        parities = ('g', 'u') if self.inversion else ('',)
        self.names = [f'{LAMBDA[0]}{sign}{p}' for sign in ('', '⁻') for p in parities] + \
            [f'{LAMBDA[n]}{p}' for n in range(1, len(LAMBDA)) for p in parities]
        self.irreps = tuple((n, (), '') for n in self.names)

    def identify(self, chi):
        dim = round(chi[0])
        if dim not in (1, 2) or abs(chi[0] - dim) > 0.05:
            return None
        turn = chi[self.turn] / dim
        n = int(round(np.degrees(np.arccos(np.clip(turn, -1, 1))) / 30))
        if n >= len(LAMBDA) or abs(np.cos(np.radians(30 * n)) - turn) > 0.05 or (n == 0) != (dim == 1):
            return None
        name = LAMBDA[n]
        if n == 0:
            plane = chi[self.plane]
            if abs(abs(plane) - 1) > 0.05:
                return None
            name += '' if plane > 0 else '⁻'
        elif abs(chi[self.plane]) > 0.05:
            return None
        if self.inversion:
            parity = chi[self.centre] / dim
            if abs(abs(parity) - 1) > 0.05:
                return None
            name += 'g' if parity > 0 else 'u'
        return self.names.index(name)


def _plain(label):
    """«A<sub>1g</sub>′» of the engine -> «A1g'», as the handbook writes (orbital_files.mulliken reads it)."""
    return re.sub(r'</?sub>', '', label).replace('″', "''").replace('′', "'")


def _kind_angle(R):
    det = np.linalg.det(R)
    trace = np.trace(R)
    if det > 0:
        if abs(trace - 3) < 1e-6:
            return 'E', 0
        return 'C', int(round(np.degrees(np.arccos(np.clip((trace - 1) / 2, -1, 1)))))
    return 'S', int(round(np.degrees(np.arccos(np.clip((trace + 1) / 2, -1, 1)))))


def _same(a, b):
    return np.allclose(a, b, atol=1e-6)


def _conjugacy(ops):
    classes, seen = [], set()
    for k, a in enumerate(ops):
        if k in seen:
            continue
        members = set()
        for b in ops:
            c = b @ a @ b.T
            members |= {j for j, x in enumerate(ops) if _same(x, c)}
        seen |= members
        classes.append(sorted(members))
    return classes


def _axis(R):
    """The axis of a rotation, the normal of a reflection (unit)."""
    w, v = np.linalg.eig(R if np.linalg.det(R) > 0 else -R)
    k = int(np.argmin(np.abs(w - 1)))
    return np.real(v[:, k]) / np.linalg.norm(np.real(v[:, k]))


def _on_axis(u, positions):
    return [k for k, p in enumerate(positions) if np.linalg.norm(p - (p @ u) * u) < ON_ELEMENT]


def _in_plane(n, positions):
    return [k for k, p in enumerate(positions) if abs(p @ n) < ON_ELEMENT]


def _weight(indices, numbers):
    return (len(indices), sum(numbers[k] for k in indices))


def _rank_elements(class_ops, ops, positions, numbers, plane):
    """The classes of one kind ordered by the atoms on their elements (most first; ties by the atomic numbers): the
    rule of Mulliken (J. Chem. Phys. 23, 1997 (1955)) — z, C₂′, σv through the most atoms; None when it cannot
    decide."""
    weights = []
    for members in class_ops:
        u = _axis(ops[members[0]])
        on = _in_plane(u, positions) if plane else _on_axis(u, positions)
        weights.append(_weight(on, numbers))
    order = sorted(range(len(class_ops)), key=lambda k: weights[k], reverse=True)
    if len(set(weights)) != len(weights):
        return None
    return order


def _consistent(mapping, group, ops, classes):
    """Whether the classes of the table given to the classes of the operations keep χ(ab) = χ(a) χ(b) for every
    one-dimensional representation — what fixes σv against σd once C₂′ against C₂″ is chosen."""
    where = {}
    for table_index, members in mapping.items():
        for j in classes[members]:
            where[j] = table_index
    product = _products(ops)
    for _, chars, _ in group.irreps:
        if chars[0] != 1:
            continue
        for a in range(len(ops)):
            for b in range(len(ops)):
                if chars[where[product[a][b]]] != chars[where[a]] * chars[where[b]]:
                    return False
    return True


def _columns(mapping, group, classes):
    """The characters of every representation on every operation for a choice of the classes."""
    where = {j: t for t, members in mapping.items() for j in classes[members]}
    return tuple(tuple(chars[where[j]] for j in sorted(where)) for _, chars, _ in group.irreps)


def _products(ops):
    """The table of multiplication: product[a][b] — the index of ops[a] @ ops[b]."""
    index = {tuple(np.round(x, 4).ravel() + 0.0): j for j, x in enumerate(ops)}
    return [[index[tuple(np.round(a @ b, 4).ravel() + 0.0)] for b in ops] for a in ops]


def assign_classes(name, ops, positions, numbers):
    """{index of a class of the table: index of a class of the operations} for the group `name` of the table, or
    None. Classes told apart by their kind, angle and size need nothing more; the rest by the rule of Mulliken and by
    the products of the operations (_consistent)."""
    from itertools import permutations

    group = table(name)
    if group is None or len(ops) != sum(count for count, *_ in group.classes):
        return None
    classes = _conjugacy(ops)
    signature = [(len(m), *_kind_angle(ops[m[0]])) for m in classes]
    wanted = [(count, kind, angle) for count, _, kind, angle in group.classes]
    if sorted(signature) != sorted(wanted):
        return None
    mapping, open_ = {}, {}
    for t, w in enumerate(wanted):
        same_table = [k for k, x in enumerate(wanted) if x == w]
        same_ops = [k for k, x in enumerate(signature) if x == w]
        if len(same_ops) == 1:
            mapping[t] = same_ops[0]
        else:
            open_.setdefault(w, (same_table, same_ops))
    rules = {'C2v': 'S', 'C4v': 'S', 'C6v': 'S', 'D2': 'C', 'D2h': 'C', 'D4': 'C', 'D4h': 'C', 'D6h': 'C', 'D8h': 'C'}
    choices = [{}]
    for w, (tables, members) in open_.items():
        if w[1] == rules.get(name) and name in ('C2v',) and _planar(positions):
            # a planar C2v molecule lies in yz (Mulliken): the plane of the molecule is σv′(yz)
            normals = [_axis(ops[classes[m][0]]) for m in members]
            inside = [len(_in_plane(n, positions)) == len(positions) for n in normals]
            if inside.count(True) != 1:
                return None
            order = [members[inside.index(False)], members[inside.index(True)]]
            choices = [{**c, **dict(zip(tables, order))} for c in choices]
        elif w[1] == rules.get(name):
            if name in ('D2', 'D2h'):
                order = _d2_axes(classes, members, ops, positions, numbers)
            else:
                ranked = _rank_elements([classes[m] for m in members], ops, positions, numbers, w[1] == 'S')
                order = None if ranked is None else [members[k] for k in ranked]
                if name == 'C2v' and order:  # the plane with more atoms is σv′(yz), as the plane of a planar one
                    order = order[::-1]
            if order is None:
                return None
            choices = [{**c, **dict(zip(tables, order))} for c in choices]
        else:  # decided by the products (σv, σd of D4h, D6h; the planes of D2h)
            choices = [{**c, **dict(zip(tables, perm))} for c in choices for perm in permutations(members)]
    good = [c for c in choices if _consistent({**mapping, **c}, group, ops, classes)]
    # C₃ and C₃² (S₄ and S₄³ …) are told apart by the complex characters only: in the merged real representations
    # they have the same ones, so every choice that gives each operation the same characters is the same labelling
    if not good or len({_columns({**mapping, **c}, group, classes) for c in good}) != 1:
        return None
    return {t: classes[m] for t, m in {**mapping, **good[0]}.items()}


def _planar(positions):
    if len(positions) < 3:
        return True
    centred = positions - positions.mean(axis=0)
    return np.linalg.svd(centred, compute_uv=False)[-1] < ON_ELEMENT * np.sqrt(len(positions))


def _d2_axes(classes, members, ops, positions, numbers):
    """The C₂ classes of D2, D2h as (z, y, x), the order of the table: z through the most atoms; for a planar molecule x
    perpendicular to it (Mulliken 1955), otherwise y through more atoms than x."""
    axes = {m: _axis(ops[classes[m][0]]) for m in members}
    weights = {m: _weight(_on_axis(axes[m], positions), numbers) for m in members}
    if _planar(positions) and len(positions) > 2:
        normal = np.linalg.svd(positions - positions.mean(axis=0))[2][-1]
        x = max(members, key=lambda m: abs(axes[m] @ normal))
        rest = sorted((m for m in members if m != x), key=lambda m: weights[m], reverse=True)
        if weights[rest[0]] == weights[rest[1]]:
            return None
        return [rest[0], rest[1], x]
    ranked = sorted(members, key=lambda m: weights[m], reverse=True)
    if len({weights[m] for m in members}) != 3:
        return None
    return ranked


def from_geometry(orbital_set, tol=0.1):
    """The representations of the orbitals from the point group of the molecule (Compass, symmetry.analyze) and the
    orbitals: -> (OrbitalSet labelled, group) or (orbital_set, '') when the group or its axes are not found."""
    from modules.compass.chemistry import symmetry
    from modules.spectrum.readers.orbital_files import mulliken

    molecule = orbital_set.molecule
    found = symmetry.analyze(molecule, tol, whole=True)  # all the atoms the orbitals are on
    name = found.get('name', '')
    if 'err' in found or name == 'C1':
        return orbital_set, ''
    ops = [np.array(g, dtype=float) for g in found['operations']]
    centre = np.array(found['centre'])
    positions = np.array([a.position for a in molecule.atoms]) - centre
    from azimuth.core import Z as ATOMIC

    numbers = [ATOMIC.get(a.symbol, 0) for a in molecule.atoms]
    if name in LINEAR:
        group = Linear(name, ops)
        classes = {k: [k] for k in range(len(ops))}
    else:
        group = table(name)
        classes = None if group is None else assign_classes(name, ops, positions, numbers)
    if classes is None:
        return orbital_set, ''
    from modules.compass.chemistry.geometry_tools import BOHR

    rng = np.random.default_rng(20261201)
    centres = np.asarray(orbital_set.centres, dtype=float)
    points = centres[rng.integers(len(centres), size=SAMPLE * 2)] + rng.normal(scale=1.2, size=(SAMPLE * 2, 3))
    c = centre / BOHR
    psi = gto.basis_at(orbital_set.shells, centres, points) @ orbital_set.coefficients
    moved = [gto.basis_at(orbital_set.shells, centres, (points - c) @ R + c) @ orbital_set.coefficients
             for R in ops]  # ψ(R⁻¹ r): (R⁻¹ (r − c))ᵀ = (r − c)ᵀ R for an orthogonal R
    # one orbital at a time all at once (most sets have one): χ = ⟨ψ|Rψ⟩/⟨ψ|ψ⟩ over the points, its residual
    norm = np.einsum('pn,pn->n', psi, psi)
    single = np.array([np.einsum('pn,pn->n', psi, m) for m in moved]) / np.where(norm > 0, norm, 1)
    residual = np.array([np.abs(m - psi * x).max(axis=0) for m, x in zip(moved, single)])
    fast = (single, residual <= FIT * np.abs(psi).max(axis=0))
    names = [mulliken(n) for n, _, _ in group.irreps]
    labels = [''] * len(orbital_set.orbitals)
    counts = {}
    orbitals = orbital_set.orbitals
    start = 0
    while start < len(orbitals):
        end = start + 1
        while end < len(orbitals) and orbitals[end].spin == orbitals[start].spin and \
                abs(orbitals[end].energy - orbitals[start].energy) < DEGENERATE:
            end += 1
        for members, kind in _split(list(range(start, end)), orbitals, psi, moved, classes, group, fast):
            if kind is None:
                continue
            parts = []
            for index, times in (kind if isinstance(kind, tuple) else ((kind, 1),)):
                for _ in range(times):  # each representation of a mixed set takes its number: 7a₁+6b₂+8e₁+8e₃
                    key = (orbitals[start].spin, index)
                    counts[key] = counts.get(key, 0) + 1
                    parts.append(f'{counts[key]}{names[index]}')
            for k in members:
                labels[k] = '+'.join(parts)
        start = end
    from dataclasses import replace as _replace

    done = tuple(_replace(o, symmetry=label) for o, label in zip(orbitals, labels))
    return _replace(orbital_set, orbitals=done, point_group=name, symmetry_source='azimuth'), name


def _split(members, orbitals, psi, moved, classes, group, fast=None):
    """[(orbitals, representation index or None)] of a set of orbitals close in energy: the whole set when it is one
    irreducible representation, otherwise cut at its largest gap in energy, again and again (the 1s orbitals of the
    three F of BF₃ are a₁′ and e′ within 10⁻⁵ Eh)."""
    if len(members) == 1 and fast is not None:
        n = members[0]
        chi = None if not fast[1][:, n].all() else [float(np.mean(fast[0][classes[t], n]))
                                                    for t in range(len(group.classes))]
        return [(members, None if chi is None else _reduced(chi, group))]
    kind = _representation(psi[:, members], [m[:, members] for m in moved], classes, group)
    if kind is not None or len(members) == 1:
        return [(members, kind)]
    gaps = [orbitals[members[k + 1]].energy - orbitals[members[k]].energy for k in range(len(members) - 1)]
    cut = int(np.argmax(gaps)) + 1
    parts = _split(members[:cut], orbitals, psi, moved, classes, group, fast) + \
        _split(members[cut:], orbitals, psi, moved, classes, group, fast)
    # what no cut separates — orbitals of different kinds equal in energy, which the program mixed (the 2p of the
    # eight S of S₈ within 10⁻⁵ Eh) — is one set of several representations when it is closed under the group
    loose = [k for part, kind in parts if kind is None for k in part]
    if len(loose) > 1:
        chi = _characters(psi[:, loose], [m[:, loose] for m in moved], classes, group)
        mixed = None if chi is None else _composition(chi, group, len(loose))
        if mixed is not None:
            parts = sorted([(part, kind) for part, kind in parts if kind is not None] + [(loose, mixed)])
    return parts


def _representation(psi, moved, classes, group):
    """The index of the irreducible representation of a set of orbitals, or None (not closed or reducible)."""
    chi = _characters(psi, moved, classes, group)
    return None if chi is None else _reduced(chi, group)


def _characters(psi, moved, classes, group):
    """χ(R) = tr D with ψ(R⁻¹ r) = ψ(r) D fitted over the points, per class; None for a set not closed under R (a
    residual above FIT)."""
    scale = np.abs(psi).max()
    if scale == 0:
        return None
    chi = []
    for t in range(len(group.classes)):
        values = []
        for j in classes[t]:
            D, *_ = np.linalg.lstsq(psi, moved[j], rcond=None)
            if np.abs(psi @ D - moved[j]).max() > FIT * scale:
                return None
            values.append(np.trace(D))
        chi.append(float(np.mean(values)))
    return chi


def _composition(chi, group, size):
    """((representation, times), …) of a reducible set of size orbitals, or None: its reduction must be whole numbers
    whose dimensions add up to the size."""
    if isinstance(group, Linear):
        return None
    h = sum(count for count, *_ in group.classes)
    found, total = [], 0
    for index, ((_, chars, _), merged) in enumerate(zip(group.irreps, group.merged)):
        n = sum(g * x * y for (g, *_), x, y in zip(group.classes, chi, chars)) / h / (2 if merged else 1)
        if abs(n - round(n)) > 0.01 or round(n) < 0:
            return None
        if round(n):
            found.append((index, int(round(n))))
            total += int(round(n)) * int(round(chars[0]))
    if total != size or [times for _, times in found] in ([], [1]):
        return None  # one representation once: _reduced labels it
    return tuple(found)


def _reduced(chi, group):
    """The index of the one irreducible representation of characters chi, or None: n_i = (1/h) Σ g χ χ_i, halved for a
    merged pair (its characters are the sum of two); a linear molecule — Linear.identify."""
    if isinstance(group, Linear):
        return group.identify(chi)
    h = sum(count for count, *_ in group.classes)
    counts = []
    for (_, chars, _), merged in zip(group.irreps, group.merged):
        n = sum(g * x * y for (g, *_), x, y in zip(group.classes, chi, chars)) / h / (2 if merged else 1)
        if abs(n - round(n)) > 0.01 or round(n) < 0:
            return None
        counts.append(int(round(n)))
    if sum(counts) != 1:
        return None
    return counts.index(1)


def label(orbital_set):
    """The orbitals as the window shows them: the labels of the file (ORCA UseSym, a Molden «Sym=» of a real group)
    kept; without them — or with the «a» of a calculation in C1 — those from the geometry (from_geometry)."""
    kinds = {_kind(o.symmetry).lower() for o in orbital_set.orbitals}
    if kinds - {'', 'a'}:
        return orbital_set
    try:
        return from_geometry(orbital_set)[0]
    except (ValueError, np.linalg.LinAlgError):  # a structure the analysis of symmetry does not take
        return orbital_set
