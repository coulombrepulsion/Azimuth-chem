"""The topology of the net of a crystal: coordination sequences, point symbols and the name of the net (as ToposPro).

§1 THEORY
    A framework crystal is a periodic graph: the atoms are its nodes, the bonds its edges. The graph, not the
    geometry, tells what kind of framework it is: diamond, sphalerite and ice Ih have the same dia net (Ic) or lon (Ih)
    once each tetrahedral centre is a node. The coordination sequence of a node — the numbers of nodes N₁, N₂, … at
    1, 2, … bonds from it (Brunner & Laves 1971; Meier & Moeck 1979) — and the total td10 = 1 + N₁ + … + N₁₀ almost
    always tell nets apart; pcu: Nₖ = 4k² + 2, bcu: 6k² + 2, fcu: 10k² + 2, dia: td10 = 981. The point symbol of a node
    (Wells; Blatov, O'Keeffe & Proserpio 2010) counts for every pair of its bonds the shortest cycle through both:
    {6⁶} of dia (all 6 angles in 6-cycles), {4¹²·6³} of pcu (12 right angles in squares, 3 straight ones in hexagons).
    The name of the net is that of the Reticular Chemistry Structure Resource (RCSR: dia, pcu, qtz …; O'Keeffe et al.,
    Acc. Chem. Res. 41, 1782 (2008)).
    The underlying net (the standard simplification of ToposPro): atoms of the elements left out (hydrogen by default)
    are not nodes; then nodes with one bond are removed and those with two are contracted into an edge between their
    neighbours, again until none is left — the O of SiO₂ bridging two Si go, and quartz becomes qtz of the Si atoms.
    Molecules (parts of the graph with no period) are no part of a net. A metal–organic framework is read through its
    building units (the standard and the cluster representations of ToposPro; Alexandrov et al., CrystEngComm 13, 3947
    (2011)): nodes='ligands' — every organic ligand (a part of the non-metal atoms bonded together that has carbon)
    becomes one node; nodes='clusters' — also every inorganic building unit (metal atoms with the carbon-free ligands
    between them: μ-O, OH, halides, water) becomes one node. A unit with a period of its own (a rod, a layer) stays as
    atoms. After that the ligands joining two units are contracted into edges by the simplification: MOF-5 becomes
    pcu, a square grid of Cu₂ paddle wheels sql (both tested on idealised models); HKUST-1 — tbo, not in NETS2.
§2 ALGORITHM
    The quotient graph: the atoms of the unit cell (crystal.unit_cell) and the bonds (i, j, T) — the atom j in the cell
    T bonded to i when d ≤ factor·(rᵢ + rⱼ), covalent radii as the model has them (crystal_symmetry.walk); hetero —
    only bonds between different elements (rock salt: Na–Cl, not Na–Na; CsCl: the 8 of bcu). The period of a part —
    the rank of the lattice vectors of its cycles (shifts met again along a spanning tree). Coordination sequences —
    breadth-first search on the infinite graph, a node is (atom, T). Point symbols — for each pair of neighbours p, q
    of the node v the shortest path p → q avoiding v (breadth-first, up to MAX_RING − 2 steps), the cycle is two
    longer. Nodes of one kind: the same element, coordination sequence and point symbol (copies by symmetry).
§4 SPECIFICATION
    topology(crystal, factor=None, hetero=False, skip=('H',), simplify=True, shells=SHELLS, nodes='atoms') ->
        Topology(kinds
        (Kind(label, symbol, count, cn, cs, td, point), …), period 1–3, parts (the number of parts with a period),
        net — the RCSR name or '', removed — the atoms left out by simplification, edges — the number in the cell,
        groups — the building units contracted; Kind.symbol of a unit — its formula, 'Cu2O8').
    Topology.nodes, Topology.links — the net for the model (model_lines).
    model_lines(found, rows, low, high) -> (points, segments) — the nodes and edges of the net in the cells low…high
        (fractional bounds of the model), Cartesian Å.
    contract(graph, groups) -> {node: (members, shifts)}; formula(symbols) -> 'C8O4'; NODES; NONMETALS.
    point_text(point) -> '4¹²·6³'; total_text(kinds) -> '{4¹²·6³}' or '{6³}₂{6⁶}₃' for several kinds;
    NETS {name: (period, cn, cs[:10], point)}; NETS2 {name: (period, ((share, cn, cs[:10], point), …))}.
§7 TESTS tests/compass/test_crystal_topology.py — dia (diamond), lon, qtz (α-quartz with its O contracted), sod,
    nbo (NbO, hetero), pcu (rock salt, hetero), bcu (CsCl, hetero), fcu (copper), hcb (graphene), sql, hxl, srs;
    of two kinds: rtl, flu, pts, nia, sphalerite (dia), wurtzite (lon); MOF-5 by its clusters — pcu.
§8' ROBUSTNESS / ERRORS
    ValueError with a sentence: no atoms; no periodic part (a molecular crystal — its molecules are not bonded into a
    framework); more than MAX_NODES nodes in the cell.
"""

