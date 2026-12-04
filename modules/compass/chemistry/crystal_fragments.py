"""A fragment searched in a crystal — a functional group or the atoms chosen on the model — as a list and on the model
(as the substructure search of Mercury's «Motif search»).

§1 THEORY
    A packing is often told by where a group sits: the carboxylic acids and their dimers, the amides, the nitro groups,
    the waters of a hydrate, the aromatic rings that stack. A fragment is a small graph — elements and bonds — and its
    places in the crystal are the subgraphs of the periodic graph of the cell (bonds by covalent radii, as everywhere
    in Компас · Кристалл) with the same elements and bonds; an atom of the fragment may ask for a number of bonds too
    (the O of a hydroxyl has two, that of a carbonyl one).
§2 ALGORITHM
    The periodic graph: crystal_symmetry.walk — every atom of the cell and its bonded neighbours with their cell shifts.
    The atoms of the fragment are put in the order of a walk from the first one (a fragment in two pieces is refused);
    each in turn is given an atom of the cell with a shift, of its element (and number of bonds, if asked), bonded to
    the atoms already given as the fragment wants, not used twice (backtracking). A place is the set of (atom, shift)
    moved so that its least member has no shift — the same place reached by another order of the atoms of the fragment
    (a ring turned or mirrored) or in another cell is one. The places are grouped by the labels of their atoms (places
    equal by symmetry have the same labels) with their number in the cell.
    On the model (a block of cells, a shell…): the same search on the graph of the model (bonds by the radii of the
    crystal, _model_bonds), each
    place named by the labels of its atoms — the atom of the cell at the same fractional position modulo 1.
§4 SPECIFICATION
    Fragment(name, elements, bonds, degrees=None); GROUPS — the groups offered; from_model(molecule, indices) ->
    Fragment; from_smiles(text, hydrogens=False) -> Fragment (0.317.0: heavy atoms as a substructure, or all atoms with
    their numbers of bonds); find(crystal, fragment, factor=None) -> Found(places, rows); rows: (labels text, number in the cell,
    formula of the molecule or '' in a framework); on_model(molecule, crystal, fragment) -> {labels text: [[i, …], …]};
    pairs(crystal, found, d_max) -> (Pair(first, second, shift, distance, atoms), …) by distance — two places nearer
    than d_max Å by their nearest atoms (the second moved by the lattice vector shift), each pair once in the cell
    (the carboxylic dimers: two COOH, O···O 2.6 Å; the stacking of rings).
§7 TESTS tests/compass/test_crystal_fragments.py.
§8' ROBUSTNESS / ERRORS
    ValueError: a fragment of one atom, in two pieces or of more than MAX_ATOMS atoms; more than MAX_PLACES places stop
    the search (the list says so).
"""

from dataclasses import dataclass

from azimuth.i18n import tr

MAX_ATOMS = 30
MAX_PLACES = 5000


@dataclass(frozen=True)
class Fragment:
    name: str
    elements: tuple  # symbols
    bonds: tuple  # ((i, j), …)
    degrees: tuple = None  # per atom: the number of its bonds, or None — any


def _group(name, elements, bonds, degrees=None):
    return Fragment(name, tuple(elements), tuple(bonds), tuple(degrees) if degrees else None)


# the groups offered in the window; the numbers of bonds keep a carbonyl O from being a hydroxyl, a water from an OH
GROUPS = (
    _group('Карбоксильная группа COOH', 'COOH', ((0, 1), (0, 2), (2, 3)), (3, 1, 2, 1)),
    _group('Карбоксилат COO⁻', 'COO', ((0, 1), (0, 2)), (3, 1, 1)),
    _group('Амидная группа C(=O)N', 'CON', ((0, 1), (0, 2)), (3, 1, 3)),
    _group('Нитрогруппа NO₂', 'NOO', ((0, 1), (0, 2)), (3, 1, 1)),
    _group('Гидроксил O–H', 'OH', ((0, 1),), (2, 1)),
    _group('Аминогруппа NH₂', 'NHH', ((0, 1), (0, 2)), (3, 1, 1)),
    _group('Вода H₂O', 'OHH', ((0, 1), (0, 2)), (2, 1, 1)),
    _group('Бензольное кольцо', 'CCCCCC', ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0)), (3,) * 6),
    _group('Пиридиновое кольцо', 'NCCCCC', ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0)), (2, 3, 3, 3, 3, 3)),
)


