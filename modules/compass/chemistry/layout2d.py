"""The flat drawing of a structure — a skeletal formula: the places of the atoms on the plane, as a two-dimensional
editor draws them (ChemDraw, MarvinSketch).

§1 THEORY
    A structural formula is a graph drawn with every bond of one length (1.45 Å here, the bond of ChemDraw) and the
    angles of the usual drawing: 120° along a chain (the zig-zag of a hydrocarbon), the regular polygon of a ring, 180°
    at a triple bond and at the two bonds of an allene or of a carbon dioxide. A drawing is good when no two atoms
    sit on one another and the bonds do not cross; it does not show the three-dimensional shape — the wedge and the
    dash of a stereocentre do, and E/Z shows in the drawing itself.
§2 ALGORITHM
    The rings first: the smallest rings (the smallest set of smallest rings, by a breadth-first search from each bond
    of the ring) are laid out one after another, in the order of how many atoms they share with those already placed —
    a ring with no atom placed yet becomes a regular polygon, a ring sharing a bond is reflected over that bond
    (fused), a ring sharing one atom is turned to the free side (spiro). Then the chains: each atom not yet placed is
    put at the bond length from its placed neighbour, at the direction that halves the largest free angle between the
    bonds already at that neighbour, so a chain zig-zags (±120° from the bond that came in) and a branch goes to the
    free side; 180° at an atom with two bonds of which one is triple (or two double: allene). Crossings are then
    looked for: a branch whose bond crosses another is turned to its other choice (the mirror of the halved angle),
    the better of the two kept (fewer crossings, no atoms nearer than a third of the bond). The drawing is centred and
    its y goes up.
§4 SPECIFICATION
    layout(molecule, length=1.45) -> ((x, y) per atom of the molecule, [the atoms laid out]) — the hydrogens of a
    carbon are left out of the drawing (skeletal), every other atom is placed; rings(graph) -> [[atoms of a ring]];
    flat(molecule, length=1.45) -> Molecule (z = 0, the hydrogens of carbons dropped) — what «Сделать плоским»
    gives and what the editor opens; crossings(points, bonds) -> the number of pairs of bonds that cross.
§7 TESTS tests/compass/test_layout2d.py — benzene a hexagon; naphthalene fused; the zig-zag of octane; cholesterol
    and caffeine without crossings and without atoms on one another.
"""

from dataclasses import replace
from math import atan2, cos, pi, sin

from azimuth.i18n import tr

LENGTH = 1.45
CLOSE = 0.6  # of the bond length: nearer than this two atoms are «on one another»
MAX_ATOMS = 2000


class Graph:
    def __init__(self, molecule, skeletal=True):
        from modules.compass.chemistry.editing import perceived_orders

        bonds = perceived_orders(molecule)
        self.s = [a.symbol for a in molecule.atoms]
        self.order = {}
        self.near = [[] for _ in self.s]
        for i, j, o in bonds:
            if i == j:
                continue
            self.order[(min(i, j), max(i, j))] = float(o)
            self.near[i].append(j)
            self.near[j].append(i)
        # a skeletal drawing: the H on a carbon are not drawn (they are counted in its label)
        self.drawn = [k for k in range(len(self.s))
                      if not (skeletal and self.s[k] == 'H' and any(self.s[j] == 'C' for j in self.near[k]))]
        self.shown = set(self.drawn)
        self.links = [(i, j) for (i, j) in self.order if i in self.shown and j in self.shown]

    def bond(self, i, j):
        return self.order.get((min(i, j), max(i, j)), 0.0)

    def neighbours(self, k):
        return [j for j in self.near[k] if j in self.shown]


def rings(graph):
    """The smallest rings: for every bond, the shortest way round it; the same set of atoms kept once."""
    found, seen = [], set()
    for i, j in graph.links:
        way = _shortest(graph, i, j)
        if way is None:
            continue
        key = frozenset(way)
        if key not in seen:
            seen.add(key)
            found.append(way)
    small = sorted(found, key=len)
    out, covered = [], set()
    for ring in small:
        edges = {frozenset((ring[k], ring[(k + 1) % len(ring)])) for k in range(len(ring))}
        if not edges <= covered:
            out.append(ring)
            covered |= edges
    return out


