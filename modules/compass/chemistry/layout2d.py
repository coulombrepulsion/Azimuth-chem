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
    A bridged ring system (0.347.0: two rings sharing three atoms or more — norbornane, adamantane, camphor,
    quinuclidine — or a cage the fused polygons cannot lie flat, as cubane) has no drawing of equal bonds and angles:
    ChemDraw draws it in perspective. Here its own 3D shape is projected on the plane that crowds it least (bridged,
    projected: 240 directions, a cost of crossings, of atoms nearer than 0.6 of a bond, of short and uneven bonds),
    with its substituents, and the rest of the molecule grows from it; joined to a part drawn already, it is turned
    onto the atoms they share (_fit).
§4 SPECIFICATION
    layout(molecule, length=1.45) -> ((x, y) per atom of the molecule, [the atoms laid out]) — the hydrogens of a
    carbon are left out of the drawing (skeletal), every other atom is placed; rings(graph) -> [[atoms of a ring]];
    flat(molecule, length=1.45) -> Molecule (z = 0, the hydrogens of carbons dropped) — what «Сделать плоским»
    gives and what the editor opens; crossings(points, bonds) -> the number of pairs of bonds that cross;
    bridged(rings, graph=None) -> [set of atoms of a bridged system]; projected(graph, atoms, length) -> {atom: (x, y)}.
§7 TESTS tests/compass/test_layout2d.py — benzene a hexagon; naphthalene fused; the zig-zag of octane; cholesterol
    and caffeine without crossings and without atoms on one another; norbornane, adamantane, bicyclooctane,
    quinuclidine, cubane, camphor, tropine in perspective; fused and spiro systems not taken for bridged.