def _order(fragment):
    """The atoms of the fragment in the order of a walk from the first, each after one of its bonded atoms."""
    n = len(fragment.elements)
    if n < 2:
        raise ValueError(tr('Во фрагменте нужно хотя бы два атома.'))
    if n > MAX_ATOMS:
        raise ValueError(tr('Во фрагменте не больше {} атомов.').format(MAX_ATOMS))
    near = [[] for _ in range(n)]
    for i, j in fragment.bonds:
        near[i].append(j)
        near[j].append(i)
    order, seen = [0], {0}
    for k in order:
        for j in near[k]:
            if j not in seen:
                seen.add(j)
                order.append(j)
    if len(order) != n:
        raise ValueError(tr('Атомы фрагмента должны быть связаны между собой.'))
    return order, near


def _search(fragment, symbols, neighbours, starts, limit=MAX_PLACES):
    """The places: {frozenset((node, …))} where a node is what neighbours(node) takes and gives; symbols(node), the
    degree of a node — len(neighbours(node)); starts — the nodes the first atom may be."""
    order, near = _order(fragment)
    degrees = fragment.degrees
    places, full = [], False
    mapping = {}
    used = set()

    def fits(k, node):
        if symbols(node) != fragment.elements[k] or node in used:
            return False
        if degrees is not None and degrees[k] is not None and len(neighbours(node)) != degrees[k]:
            return False
        bonded = set(neighbours(node))
        return all(mapping[j] in bonded for j in near[k] if j in mapping)

    def step(depth):
        nonlocal full
        if full:
            return
        if depth == len(order):
            places.append(dict(mapping))
            full = len(places) >= limit * 24  # the same place reached in several orders: room for them
            return
        k = order[depth]
        anchor = next(j for j in near[k] if j in mapping) if depth else None
        for node in (starts if anchor is None else neighbours(mapping[anchor])):
            if fits(k, node):
                mapping[k] = node
                used.add(node)
                step(depth + 1)
                used.discard(node)
                del mapping[k]

    step(0)
    return places, full


@dataclass(frozen=True)
class Found:
    places: tuple  # each: ((cell atom, shift), …) in the order of the atoms of the fragment
    rows: tuple  # (labels text, number in the cell, formula)
    full: bool  # MAX_PLACES reached


def _labels(atoms, members):
    return ', '.join(sorted({atoms[i][4] for i in members}, key=_natural))


def _natural(text):
    import re

    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', text)]


def find(crystal, fragment, factor=None):
    from modules.compass.chemistry import crystal_symmetry as cs

    w = cs.walk(crystal, factor)
    atoms = w.atoms
    cache = {}

    def neighbours(node):
        atom, shift = node
        if atom not in cache:
            cache[atom] = tuple(w.edges[atom])
        return tuple((j, (shift[0] + s[0], shift[1] + s[1], shift[2] + s[2])) for j, s in cache[atom])

    starts = [(i, (0, 0, 0)) for i in range(len(atoms))]
    found, full = _search(fragment, lambda node: atoms[node[0]][0], neighbours, starts)
    unique = {}
    for mapping in found:
        members = sorted(mapping.values())
        base = members[0][1]
        key = frozenset((a, tuple(s[k] - base[k] for k in range(3))) for a, s in members)
        if key not in unique:
            unique[key] = tuple(mapping[k] for k in range(len(fragment.elements)))
        if len(unique) >= MAX_PLACES:
            full = True
            break
    places = tuple(unique.values())
    groups = {}
    for place in places:
        members = [a for a, _ in place]
        text = _labels(atoms, members)
        component = w.component[members[0]]
        formula = '' if w.periods.get(component) else _formula(atoms, w.component, component)
        groups.setdefault((text, formula), 0)
        groups[(text, formula)] += 1
    rows = tuple((text, n, formula) for (text, formula), n in sorted(groups.items(), key=lambda kv: _natural(kv[0][0])))
    return Found(places, rows, full)