def _shortest(graph, i, j):
    """The shortest way from j to i without the bond (i, j) — the smallest ring through it, in ring order."""
    parent = {j: None}
    level = [j]
    while level:
        following = []
        for x in level:
            for y in graph.neighbours(x):
                if (x, y) in ((i, j), (j, i)):
                    continue
                if y == i:
                    way, at = [i], x
                    while at is not None:
                        way.append(at)
                        at = parent[at]
                    return way
                if y not in parent:
                    parent[y] = x
                    following.append(y)
        level = following
    return None


def _polygon(n, centre=(0.0, 0.0), start=None, length=LENGTH):
    """The places of a regular n-gon of the side length, its first vertex at the angle start."""
    radius = length / (2 * sin(pi / n))
    start = -pi / 2 if start is None else start
    return [(centre[0] + radius * cos(start + 2 * pi * k / n), centre[1] + radius * sin(start + 2 * pi * k / n))
            for k in range(n)]


def _turn(point, centre, angle):
    dx, dy = point[0] - centre[0], point[1] - centre[1]
    return (centre[0] + dx * cos(angle) - dy * sin(angle), centre[1] + dx * sin(angle) + dy * cos(angle))


def _mirror(point, a, b):
    """The point reflected over the line a–b."""
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    length = dx * dx + dy * dy
    if length < 1e-12:
        return point
    t = ((point[0] - ax) * dx + (point[1] - ay) * dy) / length
    fx, fy = ax + t * dx, ay + t * dy
    return (2 * fx - point[0], 2 * fy - point[1])


def _place_ring(ring, places, length):
    """The places of the atoms of ring, given those already in places: a regular polygon (nothing placed), fused over
    a shared bond (two neighbours placed) or turned about one atom (spiro). A ring sharing three atoms or two atoms
    that are not neighbours (a bridge, as in adamantane) is left to the chains: a polygon would stretch its bonds."""
    known = [k for k in ring if k in places]
    n = len(ring)
    if not known:
        return dict(zip(ring, _polygon(n, length=length)))
    pairs = [(ring[k], ring[(k + 1) % n]) for k in range(n)]
    if len(known) > 2:
        return {}
    if len(known) == 2:
        a, b = known
        if not any({a, b} == set(pair) for pair in pairs):
            return {}  # a bridge, not a fused bond
        for pair in pairs:
            if {a, b} == set(pair):
                a, b = pair
                break
        pa, pb = places[a], places[b]
        if abs(_far(pa, pb) - length) > 0.2 * length:
            return {}  # the shared bond is not of the drawing's length: the chains do it
        middle = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        angle = atan2(pb[1] - pa[1], pb[0] - pa[0])
        apart = length / (2 * sin(pi / n)) * cos(pi / n)  # the apothem
        best = None
        for side in (1, -1):
            centre = (middle[0] + side * apart * cos(angle + pi / 2), middle[1] + side * apart * sin(angle + pi / 2))
            k = ring.index(a)  # the ring in its order from a to b
            order = (ring[k:] + ring[:k]) if ring[(k + 1) % n] == b else [ring[(k - t) % n] for t in range(n)]
            step = next(s * 2 * pi / n for s in (1, -1)  # the turn that puts a onto b about this centre
                        if _far(_turn(pa, centre, s * 2 * pi / n), pb) < 0.1 * length)
            trial = {k: _turn(pa, centre, step * t) for t, k in enumerate(order)}
            crowd = sum(1 for k, q in trial.items() if k not in places
                        for j, r in places.items() if j not in ring and _far(q, r) < CLOSE * length)
            if best is None or crowd < best[0]:
                best = (crowd, trial)
            if crowd == 0:
                break
        return {k: q for k, q in best[1].items() if k not in places}
    a = known[0]  # spiro, or a ring hanging on a chain: its free side looks away from the bonds already there
    pa = places[a]
    taken = [atan2(places[j][1] - pa[1], places[j][0] - pa[0]) for j in places if j != a
             and _far(places[j], pa) < 1.3 * length]
    away = _free_direction(taken)
    radius = length / (2 * sin(pi / n))
    centre = (pa[0] + radius * cos(away), pa[1] + radius * sin(away))
    order = ring[ring.index(a):] + ring[:ring.index(a)]
    return {k: _turn(pa, centre, 2 * pi * t / n) for t, k in enumerate(order) if k != a}



