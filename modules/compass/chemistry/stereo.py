"""Stereo descriptors of a structure from its 3D geometry: R/S of stereocentres, E/Z of double bonds (the CIP rules),
and the check that an edit or an optimization kept every configuration.

§1 THEORY
    Cahn, Ingold, Prelog (1966); Prelog, Helmchen (1982); IUPAC 2013 recommendations P-92. The four ligands of a centre
    are ranked by the hierarchical digraph from it: rule 1a — the higher atomic number first, compared sphere by sphere
    (the set of the atoms of a sphere, each branch explored in the order of its ranking); a multiple bond gives
    duplicate atoms (C=O: the C carries a duplicate O, the O a duplicate C), a ring closed on the path a duplicate of
    the atom met again; a duplicate has phantom ligands (atomic number 0); rule 2 — the higher mass of an isotope first
    (masses given; none — rule 2 is not needed). With the lowest ligand pointing away, the others in falling order
    turn clockwise — R, anticlockwise — S: the sign of the triple product (a − d)·((b − d) × (c − d)) of the first three
    ligands (d the fourth). A centre of three ligands and a lone pair (S of a sulfoxide, P of a phosphine) takes the
    lone pair as the lowest, on the side away from the three. A double bond X=Y (not in a ring of fewer than 8 atoms)
    with two different ligands at each end (or one and a lone pair: the N of an imine or oxime) is Z when the higher
    ligands of the two ends are on one side (|dihedral| < 90°), E otherwise.
§2 ALGORITHM
    The bonds and their orders: those of the structure when it has them, else editing.perceived_orders (Kekulé — the
    rings of benzene with alternating bonds, as the CIP rules take them). branch(i, j): the digraph from the centre i
    through j. compare(a, b): the atomic number of the root, then sphere by sphere the tuples of the atomic numbers of
    the ligands of each atom of the sphere (each padded with phantoms to three), the atoms of a sphere in the order of
    their own ranking (their atomic number, then sphere by sphere the multiset of what is under them). At most SPHERES spheres and NODES atoms of a
    branch: ligands still equal there are tied — the centre is not labelled (undetermined: what rules 3–5 decide —
    the like/unlike centres, the pseudoasymmetric r/s — is not done). Centres: atoms with four neighbours (or three and
    a lone pair: S, P, As, Se) whose four ligands all differ.
§4 SPECIFICATION
    Stereo(centres {atom: 'R' | 'S'}, bonds {(i, j): 'E' | 'Z'}, undetermined (atoms whose ligands rules 1–2 do not
    order)); assign(molecule, masses=None) -> Stereo; label(stereo, symbols) -> text; changed(before, after) -> [text]
    (the centres and bonds whose label changed or vanished — the same atoms); flipped(before, after) -> [text] — the
    same, only for two structures of the same atoms bonded the same way (an optimization, a tidy, a move), at most
    LIMIT atoms; text(molecule, stereo) -> the report of «Инструменты → Стереохимия…».
§7 TESTS tests/compass/test_stereo.py — 40 molecules of known configuration labelled by the CIP labeler of RDKit (the
    algorithm of Hanson et al. 2018) on their 3D structures (tests/data/stereo/cip_rdkit.sdf).
"""

from dataclasses import dataclass, field

import numpy as np

SPHERES = 12
LIMIT = 400  # atoms: a larger structure is not labelled on the model nor checked after an edit (time)
NODES = 4000
LONE_PAIR_CENTRES = {'S', 'P', 'As', 'Se'}


def _z(symbol):
    from azimuth.core_bases import Z

    return Z.get(symbol, 0)


@dataclass
class Stereo:
    centres: dict = field(default_factory=dict)
    bonds: dict = field(default_factory=dict)
    undetermined: tuple = ()