@dataclass(frozen=True)
class Pair:
    first: int  # the places of found.places
    second: int
    shift: tuple  # the lattice vector the second is moved by
    distance: float  # Å, between the nearest atoms of the two
    atoms: tuple  # (cell atom of the first, cell atom of the second) at that distance


def pairs(crystal, found, d_max):
    """§4: the places of found nearer to each other than d_max Å, each pair once in the cell."""
    import numpy as np

    from modules.compass.chemistry import crystal as cr

    if not found.places or d_max <= 0:
        return ()
    cell = cr.unit_cell(crystal)
    vectors = np.array(crystal.cell.vectors(), dtype=float)
    frac = np.array([a[1:4] for a in cell], dtype=float)

    def xyz(place):
        return np.array([(frac[a] + np.array(s, dtype=float)) @ vectors for a, s in place])

    points = [xyz(place) for place in found.places]
    centres = [p.mean(axis=0) for p in points]
    reach = [float(np.max(np.linalg.norm(p - c, axis=1))) for p, c in zip(points, centres)]
    shortest = float(min(np.linalg.norm(vectors, axis=1)))
    span = int(np.ceil((2 * max(reach) + d_max) / shortest)) + 1
    shifts = [(i, j, k) for i in range(-span, span + 1) for j in range(-span, span + 1) for k in range(-span, span + 1)]
    out, seen = [], set()
    for a, (pa, ca) in enumerate(zip(points, centres)):
        own_a = {(atom, tuple(sh)) for atom, sh in found.places[a]}
        for b, (pb, cb) in enumerate(zip(points, centres)):
            if b < a:
                continue
            for shift in shifts:
                if a == b and shift == (0, 0, 0):
                    continue
                move = np.array(shift, dtype=float) @ vectors
                if np.linalg.norm(cb + move - ca) > reach[a] + reach[b] + d_max:
                    continue
                own_b = {(atom, tuple(sh[k] + shift[k] for k in range(3))) for atom, sh in found.places[b]}
                if own_a & own_b:  # places sharing atoms (two rings of naphthalene) are not a pair
                    continue
                d = np.linalg.norm(pa[:, None, :] - (pb + move)[None, :, :], axis=2)
                k = np.unravel_index(int(np.argmin(d)), d.shape)
                if d[k] > d_max:
                    continue
                # the same pair seen from its other end: a place with itself moved by −shift
                key = (a, a, max(shift, tuple(-x for x in shift))) if a == b else (a, b, shift)
                if key in seen:
                    continue
                seen.add(key)
                out.append(Pair(a, b, shift, float(d[k]), (found.places[a][k[0]][0], found.places[b][k[1]][0])))
    return tuple(sorted(out, key=lambda p: p.distance))


def _formula(atoms, component, which):
    from modules.compass.chemistry.crystal_symmetry import _count, _formula_text

    return _formula_text(_count(atoms[i][0] for i, c in enumerate(component) if c == which))


def _model_bonds(molecule, factor=None):
    """The bonds of the model as the crystal has them (crystal_symmetry.walk: the radii of coordination.radius, the
    factor of «Настройки»), so that a fragment chosen on the model is the one searched in the cell — the radii of the
    molecule builder know a few elements only, and a Zn–O of 1.94 Å was no bond there. Bonds given with the model are
    taken as they are."""
    import numpy as np

    from modules.compass.chemistry.crystal_symmetry import _radius

    if molecule.bonds is not None:
        return [(a, b) for a, b, *_ in molecule.bonds]
    if factor is None:
        from azimuth import defaults

        factor = defaults.get('bond_factor')
    xyz = np.array([a.position for a in molecule.atoms], dtype=float)
    radii = np.array([_radius(a.symbol) if a.symbol != 'X' else 0.0 for a in molecule.atoms])
    d = np.linalg.norm(xyz[:, None, :] - xyz[None, :, :], axis=2)
    hit = (d <= factor * (radii[:, None] + radii[None, :])) & (d > 0.1) & (radii[:, None] > 0) & (radii[None, :] > 0)
    return [(int(i), int(j)) for i, j in zip(*np.nonzero(np.triu(hit, 1)))]


