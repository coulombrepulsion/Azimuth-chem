"""¹³C and ¹H chemical shifts predicted without a calculation — by additive increments, as the tables of Pretsch and
the «predict NMR» of drawing programs; for a first idea of a spectrum and to compare with a quantum calculation.

§1 THEORY
    A shift is that of a parent fragment plus the increments of its substituents, each taken as if the others were
    not there (additivity; it fails where groups crowd one atom — CH2Cl2, CHCl3 — and for strong conjugation).
    ¹³C, sp³ carbon (Grant & Paul, J. Am. Chem. Soc. 86, 2984 (1964); the table of D. W. Brown, J. Chem. Educ. 62,
    209 (1985) after Pretsch): δ = −2.3 + Σ the increments of every group at α, β, γ (and an alkyl at δ) along the
    paths from the carbon through sp³ carbons and the single-bonded O, N, S (an ether O counts as OR, the carbons
    beyond it as alkyls one place further) + the steric corrections of Grant and Paul between the carbon and each sp³
    carbon on it (by how many non-hydrogen atoms each bears). Benzene ring: 128.37 (benzene in CDCl3) + the increments
    ipso, ortho, meta, para of the substituents (Pretsch, the table of wiredchemist.com). Alkene: 123.3 + α 10.6, β 7.2,
    γ −1.5 on its own side, −7.9, −1.8, +1.5 on the other (Pretsch), or the increments (own, other) of a group on the
    double bond. Heteroaromatic rings (pyridine, pyrrole, furan, thiophene, imidazole) — the parent ring in CDCl3 plus
    the increments of the benzene table. C=O, C≡N, C≡C — a typical value of the class (ketone 207, conjugated 198;
    aldehyde 201/192; acid 177/172; ester 171/166.5; amide 171, formamide 162.5; carbonate 155; nitrile 117.5).
    ¹H on an sp³ carbon: δ(X–CH3) of the table of Pretsch for its group X (0.86 for an alkyl), + 0.4 for each other
    non-hydrogen atom on the carbon (X–CH2R, X–CHR2), + the α-effect δ(Y–CH3) − 0.86 of each further group Y on it,
    + 0.15 of the α-effect of each group one carbon away (a simplification: ethanol CH3 1.25, diethyl ether 1.21).
    ¹H on a benzene ring: 7.36 (benzene in CDCl3) + ortho, meta, para (Pretsch). On a double bond: 5.25 + Z_gem, Z_cis,
    Z_trans of the substituents (Pascual, Meier, Simon, Helv. Chim. Acta 49, 164 (1966); Pretsch); without
    coordinates the cis and trans H of a CH2= get the mean. CHO 9.7 (aryl 10.0), HC(O)N 8.0, HC(O)O 8.05, ≡C–H 2.5;
    OH, NH, SH are not predicted (they move with the concentration and the water of the sample).
    Checked against the shifts in CDCl3 of Fulmer et al., Organometallics 29, 2176 (2010) (tests/data/nmr/fulmer.json).
§2 ALGORITHM
    The graph with explicit hydrogens and bond orders (names.smiles_graph or editing.perceived_orders); rings of 5 and
    6 atoms — aromatic when every atom has a double (or 1.5) bond in the ring (a five-membered ring: but for one N, O,
    S); each carbon by its kind, its groups classified by the atom that bears them (_group).
§4 SPECIFICATION
    predict(symbols, bonds, orders, xyz=None) -> Prediction(carbon {atom: Shift}, hydrogen {atom: Shift});
    Shift(value, how) — how: 'table' (increments), 'class' (a typical value of the class), 'rough' (outside the
    tables: a crowded carbon, a group without increments — an estimate); of_molecule(molecule) -> Prediction;
    lines(prediction, element) -> the text of «Сравнить с экспериментом» of Spectrum.
§7 TESTS tests/spectrum/test_nmr_predict.py — the molecules of Fulmer et al.: mean errors told and bounded.
"""

from dataclasses import dataclass

from azimuth.i18n import tr