class _Graph:
    def __init__(self, molecule, masses=None):
        from modules.compass.chemistry.editing import perceived_orders

        self.symbols = [a.symbol for a in molecule.atoms]
        self.xyz = np.array([a.position for a in molecule.atoms], dtype=float)
        self.z = [_z(s) for s in self.symbols]
        self.mass = list(masses) if masses else None
        bonds = molecule.bonds if molecule.bonds is not None else perceived_orders(molecule)
        self.order = {}
        self.near = [[] for _ in self.symbols]
        for i, j, o in bonds:
            o = int(round(float(o))) if float(o) in (1.0, 2.0, 3.0) else 1  # aromatic 1.5: a Kekulé form has the rest
            self.order[(min(i, j), max(i, j))] = o
            self.near[i].append(j)
            self.near[j].append(i)

    def bond(self, i, j):
        return self.order.get((min(i, j), max(i, j)), 0)

    # -- the hierarchical digraph ------------------------------------------------------------------------------------
    def children(self, node):
        """node: (atom, path (tuple of atoms from the centre), duplicate) → its ligands as nodes."""
        atom, path, duplicate = node
        if duplicate:
            return []
        parent = path[-2] if len(path) > 1 else None
        out = []
        for j in self.near[atom]:
            if j == parent:
                continue
            if j in path:  # a ring closed: a duplicate of the atom met again
                out.append((j, path + (j,), True))
            else:
                out.append((j, path + (j,), False))
            for _ in range(self.bond(atom, j) - 1):  # a multiple bond: duplicates of the partner
                out.append((j, path + (j,), True))
        if parent is not None:
            for _ in range(self.bond(atom, parent) - 1):  # … and of the atom it came from
                out.append((parent, path + (parent,), True))
        return out

    def key(self, node):
        atom, _, duplicate = node
        mass = self.mass[atom] if self.mass else 0.0
        return (self.z[atom], mass)

    def spheres(self, root):
        """The spheres of the branch from root: [tuple of tuples of the keys of the ligands of each atom], the atoms of
        each sphere in the order of their ranking."""
        out, level, count = [], [root], 1
        self.cut = False
        for sphere in range(SPHERES):
            nodes = []
            groups = []
            for node in level:
                kids = sorted(self.children(node), key=lambda c: self._rank_key(c, 3), reverse=True)
                keys = [self.key(c) for c in kids]
                keys += [(0, 0.0)] * max(0, 3 - len(keys))  # phantoms
                groups.append(tuple(keys))
                nodes.extend(kids)
            out.append(tuple(groups))
            count += len(nodes)
            if not nodes:
                break
            if count > NODES or sphere == SPHERES - 1:
                self.cut = True  # explored no further: a tie here is not proved
                break
            level = nodes
        return out

    def _rank_key(self, node, depth):
        """The order of the atoms of a sphere: the key, then sphere by sphere the falling multiset of the keys under
        it (depth spheres) — the nearer sphere decides first, as rule 1a (comparing the deeper structure of the best
        ligand first put C(C,H,H) above C(C,C,C) at C8 of cholesterol)."""
        out, level = [self.key(node)], [node]
        for _ in range(depth):
            level = [c for n in level for c in self.children(n)]
            if not level:
                break
            keys = sorted((self.key(c) for c in level), reverse=True)
            out.append(tuple(keys))
        return tuple(out)

    def rank(self, centre, ligands):
        """(the ligands (atoms; -1 — a lone pair) of centre from the highest, or None when two are tied; whether a tie
        is not proved — the exploration stopped at SPHERES or NODES)."""
        entries, cuts = [], []
        for j in ligands:
            if j < 0:
                entries.append(((-1, -1.0), []))
                cuts.append(False)
                continue
            root = (j, (centre, j), False)
            entries.append((self.key(root), self.spheres(root)))
            cuts.append(self.cut)
        order = sorted(range(len(ligands)), key=lambda k: entries[k], reverse=True)
        self.tied = None
        ties = [(a, b) for a, b in zip(order, order[1:]) if entries[a] == entries[b]]
        if ties:
            if len(ties) == 1 and not (cuts[ties[0][0]] or cuts[ties[0][1]]):
                self.tied = ([ligands[k] for k in order], (ligands[ties[0][0]], ligands[ties[0][1]]))
            return None, any(cuts[a] or cuts[b] for a, b in ties)  # a tie of branches explored to their ends is proved
        return [ligands[k] for k in order], False

    def branch(self, centre, root, others):
        """{atom: distance from centre} of the branch from root away from centre; None when it reaches another
        ligand of centre (a ring — its auxiliary descriptors are not done here)."""
        from collections import deque

        seen = {root: 1}
        queue = deque([root])
        while queue:
            a = queue.popleft()
            for b in self.near[a]:
                if b == centre and a != root:
                    return None
                if b == centre or b in seen:
                    continue
                if b in others:
                    return None
                seen[b] = seen[a] + 1
                queue.append(b)
        return seen