def _far(p, q):
    return ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5


def _free_direction(taken, prefer=None):
    """The direction halving the largest gap between the directions taken (none: prefer or 0)."""
    if not taken:
        return 0.0 if prefer is None else prefer
    angles = sorted(a % (2 * pi) for a in taken)
    if len(angles) == 1:
        return angles[0] + pi
    gaps = [(angles[(k + 1) % len(angles)] - angles[k]) % (2 * pi) for k in range(len(angles))]
    k = max(range(len(gaps)), key=lambda i: gaps[i])
    return angles[k] + gaps[k] / 2


def crossings(points, bonds):
    """How many pairs of bonds cross (they share no atom and their segments meet)."""
    def side(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    count = 0
    for k, (i, j) in enumerate(bonds):
        for a, b in bonds[k + 1:]:
            if len({i, j, a, b}) < 4:
                continue
            p, q, r, s = points[i], points[j], points[a], points[b]
            if (side(p, q, r) * side(p, q, s) < 0) and (side(r, s, p) * side(r, s, q) < 0):
                count += 1
    return count


def layout(molecule, length=LENGTH, skeletal=True):
    """((x, y) of each atom drawn, the atoms drawn) — §2."""
    if len(molecule.atoms) > MAX_ATOMS:
        raise ValueError(tr('Структура больше {} атомов — плоский рисунок не строится.').format(MAX_ATOMS))
    g = Graph(molecule, skeletal)
    if not g.drawn:
        raise ValueError(tr('Рисовать нечего: в структуре нет атомов.'))
    places = {}
    in_ring = {}
    for ring in rings(g):
        for a in ring:
            in_ring.setdefault(a, []).append(ring)
    for part in _parts(g):
        _place_part(g, part, places, length, in_ring)
    _straighten(g, places, length)
    xs = [places[k][0] for k in g.drawn]
    ys = [places[k][1] for k in g.drawn]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return {k: (places[k][0] - cx, places[k][1] - cy) for k in g.drawn}, list(g.drawn)


def _parts(g):
    """The connected parts of the drawing, each as a list of atoms."""
    seen, out = set(), []
    for start in g.drawn:
        if start in seen:
            continue
        part, stack = [], [start]
        seen.add(start)
        while stack:
            x = stack.pop()
            part.append(x)
            for y in g.neighbours(x):
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        out.append(part)
    return out


def _place_part(g, part, places, length, in_ring):
    """One connected part: a ring laid out whenever one of its atoms is placed, the rest by the chain rule; moved
    aside from the parts already drawn."""
    here = {}
    members = set(part)
    left, seen = [], set()
    for a in part:
        for ring in in_ring.get(a, []):
            key = frozenset(ring)
            if key not in seen and set(ring) <= members:
                seen.add(key)
                left.append(ring)
    left.sort(key=len)

    def rings_touching():
        """Every ring with an atom already placed, the most shared first; a bridge is left to the chains."""
        again = True
        while again:
            again = False
            left.sort(key=lambda r: -sum(1 for a in r if a in here))
            for ring in list(left):
                if not any(a in here for a in ring):
                    break
                found = _place_ring(ring, here, length)
                left.remove(ring)
                if found:
                    here.update(found)
                    again = True

    if left and not here:
        here.update(_place_ring(left.pop(0), here, length))
    if not here:
        here[part[0]] = (0.0, 0.0)
    rings_touching()
    turn = {}  # the side of the last turn of a chain, per atom
    stack = list(here)
    while stack:
        x = stack.pop(0)
        waiting = [y for y in g.neighbours(x) if y not in here]
        if len(waiting) > 1:  # 0.345.0: the chain goes on through the largest branch — it gets the zig-zag turn
            sizes = {y: _branch(g, y, x) for y in waiting}
            waiting.sort(key=lambda y: -(len(here) + len(g.drawn) if sizes[y] is None else len(sizes[y])))
        for y in waiting:
            if y in here:
                continue
            taken = [atan2(here[j][1] - here[x][1], here[j][0] - here[x][0]) for j in g.neighbours(x) if j in here]
            straight = len(g.neighbours(x)) == 2 and (
                any(g.bond(x, j) > 2.5 for j in g.neighbours(x))
                or sum(1 for j in g.neighbours(x) if g.bond(x, j) > 1.5) == 2)
            if straight and taken:
                angle = taken[0] + pi  # a triple bond or an allene: the three atoms in a line
            elif len(taken) == 1:  # a chain: ±120° from the bond that came in, the side alternating — a zig-zag
                turn[y] = -turn.get(x, -1)
                angle = taken[0] + (2 * pi / 3 if turn[y] > 0 else 4 * pi / 3)
            else:
                angle = _free_direction(taken, prefer=pi / 6)
            here[y] = (here[x][0] + length * cos(angle), here[x][1] + length * sin(angle))
            if _crowded(here, y, length):  # the other side of the halved angle
                other = _mirror(here[y], here[x], (here[x][0] + cos(angle + pi / 2), here[x][1] + sin(angle + pi / 2)))
                if not _crowded({**here, y: other}, y, length):
                    here[y] = other
            stack.append(y)
            rings_touching()
            stack += [k for k in here if k not in stack and any(j not in here for j in g.neighbours(k))]
    if places:
        shift = max(p[0] for p in places.values()) + 2 * length - min(p[0] for p in here.values())
        here = {k: (p[0] + shift, p[1]) for k, p in here.items()}
    places.update(here)


def _crowded(places, k, length):
    p = places[k]
    return any(_far(p, q) < CLOSE * length for j, q in places.items() if j != k)


def _straighten(g, places, length):
    """The bonds that cross: the branch at fault turned to its other side when that helps."""
    bonds = g.links
    if crossings(places, bonds) == 0:
        return
    for _ in range(3):
        best = crossings(places, bonds)
        for i, j in bonds:
            for a, b in ((i, j), (j, i)):
                neighbours = [x for x in g.neighbours(b) if x != a]
                if len(neighbours) != 1:
                    continue
                branch = _branch(g, neighbours[0], b)  # 0.345.0: the whole branch, not its first atom alone
                if branch is None or a in branch or 2 * len(branch) > len(places):
                    continue
                moved = dict(places)
                for k in branch:
                    moved[k] = _mirror(places[k], places[a], places[b])
                if any(_crowded(moved, k, length) for k in branch):
                    continue
                count = crossings(moved, bonds)
                if count < best:
                    places.update(moved)
                    best = count
        if best == 0:
            return


def _branch(g, start, cut):
    """The atoms reached from start without passing the atom cut; None when the way back to cut is found (a ring)."""
    seen, stack = {start}, [start]
    while stack:
        x = stack.pop()
        for y in g.neighbours(x):
            if y == cut:
                if x != start:
                    return None
                continue
            if y not in seen:
                seen.add(y)
                stack.append(y)
    return seen


def flat(molecule, length=LENGTH, skeletal=True):
    """The structure as its flat drawing (z = 0; the H of carbons dropped when skeletal)."""
    from azimuth.core import Molecule

    places, drawn = layout(molecule, length, skeletal)
    atoms = tuple(replace(molecule.atoms[k], x=places[k][0], y=places[k][1], z=0.0) for k in drawn)
    index = {k: n for n, k in enumerate(drawn)}
    bonds = tuple((index[i], index[j], o) for (i, j), o in sorted(Graph(molecule, skeletal).order.items())
                  if i in index and j in index)
    named = tuple(molecule.residues[k] for k in drawn) if molecule.residues else None
    return Molecule(molecule.title, atoms, bonds, named)