ALKANE = {  # α, β, γ, δ — Brown (1985) after Pretsch; the δ of an alkyl +0.3 (Grant & Paul)
    'alkyl': (9.1, 9.4, -2.5, 0.3), 'alkene': (19.5, 6.9, -2.1, 0.0), 'alkyne': (4.4, 5.6, -3.4, 0.0),
    'phenyl': (22.1, 9.3, -2.6, 0.0), 'F': (70.1, 7.8, -6.8, 0.0), 'Cl': (31.0, 10.0, -5.1, 0.0),
    'Br': (18.9, 11.0, -3.8, 0.0), 'I': (-7.2, 10.9, -1.5, 0.0), 'O': (49.0, 10.1, -6.2, 0.0),
    'OCOR': (56.5, 6.5, -6.0, 0.0), 'N': (28.3, 11.3, -5.1, 0.0), 'NO2': (61.6, 3.1, -4.6, 0.0),
    'CHO': (29.9, -0.6, -2.7, 0.0), 'COR': (22.5, 3.0, -3.0, 0.0), 'COOH': (20.1, 2.0, -2.8, 0.0),
    'COOR': (22.6, 2.0, -2.8, 0.0), 'CONR2': (22.0, 2.6, -3.2, 0.0), 'CN': (3.1, 2.4, -3.3, 0.0),
    'S': (10.6, 11.4, -3.6, 0.0),
}
STERIC = {  # Grant & Paul: the carbon observed (by its non-H neighbours) × the sp³ carbon on it
    1: {1: 0.0, 2: 0.0, 3: -1.1, 4: -3.4}, 2: {1: 0.0, 2: 0.0, 3: -2.5, 4: -7.2},
    3: {1: 0.0, 2: -3.7, 3: -9.5, 4: -15.0}, 4: {1: -1.5, 2: -8.4, 3: -15.0, 4: -25.0},
}
BENZENE = {  # ipso, ortho, meta, para (Pretsch; wiredchemist.com «Additivity parameters for 13C … benzenes»)
    'CH3': (8.9, 0.7, -0.1, -2.9), 'CH2R': (15.6, -0.4, 0.0, -2.6), 'CHR2': (20.2, -2.5, 0.1, -2.4),
    'CR3': (22.0, -3.4, -0.4, -3.1), 'vinyl': (9.5, -2.0, 0.2, -0.5), 'phenyl': (13.1, -1.1, 0.4, -0.2),
    'CHO': (9.0, 1.2, 1.2, 6.0), 'COR': (9.1, 0.1, 0.0, 4.2), 'COOH': (2.1, 1.5, 0.0, 5.1),
    'CN': (-15.4, 3.6, 0.6, 3.9), 'CF3': (2.6, -3.3, -0.3, 3.2), 'OH': (26.9, -12.7, 1.4, -7.3),
    'OCH3': (31.4, -14.4, 1.0, -7.7), 'OR': (31.0, -13.7, 1.1, -7.9), 'NH2': (18.0, -13.3, 0.9, -9.8),
    'NR2': (22.6, -15.6, 1.0, -11.5), 'NHCOR': (11.1, -9.9, 0.2, -5.6), 'NO2': (20.0, -4.8, 0.9, 5.8),
    'F': (34.8, -12.9, 1.4, -4.5), 'Cl': (6.2, 0.4, 1.3, -1.9), 'Br': (-5.5, 3.4, 1.7, -1.6),
    'I': (-32.0, 10.2, 2.9, 1.0), 'SR': (10.2, -1.8, 0.4, -3.6), 'SiR3': (13.4, 4.4, -1.1, -1.1),
}
ROUGH_BENZENE = {'COOR': 'COOH', 'CONR2': 'COR', 'alkyne': 'vinyl', 'OCOR': 'OR', 'NHR': 'NH2', 'SH': 'SR',
                 'CH2X': 'CH2R', 'other': 'CH2R'}