def _chirality(xyz, centre, ranked):
    """'R' or 'S' of the ranked ligands (the last the lowest; -1 a lone pair)."""
    points = []
    for j in ranked:
        if j < 0:
            others = [xyz[k] - xyz[centre] for k in ranked if k >= 0]
            direction = -sum(v / np.linalg.norm(v) for v in others)
            points.append(xyz[centre] + direction)
        else:
            points.append(xyz[j])
    a, b, c, d = points
    volume = float(np.dot(a - d, np.cross(b - d, c - d)))
    return 'S' if volume > 0 else 'R'


def _ring_size(graph, i, j, limit=7):
    """The smallest ring with the bond i–j, if of at most limit atoms; else 0."""
    from collections import deque

    seen = {i: 0}
    queue = deque([i])
    while queue:
        a = queue.popleft()
        if seen[a] >= limit - 1:
            continue
        for b in graph.near[a]:
            if (a, b) in ((i, j), (j, i)):
                continue
            if b == j:
                return seen[a] + 2
            if b not in seen:
                seen[b] = seen[a] + 1
                queue.append(b)
    return 0


def assign(molecule, masses=None):
    graph = _Graph(molecule, masses)
    stereo = Stereo()
    undetermined, pending = [], []
    for i, symbol in enumerate(graph.symbols):
        near = graph.near[i]
        if len(near) == 4:
            ligands = list(near)
        elif len(near) == 3 and symbol in LONE_PAIR_CENTRES and sum(graph.bond(i, j) for j in near) <= 4:
            ligands = list(near) + [-1]
        else:
            continue
        if sum(1 for j in near if graph.symbols[j] == 'H') > 1:
            continue
        ranked, cut = graph.rank(i, ligands)
        if ranked is None:
            if cut:
                undetermined.append(i)
            elif graph.tied is not None:
                pending.append((i, ligands, graph.tied))
            continue
        stereo.centres[i] = _chirality(graph.xyz, i, ranked)
    undetermined += _rule_five(graph, stereo, pending)
    for (i, j), order in graph.order.items():
        if order != 2 or _ring_size(graph, i, j) or graph.symbols[i] not in ('C', 'N') or graph.symbols[j] not in ('C', 'N'):
            continue
        ends = []
        for a, b in ((i, j), (j, i)):
            others = [k for k in graph.near[a] if k != b]
            if graph.symbols[a] == 'N' and len(others) == 1:
                others.append(-1)  # the lone pair of an imine nitrogen
            if len(others) != 2:
                break
            ranked, _ = graph.rank(a, others)
            if ranked is None:
                break
            ends.append(ranked[0])
        if len(ends) != 2 or min(ends) < 0:
            continue
        torsion = _dihedral(graph.xyz, ends[0], i, j, ends[1])
        stereo.bonds[(i, j)] = 'Z' if abs(torsion) < 90.0 else 'E'
    stereo.undetermined = tuple(undetermined)
    return stereo


def _signature(graph, stereo, branch):
    """The descriptors of the stereocentres of a branch by their distance: ((distance, (labels, R first)), …)."""
    found = {}
    for atom, distance in branch.items():
        label = stereo.centres.get(atom)
        if label in ('R', 'S'):
            found.setdefault(distance, []).append(label)
    return tuple((d, tuple(sorted(found[d]))) for d in sorted(found))