from dataclasses import dataclass
from math import ceil

from azimuth.i18n import tr

SHELLS = 10
MAX_RING = 12  # the longest cycle of a point symbol
MAX_NODES = 1500

SUPER = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')
SUB = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')

# RCSR names by period, coordination number, the first ten terms of the coordination sequence and the point symbol;
# each checked by tests/compass/test_crystal_topology.py on a structure of that net
NETS = {
    'dia': (3, 4, (4, 12, 24, 42, 64, 92, 124, 162, 204, 252), ((6, 6),)),
    'lon': (3, 4, (4, 12, 25, 44, 67, 96, 130, 170, 214, 264), ((6, 6),)),
    'qtz': (3, 4, (4, 12, 30, 52, 80, 116, 156, 204, 258, 318), ((6, 4), (8, 2))),
    'sod': (3, 4, (4, 10, 20, 34, 52, 74, 100, 130, 164, 202), ((4, 2), (6, 4))),
    'nbo': (3, 4, (4, 12, 28, 50, 76, 110, 148, 194, 244, 302), ((6, 4), (8, 2))),
    'pcu': (3, 6, (6, 18, 38, 66, 102, 146, 198, 258, 326, 402), ((4, 12), (6, 3))),
    'bcu': (3, 8, (8, 26, 56, 98, 152, 218, 296, 386, 488, 602), ((4, 24), (6, 4))),
    'fcu': (3, 12, (12, 42, 92, 162, 252, 362, 492, 642, 812, 1002), ((3, 24), (4, 36), (5, 6))),
    'srs': (3, 3, (3, 6, 12, 24, 35, 48, 69, 86, 108, 138), ((10, 3),)),
    'hcb': (2, 3, (3, 6, 9, 12, 15, 18, 21, 24, 27, 30), ((6, 3),)),
    'sql': (2, 4, (4, 8, 12, 16, 20, 24, 28, 32, 36, 40), ((4, 4), (6, 2))),
    'hxl': (2, 6, (6, 12, 18, 24, 30, 36, 42, 48, 54, 60), ((3, 6), (4, 6), (5, 3))),
}


# nets of two kinds of nodes: period, ((share, cn, cs[:10], point), …) — the shares in the smallest whole numbers;
# checked on rutile, fluorite, cooperite PtS and NiAs (tests/compass/test_crystal_topology.py)
NETS2 = {
    'rtl': (3, ((1, 6, (6, 10, 38, 34, 102, 74, 198, 130, 326, 202), ((4, 2), (6, 10), (8, 3))),
                (2, 3, (3, 14, 19, 62, 51, 144, 99, 254, 163, 400), ((4, 1), (6, 2))))),
    'flu': (3, ((1, 8, (8, 12, 48, 42, 128, 92, 248, 162, 408, 252), ((4, 12), (6, 12), (8, 4))),
                (2, 4, (4, 22, 24, 82, 64, 182, 124, 322, 204, 502), ((4, 6),)))),
    'pts': (3, ((1, 4, (4, 10, 24, 42, 64, 92, 124, 162, 204, 252), ((4, 2), (8, 4))),
                (1, 4, (4, 10, 24, 42, 64, 90, 124, 162, 204, 250), ((4, 2), (8, 4))))),
    'nia': (3, ((1, 6, (6, 20, 42, 74, 114, 164, 222, 290, 366, 452), ((4, 12), (6, 3))),
                (1, 6, (6, 18, 42, 74, 114, 162, 222, 290, 366, 450), ((4, 9), (6, 6))))),
}