ALKENE = {  # the increments (own carbon, the other) of a group on a C=C (Pretsch)
    'phenyl': (12.5, -11.0), 'vinyl': (13.6, -7.0), 'CHO': (13.1, 12.7), 'COR': (15.0, 5.8), 'COOH': (5.0, 9.8),
    'COOR': (6.3, 7.0), 'CN': (-15.1, 14.2), 'OR': (29.4, -38.9), 'OH': (29.4, -38.9), 'OCOR': (18.4, -26.7),
    'Cl': (2.8, -6.1), 'Br': (-8.6, -0.9), 'I': (-38.1, 7.0), 'F': (24.9, -34.3), 'NO2': (22.3, -0.9),
}
CHAIN = ((10.6, 7.2, -1.5), (-7.9, -1.8, 1.5))  # alkyls along the own side, the other side
HETERO = {  # parent rings in CDCl3 (Fulmer et al. 2010; thiophene: Pretsch): ¹³C, ¹H by the distance to the heteroatom
    ('N', 6): ({1: 149.90, 2: 123.75, 3: 135.96}, {1: 8.62, 2: 7.29, 3: 7.68}),
    ('O', 5): ({1: 142.71, 2: 109.57}, {1: 7.45, 2: 6.40}),
    ('N', 5): ({1: 117.77, 2: 107.98}, {1: 6.83, 2: 6.26}),
    ('S', 5): ({1: 125.6, 2: 127.3}, {1: 7.33, 2: 7.12}),
    ('NN', 5): ({0: 135.38, 1: 122.00}, {0: 7.67, 1: 7.10}),  # imidazole: C2 between the N, C4 and C5
}
METHYL = {  # δ(X–CH3), ¹H (Pretsch)
    'alkyl': 0.86, 'alkene': 1.71, 'alkyne': 1.80, 'phenyl': 2.35, 'COR': 2.13, 'COOR': 2.03, 'COOH': 2.10,
    'CONR2': 2.02, 'CHO': 2.20, 'CN': 2.00, 'N': 2.22, 'NCOR': 2.90, 'NO2': 4.29, 'OH': 3.39, 'O': 3.24,
    'OAr': 3.73, 'OCOR': 3.67, 'F': 4.26, 'Cl': 3.05, 'Br': 2.68, 'I': 2.16, 'S': 2.09, 'SO': 2.50, 'SO2': 2.84,
}
RING_H = {  # ortho, meta, para, ¹H (Pretsch)
    'CH3': (-0.18, -0.11, -0.21), 'CH2R': (-0.14, -0.06, -0.17), 'CHR2': (-0.13, -0.08, -0.18),
    'CR3': (0.02, -0.08, -0.21), 'vinyl': (0.04, -0.04, -0.12), 'alkyne': (0.15, -0.02, -0.01),
    'phenyl': (0.37, 0.20, 0.10), 'CHO': (0.56, 0.22, 0.29), 'COR': (0.62, 0.14, 0.21), 'COOH': (0.85, 0.18, 0.27),
    'COOR': (0.71, 0.11, 0.21), 'CONR2': (0.61, 0.10, 0.17), 'CN': (0.36, 0.18, 0.28), 'CF3': (0.32, 0.14, 0.20),
    'OH': (-0.56, -0.12, -0.45), 'OCH3': (-0.48, -0.09, -0.44), 'OR': (-0.46, -0.10, -0.43),
    'OCOR': (-0.25, 0.03, -0.13), 'NH2': (-0.75, -0.25, -0.65), 'NR2': (-0.66, -0.18, -0.67),
    'NHR': (-0.80, -0.22, -0.68), 'NHCOR': (0.12, -0.07, -0.28), 'NO2': (0.95, 0.26, 0.38), 'F': (-0.26, 0.00, -0.20),
    'Cl': (0.03, -0.02, -0.09), 'Br': (0.18, -0.08, -0.04), 'I': (0.39, -0.21, 0.00), 'SR': (-0.08, -0.10, -0.24),
    'SiR3': (0.22, -0.02, -0.02),
}
ROUGH_RING_H = {'SH': 'SR', 'CH2X': 'CH2R', 'other': 'CH2R'}
ALKENE_H = {  # Z gem, cis, trans (Pascual, Meier, Simon)
    'alkyl': (0.45, -0.22, -0.28), 'CH2O': (0.64, -0.01, -0.02), 'CH2X': (0.70, 0.11, -0.04),
    'CH2N': (0.58, -0.10, -0.08), 'vinyl': (1.00, -0.09, -0.23), 'phenyl': (1.38, 0.36, -0.07),
    'CHO': (1.02, 0.95, 1.17), 'COR': (1.10, 1.12, 0.87), 'COOH': (0.97, 1.41, 0.71), 'COOR': (0.80, 1.18, 0.55),
    'CONR2': (1.37, 0.98, 0.46), 'CN': (0.27, 0.75, 0.55), 'OR': (1.22, -1.07, -1.21), 'OH': (1.22, -1.07, -1.21),
    'OCOR': (2.11, -0.35, -0.64), 'NR2': (0.80, -1.26, -1.21), 'Cl': (1.08, 0.18, 0.13), 'Br': (1.07, 0.45, 0.55),
    'F': (1.54, -0.40, -1.02), 'I': (1.14, 0.81, 0.88),
}
BETA_H = 0.15