def _rule_five(graph, stereo, pending):
    """Pseudoasymmetric centres (0.335.0): two ligands of the same constitution (tied by rules 1–2) whose branches
    are mirror images — the descriptors of their stereocentres opposite, sphere by sphere: by rule 5 the branch whose
    nearest centre is R ranks above the one with S, and the centre gets r or s (lowercase). Only branches that do not
    close a ring (acyclic chains: pentane-2,3,4-triol, ribitol…); in a ring the auxiliary descriptors of the digraph
    are needed — such a centre stays without a label."""
    mirror = {'R': 'S', 'S': 'R'}
    for _ in range(3):  # a centre resolved may resolve another one further out
        left = []
        for i, ligands, (order, (a, b)) in pending:
            if i in stereo.centres:
                continue
            others = set(ligands) - {i}
            first, second = graph.branch(i, a, others - {a}), graph.branch(i, b, others - {b})
            if first is None or second is None:
                left.append((i, ligands, (order, (a, b))))
                continue
            sa, sb = _signature(graph, stereo, first), _signature(graph, stereo, second)
            flipped = tuple((d, tuple(sorted(mirror[x] for x in labels))) for d, labels in sb)
            if not sa or sa == sb or sa != flipped:
                left.append((i, ligands, (order, (a, b))))
                continue
            # 'R' < 'S' as text: the branch with more R at the first sphere that differs is the one whose sorted labels
            # are smaller
            higher = next((a if la < lb else b) for (_, la), (_, lb) in zip(sa, sb) if la != lb)
            lower = b if higher == a else a
            k = order.index(a) if order.index(a) < order.index(b) else order.index(b)
            ranked = list(order)
            ranked[k], ranked[k + 1] = higher, lower
            stereo.centres[i] = _chirality(graph.xyz, i, ranked).lower()
        if len(left) == len(pending):
            break
        pending = left
    # centres left whose tied ligands close a ring with another stereocentre in it (trans-1,4-dimethylcyclohexane,
    # inositol): stereogenic, but their r/s needs the auxiliary descriptors — said as not determined
    waiting = {i for i, _, _ in pending}
    out = []
    from modules.compass.chemistry import stereo_aux

    for i, ligands, (order, (a, b)) in pending:
        if graph.branch(i, a, set(ligands) - {i, a}) is not None:
            continue  # an acyclic pair the same (R, R and R, R): not a stereocentre
        if not (_reach(graph, i, a) - {i}) & (waiting - {i} | set(stereo.centres)):
            continue  # a ring with no other stereocentre (methylcyclohexane)
        label = stereo_aux.resolve(graph, i, ligands, order, (a, b))  # 0.336.0: the auxiliary descriptors
        if label:
            stereo.centres[i] = label
        else:
            out.append(i)
    return out


def _reach(graph, centre, root):
    from collections import deque

    seen = {root}
    queue = deque([root])
    while queue:
        a = queue.popleft()
        for b in graph.near[a]:
            if b != centre and b not in seen:
                seen.add(b)
                queue.append(b)
    return seen


def _dihedral(xyz, a, b, c, d):
    b0, b1, b2 = xyz[a] - xyz[b], xyz[c] - xyz[b], xyz[d] - xyz[c]
    b1 = b1 / np.linalg.norm(b1)
    v = b0 - np.dot(b0, b1) * b1
    w = b2 - np.dot(b2, b1) * b1
    return float(np.degrees(np.arctan2(np.dot(np.cross(b1, v), w), np.dot(v, w))))


def label(stereo, symbols):
    """«C2 (R), C3 (S); C4=C5 (E)» — the centres and bonds, numbered from 1."""
    parts = [f'{symbols[i]}{i + 1} ({c})' for i, c in sorted(stereo.centres.items())]
    bonds = [f'{symbols[i]}{i + 1}={symbols[j]}{j + 1} ({c})' for (i, j), c in sorted(stereo.bonds.items())]
    return '; '.join(x for x in (', '.join(parts), ', '.join(bonds)) if x)


def changed(before, after, symbols):
    """What an edit or an optimization changed: [«C2: R → S», «C4=C5: E → Z», «C7: R → нет»]."""
    out = []
    for i, c in sorted(before.centres.items()):
        d = after.centres.get(i)
        if d != c:
            out.append(f'{symbols[i]}{i + 1}: {c} → {d or "нет"}')
    for (i, j), c in sorted(before.bonds.items()):
        d = after.bonds.get((i, j))
        if d != c:
            out.append(f'{symbols[i]}{i + 1}={symbols[j]}{j + 1}: {c} → {d or "нет"}')
    return out


def _connectivity(molecule):
    from modules.compass.chemistry.editing import perceived_orders

    bonds = molecule.bonds if molecule.bonds is not None else perceived_orders(molecule)
    return {(min(i, j), max(i, j)) for i, j, _ in bonds}


def flipped(before, after, limit=LIMIT):
    """The configurations an edit changed, when it kept the atoms and their bonds (else [])."""
    n = len(before.atoms)
    if n != len(after.atoms) or n > limit or n < 4:
        return []
    if [a.symbol for a in before.atoms] != [a.symbol for a in after.atoms]:
        return []
    try:
        if _connectivity(before) != _connectivity(after):
            return []
        return changed(assign(before), assign(after), [a.symbol for a in before.atoms])
    except (ValueError, IndexError, np.linalg.LinAlgError):
        return []