@dataclass(frozen=True)
class Kind:
    label: str  # the label of the first atom of this kind
    symbol: str
    count: int  # nodes of this kind in the cell
    cn: int
    cs: tuple
    td: int  # 1 + the terms of cs
    point: tuple  # ((ring, number), …) by ring; a pair with no cycle up to MAX_RING is left out


@dataclass(frozen=True)
class Topology:
    kinds: tuple
    period: int
    parts: int
    net: str
    removed: int
    edges: int
    groups: int = 0  # the groups of atoms contracted into one node each (nodes='ligands' or 'clusters')
    nodes: tuple = ()  # ((node, fractional position), …) of the nodes left — an atom, or the centre of a unit
    links: tuple = ()  # ((node, node, lattice shift), …) — each edge once: from the first node to the second + shift


def point_text(point):
    return '·'.join(f'{ring}{str(n).translate(SUPER) if n > 1 else ""}' for ring, n in point) or '—'


def total_text(kinds):
    if len(kinds) == 1:
        return '{' + point_text(kinds[0].point) + '}'
    counts = [k.count for k in kinds]
    g = 0
    for c in counts:
        g = _gcd(g, c)
    return ''.join('{' + point_text(k.point) + '}' + (str(k.count // g).translate(SUB) if k.count // g > 1 else '')
                   for k in kinds)


def _gcd(a, b):
    while b:
        a, b = b, a % b
    return a


def _add(s, t):
    return (s[0] + t[0], s[1] + t[1], s[2] + t[2])


def _sub(s, t):
    return (s[0] - t[0], s[1] - t[1], s[2] - t[2])


def _bonds(atoms, rows, factor, hetero):
    """{i: {(j, T)}} — the bonds of the atoms of the cell (fractional coordinates) by covalent radii."""
    import numpy as np

    from modules.compass.chemistry import crystal_symmetry as cs

    n = len(atoms)
    frac = np.array([a[1:4] for a in atoms], dtype=float).reshape(n, 3)
    radii = np.array([cs._radius(a[0]) for a in atoms])
    limit = factor * (radii[:, None] + radii[None, :])
    if hetero:
        symbols = np.array([a[0] for a in atoms])
        limit = np.where(symbols[:, None] == symbols[None, :], 0.0, limit)
    volume = abs(np.linalg.det(rows))
    widths = [volume / np.linalg.norm(np.cross(rows[(k + 1) % 3], rows[(k + 2) % 3])) for k in range(3)]
    reach = [int(ceil(limit.max() / w)) + 1 for w in widths]
    cart = frac @ rows
    out = {i: set() for i in range(n)}
    for s in ((i, j, k) for i in range(-reach[0], reach[0] + 1) for j in range(-reach[1], reach[1] + 1)
              for k in range(-reach[2], reach[2] + 1)):
        moved = cart + np.array(s, dtype=float) @ rows
        d = np.linalg.norm(moved[None, :, :] - cart[:, None, :], axis=2)
        for i, j in zip(*np.nonzero((d <= limit) & (d > 0.1))):
            out[int(i)].add((int(j), s))
    return out


def _period(graph, members):
    """The rank of the lattice vectors of the cycles of a connected part (its nodes members)."""
    import numpy as np

    start = members[0]
    shift = {start: (0, 0, 0)}
    stack, found = [start], []
    while stack:
        i = stack.pop()
        for j, s in graph[i]:
            want = _add(shift[i], s)
            if j not in shift:
                shift[j] = want
                stack.append(j)
            elif shift[j] != want:
                found.append(_sub(want, shift[j]))
    return int(np.linalg.matrix_rank(np.array(found, dtype=float))) if found else 0


def _parts(graph):
    seen, parts = set(), []
    for start in graph:
        if start in seen:
            continue
        seen.add(start)
        members, stack = [start], [start]
        while stack:
            i = stack.pop()
            for j, _s in graph[i]:
                if j not in seen:
                    seen.add(j)
                    members.append(j)
                    stack.append(j)
        parts.append(members)
    return parts


def _drop(graph, k):
    for j, s in graph.pop(k):
        if j != k:
            graph[j].discard((k, _sub((0, 0, 0), s)))


def _simplify(graph):
    """Remove the nodes with less than two bonds and contract those with two, until none is left; the number gone."""
    gone = 0
    changed = True
    while changed:
        changed = False
        for k in list(graph):
            if k not in graph:
                continue
            bonds = list(graph[k])
            if len(bonds) < 2:
                _drop(graph, k)
            elif len(bonds) == 2:
                (a, s1), (b, s2) = bonds
                _drop(graph, k)
                if not (a == b and s1 == s2):
                    graph[a].add((b, _sub(s2, s1)))
                    graph[b].add((a, _sub(s1, s2)))
            else:
                continue
            gone += 1
            changed = True
    return gone


NONMETALS = {'H', 'He', 'B', 'C', 'N', 'O', 'F', 'Ne', 'Si', 'P', 'S', 'Cl', 'Ar', 'As', 'Se', 'Br', 'Kr', 'Te', 'I',
             'Xe', 'At', 'Rn'}
NODES = ('atoms', 'ligands', 'clusters', 'chosen')


def _components(graph, chosen):
    """The connected parts of the graph among the nodes chosen (bonds between them only)."""
    seen, out = set(), []
    for start in sorted(chosen):
        if start in seen:
            continue
        seen.add(start)
        members, stack = [start], [start]
        while stack:
            i = stack.pop()
            for j, _s in graph[i]:
                if j in chosen and j not in seen:
                    seen.add(j)
                    members.append(j)
                    stack.append(j)
        out.append(members)
    return out


def _offsets(graph, members):
    """{atom: the lattice shift of its copy in one connected copy of the group}, or None when the group goes on
    through the next cell (it has a period: a rod or a layer, not a node)."""
    inside = set(members)
    shift = {members[0]: (0, 0, 0)}
    stack = [members[0]]
    while stack:
        i = stack.pop()
        for j, s in graph[i]:
            if j not in inside:
                continue
            want = _add(shift[i], s)
            if j not in shift:
                shift[j] = want
                stack.append(j)
            elif shift[j] != want:
                return None
    return shift


def formula(symbols):
    counts = {}
    for x in symbols:
        counts[x] = counts.get(x, 0) + 1
    order = (['C', 'H'] if 'C' in counts else []) + sorted(x for x in counts if 'C' not in counts or x not in 'CH')
    return ''.join(x + (str(counts[x]) if counts[x] > 1 else '') for x in order if x in counts)


def contract(graph, groups):
    """The graph with each group of atoms (finite: no period of its own) made one node — the smallest atom of the group;
    a bond from atom i of one group to (j, s) of another becomes a bond between the groups shifted by s + tᵢ − tⱼ (t —
    the shift of the atom in the connected copy of its group). Returns {node: (members, {atom: shift})} of the groups
    contracted."""
    made = {}
    where = {}
    for members in groups:
        if len(members) < 2:
            continue
        shift = _offsets(graph, members)
        if shift is None:
            continue
        node = min(members)
        made[node] = (sorted(members), shift)
        for i in members:
            where[i] = (node, shift[i])
    if not made:
        return made
    new = {}
    for i, bonds in graph.items():
        gi, ti = where.get(i, (i, (0, 0, 0)))
        out = new.setdefault(gi, set())
        for j, s in bonds:
            gj, tj = where.get(j, (j, (0, 0, 0)))
            t = _sub(_add(s, ti), tj)
            if gi == gj and t == (0, 0, 0):
                continue
            out.add((gj, t))
    graph.clear()
    graph.update(new)
    return made


def coordination_sequence(graph, start, shells=SHELLS):
    seen = {(start, (0, 0, 0))}
    frontier, out = [(start, (0, 0, 0))], []
    for _ in range(shells):
        nxt = []
        for i, t in frontier:
            for j, s in graph[i]:
                node = (j, _add(t, s))
                if node not in seen:
                    seen.add(node)
                    nxt.append(node)
        out.append(len(nxt))
        frontier = nxt
    return tuple(out)


def _path(graph, a, b, avoid, limit):
    """The number of bonds of the shortest path a → b (nodes (atom, T)) not through avoid, None beyond limit."""
    if a == b:
        return 0
    seen = {a, avoid}
    frontier, steps = [a], 0
    while frontier and steps < limit:
        steps += 1
        nxt = []
        for i, t in frontier:
            for j, s in graph[i]:
                node = (j, _add(t, s))
                if node == b:
                    return steps
                if node not in seen:
                    seen.add(node)
                    nxt.append(node)
        frontier = nxt
    return None


def point_symbol(graph, v):
    origin = (v, (0, 0, 0))
    near = sorted(graph[v])
    rings = {}
    for x in range(len(near)):
        for y in range(x + 1, len(near)):
            d = _path(graph, near[x], near[y], origin, MAX_RING - 2)
            if d is not None:
                rings[d + 2] = rings.get(d + 2, 0) + 1
    return tuple(sorted(rings.items()))


def name(period, kinds):
    """The RCSR name of the net: the kinds of nodes alike in coordination sequence and point symbol taken as one
    (Zn and S of sphalerite — dia), then the table of one kind (NETS) or of two (NETS2); '' when not there."""
    classes = {}
    for k in kinds:
        key = (k.cn, tuple(k.cs[:10]), k.point)
        classes[key] = classes.get(key, 0) + k.count
    if len(classes) == 1:
        (cn, cs, point), = classes
        for net, (p, c, sequence, symbol) in NETS.items():
            if p == period and c == cn and sequence == cs and symbol == point:
                return net
        return ''
    g = 0
    for n in classes.values():
        g = _gcd(g, n)
    found = sorted((n // g, *key) for key, n in classes.items())
    for net, (p, entries) in NETS2.items():
        if p == period and found == sorted(entries):
            return net
    return ''


def topology(crystal, factor=None, hetero=False, skip=('H',), simplify=True, shells=SHELLS, nodes='atoms',
             chosen=()):
    import numpy as np

    from modules.compass.chemistry import crystal as cr

    if factor is None:
        from azimuth import defaults

        factor = defaults.get('bond_factor')
    atoms = cr.unit_cell(crystal)
    if not atoms:
        raise ValueError(tr('В ячейке нет атомов.'))
    if len(atoms) > MAX_NODES:
        raise ValueError(tr('В ячейке больше {} атомов — сетка слишком велика.').format(MAX_NODES))
    skip = {s.strip().capitalize() for s in skip if s and s.strip()}
    rows = np.array(crystal.cell.vectors(), dtype=float)
    graph = _bonds(atoms, rows, factor, hetero)
    for k in [k for k in graph if atoms[k][0] in skip or atoms[k][0] == 'X']:
        _drop(graph, k)
    periods = {}
    for members in _parts(graph):
        p = _period(graph, members)
        if p == 0:
            for k in members:
                graph.pop(k, None)
        else:
            periods[members[0]] = p
    if not graph:
        raise ValueError(tr('Каркаса нет: атомы не связаны в бесконечную сетку (молекулярный кристалл). Попробуйте '
                            '«только связи между разными элементами» или другой множитель связей.'))
    names = {k: (atoms[k][0], atoms[k][4]) for k in graph}
    made = {}
    if nodes == 'chosen':  # the groups the user chose (each place of a fragment, crystal_fragments) — one node each
        taken = set()
        groups = []
        for group in chosen:
            members = sorted({k for k in group if k in graph})
            if len(members) >= 2 and not taken & set(members):  # two places sharing atoms: the first one
                groups.append(members)
                taken |= set(members)
        if not groups:
            raise ValueError(tr('Выделите на модели связанные атомы узла (два и больше) — например, кластер металла.'))
        made.update(contract(graph, groups))
        if not made:
            raise ValueError(tr('Выделенная группа продолжается в соседней ячейке — это цепь или слой, не узел.'))
    if nodes in ('ligands', 'clusters', 'chosen'):
        light = {k for k in graph if atoms[k][0] in NONMETALS and k not in made}  # a chosen node stays one
        parts = _components(graph, light)
        organic = [m for m in parts if any(atoms[k][0] == 'C' for k in m)]
        made.update(contract(graph, organic))
        if nodes == 'clusters':
            inorganic = {k for k in graph if k not in made and atoms[k][0] not in NONMETALS}
            inorganic |= {k for m in parts if not any(atoms[x][0] == 'C' for x in m) for k in m}
            made.update(contract(graph, _components(graph, inorganic)))
        for node, (members, _shift) in made.items():
            names[node] = (formula([atoms[k][0] for k in members]), atoms[node][4])
    elif nodes != 'atoms':
        raise ValueError(nodes)
    before = len(graph)
    removed = _simplify(graph) if simplify else 0
    if not graph:
        raise ValueError(tr('После упрощения от сетки ничего не осталось: это цепочки без узлов ветвления.'))
    parts = _parts(graph)
    period = max(_period(graph, members) for members in parts)
    groups = {}
    for k in sorted(graph):
        cs = coordination_sequence(graph, k, shells)
        groups.setdefault((names[k][0], cs), []).append(k)
    kinds = []
    for (symbol, cs), members in groups.items():
        point = point_symbol(graph, members[0])
        kinds.append(Kind(names[members[0]][1], symbol, len(members), len(graph[members[0]]), cs, 1 + sum(cs), point))
    kinds.sort(key=lambda k: (-k.count, k.label))
    edges = sum(len(b) for b in graph.values()) // 2
    assert before - removed == len(graph)
    where = {}
    for k in graph:
        if k in made:
            members, shift = made[k]
            where[k] = tuple(sum(atoms[m][1 + a] + shift[m][a] for m in members) / len(members) for a in range(3))
        else:
            where[k] = tuple(atoms[k][1:4])
    links = sorted({(i, j, s) if (i, s) < (j, _sub((0, 0, 0), s)) else (j, i, _sub((0, 0, 0), s))
                    for i, bonds in graph.items() for j, s in bonds})
    return Topology(tuple(kinds), period, len(parts), name(period, kinds), removed, edges, len(made),
                    tuple(sorted(where.items())), tuple(links))


def model_lines(found, rows, low, high, margin=0.05):
    """The net over the model: (points [(x, y, z)], segments [((x, y, z), (x, y, z))]) — every copy of a node in the
    fractional box low…high (± margin) and every edge with both ends in it."""
    import numpy as np
    from math import ceil, floor

    rows = np.asarray(rows, dtype=float)
    lo = np.array(low, dtype=float) - margin
    hi = np.array(high, dtype=float) + margin
    where = dict(found.nodes)
    inside = lambda f: bool(np.all(f >= lo - 1e-9) and np.all(f <= hi + 1e-9))  # noqa: E731
    cells = [range(int(floor(lo[a])) - 1, int(ceil(hi[a])) + 1) for a in range(3)]
    points, segments = [], []
    for t in ((i, j, k) for i in cells[0] for j in cells[1] for k in cells[2]):
        for node, f in where.items():
            g = np.array(f) + t
            if inside(g):
                points.append(tuple(g @ rows))
        for i, j, s in found.links:
            a = np.array(where[i]) + t
            b = np.array(where[j]) + t + np.array(s)
            if inside(a) and inside(b):
                segments.append((tuple(a @ rows), tuple(b @ rows)))
    return points, segments