@dataclass(frozen=True)
class Shift:
    value: float
    how: str  # 'table' | 'class' | 'rough'


@dataclass(frozen=True)
class Prediction:
    carbon: dict  # atom -> Shift
    hydrogen: dict  # atom of H -> Shift
    symbols: tuple


class _Graph:
    def __init__(self, symbols, bonds, orders, xyz=None):
        self.s = list(symbols)
        self.n = len(self.s)
        self.near = [[] for _ in self.s]
        self.order = {}
        for (i, j), o in zip(bonds, orders):
            self.near[i].append(j)
            self.near[j].append(i)
            self.order[(min(i, j), max(i, j))] = float(o)
        self.xyz = xyz
        self.aromatic_rings = self._rings()
        self.in_ring = {}
        for ring in self.aromatic_rings:
            for a in ring:
                self.in_ring.setdefault(a, ring)

    def bond(self, i, j):
        return self.order.get((min(i, j), max(i, j)), 0.0)

    def heavy(self, i):
        return [j for j in self.near[i] if self.s[j] != 'H']

    def hydrogens(self, i):
        return [j for j in self.near[i] if self.s[j] == 'H']

    def multiple(self, i, element=None):
        """[(j, order)] of the bonds of i of order above 1."""
        return [(j, self.bond(i, j)) for j in self.near[i] if self.bond(i, j) > 1.01
                and (element is None or self.s[j] == element)]

    def sp3(self, i):
        return self.s[i] == 'C' and not self.multiple(i)

    def aromatic(self, i):
        return i in self.in_ring

    def _rings(self):
        """The aromatic rings of 5 and 6 atoms (tuples in ring order)."""
        found, seen = [], set()
        heavy = [i for i in range(self.n) if self.s[i] != 'H']

        def extend(path):
            if len(path) in (5, 6) and path[0] in self.near[path[-1]]:
                key = frozenset(path)
                if key not in seen:
                    seen.add(key)
                    found.append(tuple(path))
            if len(path) == 6:
                return
            for j in self.near[path[-1]]:
                if self.s[j] != 'H' and j not in path and j > path[0]:
                    extend(path + [j])

        for i in heavy:
            extend([i])
        out = []
        for ring in found:
            members = set(ring)
            doubled = [a for a in ring if any(j in members and self.bond(a, j) > 1.01 for j in self.near[a])]
            if len(ring) == 6 and len(doubled) == 6 and all(self.s[a] in 'CN' for a in ring):
                out.append(ring)
            elif len(ring) == 5 and len(doubled) == 4:
                odd = [a for a in ring if a not in doubled]
                if self.s[odd[0]] in ('O', 'S', 'N') and all(self.s[a] in 'CN' for a in doubled):
                    out.append(ring)
        return out


def _acyl(g, c):
    """c is a C=O carbon."""
    return g.s[c] == 'C' and any(o > 1.5 for _, o in g.multiple(c, 'O'))


def _carbonyl_kind(g, c, came):
    """The kind of the C=O carbon c seen from the atom came: CHO, COR, COOH, COOR, CONR2."""
    others = [j for j in g.near[c] if j != came and not (g.s[j] == 'O' and g.bond(c, j) > 1.5)]
    if any(g.s[j] == 'H' for j in others):
        return 'CHO'
    for j in others:
        if g.s[j] == 'O':
            return 'COOH' if g.hydrogens(j) else 'COOR'
        if g.s[j] == 'N':
            return 'CONR2'
    return 'COR'


def _group(g, came, y):
    """(kind, go on) of the atom y on the atom came: the group it starts and whether the path goes on through y."""
    s = g.s[y]
    if s in ('F', 'Cl', 'Br', 'I'):
        return s, False
    if s == 'C':
        if g.aromatic(y):
            return 'phenyl', False
        if _acyl(g, y):
            kind = _carbonyl_kind(g, y, came)
            return kind, kind == 'COR'  # a ketone: the carbons beyond its C=O count as alkyls (acetone 29.6)
        triple = [j for j, o in g.multiple(y) if o > 2.5]
        if triple:
            return ('CN' if g.s[triple[0]] == 'N' else 'alkyne'), False
        if g.multiple(y):
            return 'alkene', False
        return 'alkyl', True
    if s == 'O':
        rest = [j for j in g.heavy(y) if j != came]
        if any(_acyl(g, j) for j in rest):
            return 'OCOR', False
        return 'O', True
    if s == 'N':
        if sum(1 for j in g.near[y] if g.s[j] == 'O') >= 2:
            return 'NO2', False
        if g.aromatic(y) or g.multiple(y):
            return 'N', False
        return 'N', True
    if s == 'S':
        return 'S', not g.multiple(y, 'O')
    return 'other', False