def from_model(molecule, indices):
    """The fragment of the atoms chosen on the model: their elements and the bonds between them (any number of bonds
    to other atoms)."""
    chosen = sorted({int(i) for i in indices})
    where = {k: n for n, k in enumerate(chosen)}
    bonds = tuple(sorted({(min(where[a], where[b]), max(where[a], where[b]))
                          for a, b in _model_bonds(molecule) if a in where and b in where}))
    elements = tuple(molecule.atoms[k].symbol for k in chosen)
    fragment = Fragment(tr('Выделенные атомы ({})').format(_formula_text_of(elements)), elements, bonds)
    _order(fragment)  # one piece, two atoms or more
    return fragment


def from_smiles(text, hydrogens=False):
    """A fragment drawn as SMILES (Mercury: a query drawn apart from the crystal). Without hydrogens — its heavy
    atoms and their bonds, any number of further bonds (a substructure: «CC(=O)O» finds the carboxyl with the carbon
    it is on); with hydrogens — all its atoms, the implicit H of SMILES too, each atom with exactly its number of
    bonds (the whole molecule, its hydrogens found in the crystal)."""
    from modules.compass.chemistry.names import smiles_graph

    try:
        symbols, links, _orders = smiles_graph(str(text).strip(), strict=True)
    except ValueError:
        raise ValueError(tr('Не удалось разобрать SMILES фрагмента.')) from None
    keep = [k for k, s in enumerate(symbols) if hydrogens or s != 'H']
    where = {k: n for n, k in enumerate(keep)}
    bonds = tuple(sorted({(min(where[a], where[b]), max(where[a], where[b])) for a, b in links
                          if a in where and b in where}))
    elements = tuple(symbols[k] for k in keep)
    degrees = None
    if hydrogens:
        counts = [0] * len(symbols)
        for a, b in links:
            counts[a] += 1
            counts[b] += 1
        degrees = tuple(counts[k] for k in keep)
    fragment = Fragment(tr('SMILES {}').format(str(text).strip()), elements, bonds, degrees)
    _order(fragment)  # one piece, two atoms or more
    return fragment


def _formula_text_of(elements):
    from modules.compass.chemistry.crystal_symmetry import _count, _formula_text

    return _formula_text(_count(elements))


def on_model(molecule, crystal, fragment, allowed=None):
    """{labels text: [[model atom, …], …]} — the places of the fragment on the model, named as the rows of find. The
    numbers of bonds are not asked here (an atom at the edge of a block has lost some), only the names of the places
    in allowed (the rows of find) are kept."""
    from dataclasses import replace

    import numpy as np

    from modules.compass.chemistry import crystal as cr

    if molecule is None or not molecule.atoms:
        return {}
    near = [[] for _ in molecule.atoms]
    for a, b in _model_bonds(molecule):
        near[a].append(b)
        near[b].append(a)
    free = replace(fragment, degrees=None)
    found, _ = _search(free, lambda k: molecule.atoms[k].symbol, lambda k: near[k], range(len(molecule.atoms)))
    cell = cr.unit_cell(crystal)
    vectors = np.array(crystal.cell.vectors(), dtype=float)
    inverse = np.linalg.inv(vectors)
    frac_cell = np.array([a[1:4] for a in cell], dtype=float) % 1.0
    xyz = np.array([a.position for a in molecule.atoms], dtype=float)
    frac = (xyz @ inverse) % 1.0
    label = []
    for k, f in enumerate(frac):
        d = np.abs(frac_cell - f)
        d = np.minimum(d, 1 - d) @ vectors  # near in Å, across the edge of the cell too
        n = int(np.argmin(np.linalg.norm(d, axis=1)))
        label.append(n)
    out, seen = {}, set()
    for mapping in found:
        members = frozenset(mapping.values())
        if members in seen:
            continue
        seen.add(members)
        text = _labels(cell, [label[k] for k in members])
        if allowed is None or text in allowed:
            out.setdefault(text, []).append(sorted(members))
    return out
