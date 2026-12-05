"""Auxiliary descriptors of the CIP rules: the r/s of a centre whose two tied ligands close a ring (trans-1,4-dimethyl-
cyclohexane, inositols) — the part of rules 4 and 5 that needs the hierarchical digraph itself (stereo.py does the
acyclic chains by the descriptors of the molecule).

§1 THEORY
    IUPAC 2013, P-92.1.4 and P-92.5; Hanson, Musacchio, Mayfield, Vainio, Yerin, Redkin, J. Chem. Inf. Model. 58, 1755
    (2018) — the algorithm of the CIP labeler of RDKit (Centres). The hierarchical digraph from the centre: every path
    of the molecule away from it, a ring closed — a duplicate of the atom met again (no ligands of its own: phantoms),
    a multiple bond — duplicates of its partners. A stereogenic atom met in the digraph gets an auxiliary descriptor:
    its ligands in the digraph (its children and the way back towards the root — the digraph re-rooted at it) ranked
    by rule 1 and its R/S from the geometry; the same atom of the molecule can get opposite auxiliary descriptors in two
    branches (C4 of 1,4-dimethylcyclohexane: towards the root lies the whole centre C1 on one side, its duplicate on the
    other). Two tied branches are then compared: rule 4b — the descriptors of each branch in their order (sphere by
    sphere, in a sphere by the rank of their atoms), each paired with the first one: like (the same) before unlike; then
    rule 5 — R before S in that order. The centre is pseudoasymmetric: r or s.
§2 ALGORITHM
    Tree(graph, root): the digraph as explicit nodes (atom, duplicate, parent, depth) to DEPTH spheres (NODES at most);
    rank_key(node, came_from) — the keys (atomic number, mass) sphere by sphere away from came_from, phantoms padding a
    node to three ligands; the auxiliary descriptor of a node — when its four ligands rank apart. compare(a, b) of two
    child branches of the root: -1, 0, 1.
§4 SPECIFICATION
    resolve(graph, centre, ligands, order, pair) -> 'r' | 's' (rule 5) | 'R' | 'S' (rule 4b) | None.
"""

DEPTH = 10
NODES = 20000


class Tree:
    def __init__(self, graph, root, depth=DEPTH, limit=NODES):
        self.g = graph
        self.atom, self.dup, self.parent, self.depth, self.children = [root], [False], [-1], [0], [[]]
        self.path = [(root,)]
        frontier = [0]
        for d in range(depth):
            following = []
            for n in frontier:
                if self.dup[n]:
                    continue
                atom, path = self.atom[n], self.path[n]
                up = path[-2] if len(path) > 1 else None
                kids = []
                for j in graph.near[atom]:
                    if j == up:
                        continue
                    kids.append((j, j in path))
                    kids += [(j, True)] * max(0, graph.bond(atom, j) - 1)
                if up is not None:
                    kids += [(up, True)] * max(0, graph.bond(atom, up) - 1)
                for j, dup in kids:
                    k = len(self.atom)
                    self.atom.append(j)
                    self.dup.append(dup)
                    self.parent.append(n)
                    self.depth.append(d + 1)
                    self.children.append([])
                    self.path.append(path + (j,))
                    self.children[n].append(k)
                    following.append(k)
                if len(self.atom) > limit:
                    return
            frontier = following

    def neighbours(self, n):
        return self.children[n] + ([self.parent[n]] if self.parent[n] >= 0 else [])

    def key(self, n):
        atom = self.atom[n]
        return (self.g.z[atom], self.g.mass[atom] if self.g.mass else 0.0)

    def rank_key(self, n, came_from, spheres=DEPTH):
        out, level = [self.key(n)], [(n, came_from)]
        for _ in range(spheres):
            following, keys = [], []
            for node, frm in level:
                kids = [c for c in self.neighbours(node) if c != frm]
                keys += [self.key(c) for c in kids] + [(0, 0.0)] * max(0, 3 - len(kids))
                following += [(c, node) for c in kids]
            if not following:
                break
            out.append(tuple(sorted(keys, reverse=True)))
            level = following
        return tuple(out)

    def auxiliary(self, n):
        """'R' | 'S' of node n re-rooted, when its four ligands rank apart; else None."""
        from modules.compass.chemistry.stereo import _chirality

        atom = self.atom[n]
        if self.dup[n] or len(self.g.near[atom]) != 4:
            return None
        ligands = self.neighbours(n)
        if len(ligands) != 4:
            return None
        keys = {c: self.rank_key(c, n) for c in ligands}
        if len(set(keys.values())) != 4:
            return None
        ordered = sorted(ligands, key=lambda c: keys[c], reverse=True)
        atoms = [self.atom[c] for c in ordered]
        if len(set(atoms)) != 4:
            return None
        return _chirality(self.g.xyz, atom, atoms)

    def descriptors(self, branch):
        """The auxiliary descriptors of the subtree of branch (a child of the root) in CIP order: sphere by sphere,
        in a sphere by the rank of the nodes."""
        out, level = [], [branch]
        while level:
            ranked = sorted(level, key=lambda c: self.rank_key(c, self.parent[c], 4), reverse=True)
            for c in ranked:
                label = self.auxiliary(c)
                if label:
                    out.append(label)
            level = [k for c in ranked for k in self.children[c]]
        return out


def _compare(first, second):
    """(1 when the branch of the descriptors first ranks above that of second, -1 below, 0 tied; the rule that
    decided — 4 or 5)."""
    if not first or not second or len(first) != len(second):
        return 0, 0
    like_a = ['l' if d == first[0] else 'u' for d in first]
    like_b = ['l' if d == second[0] else 'u' for d in second]
    if like_a != like_b:  # rule 4b: like ranks above unlike, at the first place they differ
        return (1 if like_a < like_b else -1), 4  # 'l' < 'u' as text
    if first != second:  # rule 5: R above S
        return (1 if first < second else -1), 5  # 'R' < 'S' as text
    return 0, 0


def resolve(graph, centre, ligands, order, pair):
    """'r' | 's' of centre whose ligands pair (atoms, tied by rules 1–2) close a ring — or None."""
    from modules.compass.chemistry.stereo import _chirality

    tree = Tree(graph, centre)
    branch = {tree.atom[c]: c for c in tree.children[0] if not tree.dup[c]}
    a, b = pair
    if a not in branch or b not in branch:
        return None
    verdict, rule = _compare(tree.descriptors(branch[a]), tree.descriptors(branch[b]))
    if verdict == 0:
        return None
    higher, lower = (a, b) if verdict > 0 else (b, a)
    k = min(order.index(a), order.index(b))
    ranked = list(order)
    ranked[k], ranked[k + 1] = higher, lower
    label = _chirality(graph.xyz, centre, ranked)
    # by rule 5 the two ligands are mirror images: a pseudoasymmetric centre, r or s; by rule 4 — a true one, R or S
    return label.lower() if rule == 5 else label