def _sp3_carbon(g, c):
    value, rough = -2.3, False
    kinds = []

    def walk(x, path, depth):
        nonlocal value, rough
        for y in g.heavy(x):
            if y in path or (_acyl(g, x) and g.s[y] != 'C'):  # beyond a ketone C=O: its carbons only
                continue
            kind, on = _group(g, x, y)
            if kind == 'other' or (kind == 'S' and not on):
                rough = True
                kind = 'alkyl'
            increments = ALKANE[kind]
            if depth <= 4:
                value += increments[depth - 1]
            if depth == 1:
                kinds.append(kind)
            if on and depth < 4 and (kind == 'alkyl' or depth < 3):
                walk(y, path + (y,), depth + 1)

    walk(c, (c,), 1)
    mine = len(g.heavy(c))
    for y in g.heavy(c):
        if g.sp3(y) and mine in STERIC:
            value += STERIC[mine].get(len(g.heavy(y)), 0.0)
    if sum(1 for k in kinds if k not in ('alkyl', 'alkene', 'alkyne', 'phenyl')) > 1:
        rough = True  # two groups on one carbon: not additive (CH2Cl2 53.5, not 59.7)
    return Shift(value, 'rough' if rough else 'table')


def _ring_group(g, r, y):
    """The kind of the substituent y on the ring atom r (by the names of BENZENE and RING_H)."""
    s = g.s[y]
    if s in ('F', 'Cl', 'Br', 'I'):
        return s
    if s == 'C':
        if g.aromatic(y):
            return 'phenyl'
        if _acyl(g, y):
            return _carbonyl_kind(g, y, r)
        triple = [j for j, o in g.multiple(y) if o > 2.5]
        if triple:
            return 'CN' if g.s[triple[0]] == 'N' else 'alkyne'
        if g.multiple(y):
            return 'vinyl'
        if sum(1 for j in g.near[y] if g.s[j] == 'F') == 3:
            return 'CF3'
        carbons = [j for j in g.heavy(y) if j != r]
        if any(g.s[j] != 'C' for j in carbons):
            return 'CH2X'
        return ('CH3', 'CH2R', 'CHR2', 'CR3')[min(len(carbons), 3)]
    if s == 'O':
        rest = [j for j in g.heavy(y) if j != r]
        if not rest:
            return 'OH'
        if any(_acyl(g, j) for j in rest):
            return 'OCOR'
        return 'OCH3' if len(g.hydrogens(rest[0])) == 3 else 'OR'
    if s == 'N':
        if sum(1 for j in g.near[y] if g.s[j] == 'O') >= 2:
            return 'NO2'
        rest = [j for j in g.heavy(y) if j != r]
        if any(_acyl(g, j) for j in rest):
            return 'NHCOR'
        return ('NH2', 'NHR', 'NR2')[min(len(rest), 2)]
    if s == 'S':
        return 'SR' if [j for j in g.heavy(y) if j != r] else 'SH'
    if s == 'Si':
        return 'SiR3'
    return 'other'


def _ring_place(ring, a, b):
    k = abs(ring.index(a) - ring.index(b))
    return min(k, len(ring) - k)


def _ring_substituents(g, ring):
    """[(ring atom, substituent atom)] — the heavy atoms on the ring not in it."""
    members = set(ring)
    return [(r, y) for r in ring for y in g.heavy(r) if y not in members]


def _parent(g, ring):
    """(¹³C {place: δ}, ¹H {place: δ}, the heteroatoms of the ring) of a heteroaromatic ring, or None."""
    hetero = [a for a in ring if g.s[a] != 'C']
    if not hetero:
        return None
    if len(ring) == 6 and len(hetero) == 1 and g.s[hetero[0]] == 'N':
        return HETERO[('N', 6)] + (hetero,)
    if len(ring) == 5 and len(hetero) == 1 and g.s[hetero[0]] in 'ONS':
        return HETERO[(g.s[hetero[0]], 5)] + (hetero,)
    if len(ring) == 5 and len(hetero) == 2 and all(g.s[a] == 'N' for a in hetero) and _ring_place(ring, *hetero) == 2:
        return HETERO[('NN', 5)] + (hetero,)
    return False