"""

from dataclasses import replace
from math import atan2, cos, pi, sin

from azimuth.i18n import tr

LENGTH = 1.45
CLOSE = 0.6  # of the bond length: nearer than this two atoms are «on one another»
MAX_ATOMS = 2000
DIRECTIONS = 240  # the directions tried for the projection of a bridged system


class Graph:
    def __init__(self, molecule, skeletal=True):
        from modules.compass.chemistry.editing import perceived_orders

        bonds = perceived_orders(molecule)
        self.s = [a.symbol for a in molecule.atoms]
        self.xyz = [(a.x, a.y, a.z) for a in molecule.atoms]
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



def bridged(ring_list, g=None, length=LENGTH):
    """The ring systems with no flat drawing of regular polygons (0.347.0): the rings joined by shared atoms into
    systems, and of them those where two rings share three atoms or more, or two atoms not bonded in either
    (norbornane, adamantane, camphor, quinuclidine), or — given the graph — whose fused drawing (_place_ring ring after
    ring) stretches a bond by more than a fifth or puts two atoms on one another (cubane) — [set of atoms], the
    largest first. Naphthalene, steroids, spiro systems are drawn as before."""
    systems = []
    for ring in ring_list:
        joined = [s for s in systems if s[0] & set(ring)]
        merged = (set(ring), [ring])
        for s in joined:
            systems.remove(s)
            merged = (merged[0] | s[0], merged[1] + s[1])
        systems.append(merged)
    out = []
    for atoms, members in systems:
        if len(members) < 2:
            continue
        shared_badly = any(
            len(set(a) & set(b)) >= 3 or (len(set(a) & set(b)) == 2 and not any(
                {a[t], a[(t + 1) % len(a)]} == set(a) & set(b) for t in range(len(a))))
            for k, a in enumerate(members) for b in members[k + 1:])
        if shared_badly or (g is not None and not _fused_well(g, atoms, members, length)):
            out.append(atoms)
    return sorted(out, key=len, reverse=True)


def _fused_well(g, atoms, members, length):
    """Whether the rings of a system lie flat as fused polygons (a trial on a drawing of their own)."""
    here, left = {}, sorted(members, key=len)
    here.update(_place_ring(left.pop(0), here, length))
    again = True
    while again and left:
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
    if any(abs(_far(here[i], here[j]) - length) > 0.2 * length for i, j in g.links if i in here and j in here):
        return False
    ordered = sorted(here)  # atoms the polygons leave out (the middle of pyrene) the chains put in, as before
    return all(_far(here[a], here[b]) >= CLOSE * length for k, a in enumerate(ordered) for b in ordered[k + 1:])


def projected(g, atoms, length, directions=DIRECTIONS):
    """The atoms of a bridged system on the plane (0.347.0): their own 3D places projected along the direction (of
    a Fibonacci set over the half sphere) with the least cost: half a point per crossing, the shortfall of the
    narrowest gap between atoms not bonded and of the shortest bond below 0.6 of a bond (×6, ×4), the spread of the
    bond lengths (×2); scaled to the mean bond. The atoms bonded to the system (its substituents) go with it, each at
    a bond's length along its own projected direction. A bridged system has no flat drawing with equal bonds and
    angles — ChemDraw draws it in perspective, as this does."""
    from math import sqrt

    inside = set(atoms)
    outer = {}  # a substituent -> the atom of the system it hangs on
    for a in sorted(inside):
        for b in g.neighbours(a):
            if b not in inside and b not in outer:
                outer[b] = a
    atoms = sorted(inside)
    links = [(i, j) for i, j in g.links if i in inside and j in inside]
    extra = [(a, centre) for a, centre in outer.items()]
    bonded = {(min(i, j), max(i, j)) for i, j in links + extra}
    best = None
    for k in range(directions):
        z = 1 - (k + 0.5) / directions  # the half sphere z > 0: a direction and its opposite give mirror images
        r = sqrt(max(0.0, 1 - z * z))
        phi = k * pi * (3 - sqrt(5))
        n = (r * cos(phi), r * sin(phi), z)
        u = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
        dot = sum(a * b for a, b in zip(u, n))
        u = tuple(a - dot * b for a, b in zip(u, n))
        size = sqrt(sum(a * a for a in u))
        u = tuple(a / size for a in u)
        v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
        flat = {a: (sum(p * q for p, q in zip(g.xyz[a], u)), sum(p * q for p, q in zip(g.xyz[a], v)))
                for a in atoms + list(outer)}
        bonds = [_far(flat[i], flat[j]) for i, j in links]
        mean = sum(bonds) / len(bonds) if bonds else 0.0
        if mean < 1e-6:
            continue
        flat = {a: (p[0] * length / mean, p[1] * length / mean) for a, p in flat.items()}
        spread = sqrt(sum((b * length / mean - length) ** 2 for b in bonds) / len(bonds)) / length
        gap = min((_far(flat[a], flat[b]) for t, a in enumerate(atoms) for b in atoms[t + 1:]
                   if (a, b) not in bonded), default=length) / length
        short = min(bonds) / mean if bonds else 1.0
        for a, centre in outer.items():  # a substituent at a bond's length along its projected direction
            dx, dy = flat[a][0] - flat[centre][0], flat[a][1] - flat[centre][1]
            size = sqrt(dx * dx + dy * dy) or 1.0
            flat[a] = (flat[centre][0] + dx / size * length, flat[centre][1] + dy / size * length)
        gap = min(gap, min((_far(flat[a], flat[b]) for a in outer for b in flat
                            if b != a and (min(a, b), max(a, b)) not in bonded), default=length) / length)
        # a crossing is allowed when it buys room (adamantane, cubane are drawn with one); atoms nearer than 0.6 of
        # a bond and bonds shorter than that are what makes a drawing unreadable
        score = (0.5 * crossings(flat, links + extra) + 6 * max(0.0, 0.6 - gap) + 2 * spread
                 + 4 * max(0.0, 0.6 - short),)
        if best is None or score < best[0]:
            best = (score, flat)
    return best[1] if best else {}


def _fit(flat, anchors, here, g):
    """The projected system moved onto its atoms (or substituents) already drawn (anchors): one atom — put on its place,
    turned so that the system looks away from the bonds already there; two or more — the best turn (mirrored or not)
    over them."""
    from math import atan2 as angle_of

    if not anchors:
        return flat
    if len(anchors) == 1:
        a = anchors[0]
        taken = [angle_of(here[j][1] - here[a][1], here[j][0] - here[a][0]) for j in g.neighbours(a) if j in here]
        away = _free_direction(taken)
        cx = sum(p[0] for p in flat.values()) / len(flat) - flat[a][0]
        cy = sum(p[1] for p in flat.values()) / len(flat) - flat[a][1]
        turn = away - angle_of(cy, cx)
        return {k: (here[a][0] + (p[0] - flat[a][0]) * cos(turn) - (p[1] - flat[a][1]) * sin(turn),
                    here[a][1] + (p[0] - flat[a][0]) * sin(turn) + (p[1] - flat[a][1]) * cos(turn))
                for k, p in flat.items()}
    best = None
    for mirror in (1, -1):
        src = {k: (p[0], mirror * p[1]) for k, p in flat.items()}
        sx = sum(src[a][0] for a in anchors) / len(anchors)
        sy = sum(src[a][1] for a in anchors) / len(anchors)
        tx = sum(here[a][0] for a in anchors) / len(anchors)
        ty = sum(here[a][1] for a in anchors) / len(anchors)
        num = sum((src[a][0] - sx) * (here[a][1] - ty) - (src[a][1] - sy) * (here[a][0] - tx) for a in anchors)
        den = sum((src[a][0] - sx) * (here[a][0] - tx) + (src[a][1] - sy) * (here[a][1] - ty) for a in anchors)
        turn = angle_of(num, den)
        moved = {k: (tx + (p[0] - sx) * cos(turn) - (p[1] - sy) * sin(turn),
                     ty + (p[0] - sx) * sin(turn) + (p[1] - sy) * cos(turn)) for k, p in src.items()}
        miss = sum(_far(moved[a], here[a]) for a in anchors)
        if best is None or miss < best[0]:
            best = (miss, moved)
    return best[1]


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
    found = rings(g)
    for ring in found:
        for a in ring:
            in_ring.setdefault(a, []).append(ring)
    systems = bridged(found, g, length)
    for part in _parts(g):
        _place_part(g, part, places, length, in_ring, systems)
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


def _place_part(g, part, places, length, in_ring, systems=()):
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

    mine = [s for s in systems if s <= members]

    def place_system(system):
        """A bridged system at once, by projection (0.347.0); its rings are then all placed."""
        flat = projected(g, system, length)
        if not flat:
            return False
        anchors = [a for a in flat if a in here]  # its atoms or its substituents drawn already
        flat = _fit(flat, anchors, here, g)
        for a, p in flat.items():
            if a not in here:
                here[a] = p
        mine.remove(system)
        for ring in list(left):
            if all(a in here for a in ring):
                left.remove(ring)
        return True

    def rings_touching():
        """Every ring with an atom already placed, the most shared first; a bridged system by its projection."""
        again = True
        while again:
            again = False
            for system in list(mine):
                if any(a in here for a in system) and place_system(system):
                    again = True
            left.sort(key=lambda r: -sum(1 for a in r if a in here))
            for ring in list(left):
                if not any(a in here for a in ring):
                    break
                found = _place_ring(ring, here, length)
                left.remove(ring)
                if found:
                    here.update(found)
                    again = True

    if mine and not here:  # 0.347.0: a bridged system starts the drawing — the rest grows from it
        place_system(mine[0])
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