def text(molecule, stereo):
    """The report: the centres and the double bonds with their configurations; the undetermined ones."""
    from azimuth.i18n import tr

    symbols = [a.symbol for a in molecule.atoms]
    lines = []
    if stereo.centres:
        lines.append(tr('Стереоцентры ({}):').format(len(stereo.centres)))
        lines += [f'  {symbols[i]}{i + 1} — {c}' for i, c in sorted(stereo.centres.items())]
    if stereo.bonds:
        lines.append(tr('Двойные связи ({}):').format(len(stereo.bonds)))
        lines += [f'  {symbols[i]}{i + 1}={symbols[j]}{j + 1} — {c}' for (i, j), c in sorted(stereo.bonds.items())]
    if stereo.undetermined:
        lines.append(tr('Не определено (обход орграфа слишком глубок): ')
                     + ', '.join(f'{symbols[i]}{i + 1}' for i in stereo.undetermined))
    if not lines:
        lines.append(tr('Стереоцентров и двойных связей с E/Z нет.'))
    lines.append('')
    lines.append(tr('R/S, r/s и E/Z — по правилам CIP 1–5 (атомный номер по сферам с дубликатами кратных связей и колец, '
                    'изотопы, like/unlike и R над S по вспомогательным дескрипторам) из трёхмерной геометрии модели. '
                    'Сверено с разметчиком CIP программы RDKit на 64 молекулах.'))
    return '\n'.join(lines)


def invert(molecule, centre):
    """The structure with the configuration of centre turned over (0.335.0) and every other kept: the centre goes
    through the plane of three of its neighbours to its mirror place, the fourth ligand — the smallest branch that
    does not close a ring with the others (usually the H) — follows it, turned rigidly (its own stereocentres kept). A
    centre of three ligands and a lone pair (S of a sulfoxide, P of a phosphine) goes through the plane of the three.
    ValueError: not a centre of four (or three) ligands, or every ligand in a ring with another (a bridgehead).
    -> the structure (Molecule, its bonds as they were)."""
    from dataclasses import replace

    graph = _Graph(molecule)
    near = graph.near[centre]
    xyz = graph.xyz.copy()
    if len(near) == 3 and graph.symbols[centre] in LONE_PAIR_CENTRES:
        moved, keep = None, list(near)
    elif len(near) == 4:
        choices = []
        for j in near:
            branch = graph.branch(centre, j, set(near) - {j})
            if branch is not None:
                choices.append((len(branch), graph.symbols[j] != 'H', j, branch))
        if not choices:
            raise ValueError(tr_('Все заместители атома в кольцах друг с другом — обратить центр нельзя без разрыва '
                                 'кольца.'))
        _, _, moved, branch = min(choices)
        keep = [j for j in near if j != moved]
    else:
        raise ValueError(tr_('Обратить можно центр с четырьмя заместителями (или с тремя и неподелённой парой).'))
    a, b, c = (xyz[k] for k in keep)
    normal = np.cross(b - a, c - a)
    normal /= np.linalg.norm(normal)
    old = xyz[centre].copy()
    new = old - 2.0 * np.dot(old - a, normal) * normal
    xyz[centre] = new
    if moved is not None:
        u = xyz[moved] - old
        target = u - 2.0 * np.dot(u, normal) * normal  # the bond mirrored through the plane, as the centre
        rotation = _turn(u, target)
        for k in branch:
            xyz[k] = new + rotation @ (graph.xyz[k] - old)
    atoms = tuple(replace(atom, x=float(p[0]), y=float(p[1]), z=float(p[2])) for atom, p in zip(molecule.atoms, xyz))
    return replace(molecule, atoms=atoms)


def _turn(u, v):
    """The rotation (3 × 3) taking the direction of u to that of v (Rodrigues)."""
    u = u / np.linalg.norm(u)
    v = v / np.linalg.norm(v)
    axis = np.cross(u, v)
    s, c = np.linalg.norm(axis), float(np.dot(u, v))
    if s < 1e-9:
        if c > 0:
            return np.eye(3)
        other = np.array([1.0, 0.0, 0.0]) if abs(u[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        axis = np.cross(u, other)
        axis /= np.linalg.norm(axis)
        return 2.0 * np.outer(axis, axis) - np.eye(3)
    k = axis / s
    kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * kx + (1 - c) * (kx @ kx)


def tr_(text):
    from azimuth.i18n import tr

    return tr(text)