def _aromatic_carbon(g, c):
    ring = g.in_ring[c]
    parent = _parent(g, ring)
    rough = parent is False
    if parent:
        carbon, _, hetero = parent
        if len(hetero) == 2:
            place = 0 if all(b in g.near[c] for b in hetero) else 1
        else:
            place = _ring_place(ring, c, hetero[0])
        value = carbon[place]
    else:
        value = 128.37
    for r, y in _ring_substituents(g, ring):
        kind = _ring_group(g, r, y)
        if kind in ROUGH_BENZENE:
            kind, rough = ROUGH_BENZENE[kind], True
        value += BENZENE[kind][_ring_place(ring, c, r) if len(ring) == 6 else min(_ring_place(ring, c, r), 3)]
    return Shift(value, 'rough' if rough else 'table')


def _alkene_carbon(g, c, d):
    """c=d, both carbons, not aromatic."""
    value, rough = 123.3, False
    for side, (start, other) in enumerate(((c, d), (d, c))):
        for y in g.heavy(start):
            if y == other:
                continue
            kind, on = _group(g, start, y)
            if kind == 'alkyl':
                value += CHAIN[side][0]

                def walk(x, path, depth):
                    nonlocal value
                    for z in g.heavy(x):
                        if z not in path and g.sp3(z):
                            value += CHAIN[side][depth - 1]
                            if depth < 3:
                                walk(z, path + (z,), depth + 1)

                walk(y, (start, y), 2)
                continue
            key = {'O': 'OR', 'alkene': 'vinyl', 'N': 'NR2'}.get(kind, kind)
            if g.s[y] == 'O' and kind == 'O' and g.hydrogens(y):
                key = 'OH'
            if key not in ALKENE:
                rough = True
                continue
            value += ALKENE[key][side]
    return Shift(value, 'rough' if rough else 'table')


def _class_carbon(g, c):
    """C=O, C≡N, C≡C and the rest — a typical value of the class."""
    o = [j for j, k in g.multiple(c, 'O') if k > 1.5]
    if o:
        rest = [j for j in g.near[c] if j != o[0]]
        heavy = [j for j in rest if g.s[j] != 'H']
        conj = any(g.aromatic(j) or (g.s[j] == 'C' and g.multiple(j)) for j in heavy)
        hetero = [j for j in heavy if g.s[j] in ('O', 'N', 'Cl')]
        if len(o) == 2:
            return Shift(124.99, 'class')  # CO2
        if len(hetero) == 2:
            kinds = sorted(g.s[j] for j in hetero)
            return Shift(155.0 if kinds == ['O', 'O'] else 156.5 if kinds == ['N', 'O'] else 158.5, 'class')
        if any(g.s[j] == 'Cl' for j in hetero):
            return Shift(170.0, 'class')
        if any(g.s[j] == 'O' for j in hetero):
            oxygen = next(j for j in hetero if g.s[j] == 'O')
            acid = bool(g.hydrogens(oxygen))
            if any(g.s[j] == 'H' for j in rest):
                return Shift(161.0, 'class')  # formate
            return Shift((172.0 if conj else 177.0) if acid else (166.5 if conj else 171.0), 'class')
        if any(g.s[j] == 'N' for j in hetero):
            return Shift(162.5 if any(g.s[j] == 'H' for j in rest) else (168.0 if conj else 171.0), 'class')
        if any(g.s[j] == 'H' for j in rest):
            return Shift(192.0 if conj else 201.0, 'class')
        value = 207.0
        for a in heavy:
            if g.aromatic(a) or g.multiple(a):
                value -= 9.0
            else:
                value += 2.5 * len([b for b in g.heavy(a) if b != c and g.s[b] == 'C'])
        return Shift(value, 'class')
    triple = [j for j, k in g.multiple(c) if k > 2.5]
    if triple:
        if g.s[triple[0]] == 'N':
            return Shift(117.5, 'class')
        return Shift(68.5 if g.hydrogens(c) else 80.0, 'rough')
    if g.multiple(c, 'N') or g.multiple(c, 'S'):
        return Shift(160.0 if g.multiple(c, 'N') else 193.0, 'rough')
    return None


def _alkyl_h(g, c, h):
    groups = []
    for y in g.heavy(c):
        kind, _ = _group(g, c, y)
        if kind == 'O':
            rest = [j for j in g.heavy(y) if j != c]
            kind = 'OH' if not rest else ('OAr' if any(g.aromatic(j) for j in rest) else 'O')
        elif kind == 'N':
            rest = [j for j in g.heavy(y) if j != c]
            if any(_acyl(g, j) for j in rest):
                kind = 'NCOR'
        elif kind == 'S':
            oxygens = sum(1 for j, o in g.multiple(y, 'O'))
            kind = ('S', 'SO', 'SO2')[min(oxygens, 2)]
        groups.append(kind)
    if not groups:
        return Shift(0.23, 'table')  # methane
    rough = any(k not in METHYL for k in groups)
    alpha = [METHYL.get(k, 0.86) - 0.86 for k in groups]
    value = 0.86 + 0.4 * max(0, len(groups) - 1) + sum(alpha)
    for y in g.heavy(c):
        if g.sp3(y):
            for z in g.heavy(y):
                if z != c:
                    kind, _ = _group(g, y, z)
                    if kind == 'O':
                        kind = 'OH' if not [j for j in g.heavy(z) if j != y] else 'O'
                    value += BETA_H * (METHYL.get(kind, 0.86) - 0.86)
    if sum(1 for a in alpha if a > 0.5) > 1:
        rough = True
    return Shift(value, 'rough' if rough else 'table')


def _ring_h(g, c):
    ring = g.in_ring[c]
    parent = _parent(g, ring)
    rough = parent is False
    if parent:
        _, hydrogen, hetero = parent
        if len(hetero) == 2:
            place = 0 if all(b in g.near[c] for b in hetero) else 1
        else:
            place = _ring_place(ring, c, hetero[0])
        value = hydrogen[place]
    else:
        value = 7.36
    for r, y in _ring_substituents(g, ring):
        kind = _ring_group(g, r, y)
        if kind in ROUGH_RING_H:
            kind, rough = ROUGH_RING_H[kind], True
        place = _ring_place(ring, c, r)
        if place:
            value += RING_H[kind][min(place, 3) - 1]
    return Shift(value, 'rough' if rough else 'table')


def _alkene_h(g, c, d, h):
    value, rough = 5.25, False
    for start in (c, d):
        for y in g.near[start]:
            if y in (c, d) or y == h or g.s[y] == 'H':
                continue
            kind, _ = _group(g, start, y)
            if kind == 'alkyl':
                rest = [j for j in g.heavy(y) if j != start]
                kind = next(('CH2O' if g.s[j] == 'O' else 'CH2N' if g.s[j] == 'N' else 'CH2X'
                             for j in rest if g.s[j] in ('O', 'N', 'F', 'Cl', 'Br', 'I')), 'alkyl')
            elif kind == 'O':
                kind = 'OH' if g.hydrogens(y) else 'OR'
            elif kind == 'N':
                kind = 'NR2'
            elif kind == 'alkene':
                kind = 'vinyl'
            if kind not in ALKENE_H:
                rough = True
                continue
            gem, cis, trans = ALKENE_H[kind]
            if start == c:
                value += gem
            else:
                value += _cis_trans(g, c, d, h, y, cis, trans)
    return Shift(value, 'rough' if rough else 'table')


def _cis_trans(g, c, d, h, y, cis, trans):
    """Z_cis or Z_trans of y on d for the H h on c: by the dihedral h–c=d–y; without coordinates the mean when d
    bears two different partners, else by which is left."""
    if g.xyz is not None:
        import numpy as np

        p = [np.asarray(g.xyz[k], float) for k in (h, c, d, y)]
        b1, b2, b3 = p[1] - p[0], p[2] - p[1], p[3] - p[2]
        n1, n2 = np.cross(b1, b2), np.cross(b2, b3)
        return cis if float(np.dot(n1, n2)) > 0 else trans
    return (cis + trans) / 2


def predict(symbols, bonds, orders, xyz=None):
    g = _Graph(symbols, bonds, orders, xyz)
    carbon, hydrogen = {}, {}
    for c in range(g.n):
        if g.s[c] != 'C':
            continue
        if g.aromatic(c):
            carbon[c] = _aromatic_carbon(g, c)
        elif g.sp3(c):
            carbon[c] = _sp3_carbon(g, c)
        else:
            double = [j for j, o in g.multiple(c, 'C') if 1.5 < o < 2.5]
            found = _alkene_carbon(g, c, double[0]) if double and not _acyl(g, c) else _class_carbon(g, c)
            if found is not None:
                carbon[c] = found
        for h in g.hydrogens(c):
            if g.aromatic(c):
                hydrogen[h] = _ring_h(g, c)
            elif g.sp3(c):
                hydrogen[h] = _alkyl_h(g, c, h)
            elif _acyl(g, c):
                n = [j for j in g.heavy(c) if g.s[j] in ('N', 'O') and g.bond(c, j) < 1.5]
                conj = any(g.aromatic(j) or g.multiple(j) for j in g.heavy(c) if g.s[j] == 'C')
                hydrogen[h] = Shift((8.0 if g.s[n[0]] == 'N' else 8.05) if n else (10.0 if conj else 9.7), 'class')
            else:
                double = [j for j, o in g.multiple(c, 'C') if 1.5 < o < 2.5]
                if double:
                    hydrogen[h] = _alkene_h(g, c, double[0], h)
                elif [j for j, o in g.multiple(c) if o > 2.5]:
                    hydrogen[h] = Shift(2.5, 'rough')
    return Prediction(carbon, hydrogen, tuple(g.s))


def of_molecule(molecule):
    from modules.compass.chemistry.editing import perceived_orders

    bonds = perceived_orders(molecule)
    return predict([a.symbol for a in molecule.atoms], [(i, j) for i, j, _ in bonds], [o for _, _, o in bonds],
                   [a.position for a in molecule.atoms])


HOW = {'table': 'по инкрементам', 'class': 'типичное значение класса', 'rough': 'грубая оценка'}


def lines(prediction, element):
    """«C1 128.37  # по инкрементам» lines (atoms 1-based; equal shifts of the H of one carbon on one line) for
    «Сравнить с экспериментом…» of Spectrum."""
    table = prediction.carbon if element == 'C' else prediction.hydrogen
    out = []
    groups = {}
    for atom, shift in sorted(table.items()):
        key = (round(shift.value, 2), shift.how)
        groups.setdefault(key, []).append(atom)
    for (value, how), atoms in sorted(groups.items(), key=lambda kv: -kv[0][0]):
        names = ' '.join(f'{prediction.symbols[a]}{a + 1}' for a in atoms)
        out.append(f'{names} {value:.2f}  # {tr(HOW[how])}')
    return '\n'.join(out)


def text(prediction):
    """The report of «Предсказать ЯМР…»: the carbons and the hydrogens from the highest shift down."""
    s = prediction.symbols
    out = [tr('¹³C, м.д. (CDCl₃):')]
    for atom, shift in sorted(prediction.carbon.items(), key=lambda kv: -kv[1].value):
        out.append(f'  C{atom + 1:<5d} {shift.value:7.1f}   ' + tr(HOW[shift.how]))
    out += ['', tr('¹H, м.д. (CDCl₃):')]
    by = {}
    for h, shift in prediction.hydrogen.items():
        by.setdefault((round(shift.value, 2), shift.how), []).append(h)
    for (value, how), atoms in sorted(by.items(), key=lambda kv: -kv[0][0]):
        names = ' '.join(f'{s[a]}{a + 1}' for a in sorted(atoms))
        out.append(f'  {names:<18s} {value:6.2f}   ' + tr(HOW[how]))
    out += ['', tr('Аддитивные инкременты (Pretsch; Грант — Пол; Паскуаль — Мейер — Симон). На сдвигах в CDCl₃ из '
                   'Fulmer и др. (2010) средняя ошибка «по инкрементам» — около 2 м.д. для ¹³C и 0,1 м.д. для ¹H; '
                   '«грубая оценка» (несколько групп на одном атоме, группа вне таблиц) может ошибаться на 10 м.д. и '
                   'больше. OH и NH не предсказываются. Чтобы сравнить с расчётом: Спектр → ЯМР → «Сравнить с '
                   'экспериментом…» → «по инкрементам (оценка)».')]
    return '\n'.join(out)


def csv_text(prediction):
    rows = ['atom,element,shift_ppm,method']
    for table in (prediction.carbon, prediction.hydrogen):
        for atom, shift in sorted(table.items()):
            rows.append(f'{atom + 1},{prediction.symbols[atom]},{shift.value:.2f},{shift.how}')
    return '\n'.join(rows) + '\n'
