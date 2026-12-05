"""The protonation states of a structure at a given pH: its ionizable groups, their typical pKa, which of them gain or
lose a proton at that pH, and the structure with those protons put on and taken off.

§1 THEORY
    A group of pKa (of its acid form) is half protonated at pH = pKa (Henderson–Hasselbalch: [A⁻]/[HA] = 10^(pH−pKa));
    below its pKa it keeps the proton, above it loses it — at pH 7.4 a carboxylic acid (pKa ≈ 4) is a carboxylate, an
    aliphatic amine (pKa of the ammonium ≈ 10.6) an ammonium, a pyridine (5.2) neutral. The pKa here are the typical
    values of the groups in water (the tables of Lange's Handbook, 15th ed., 8.2; Williams' compilation; for the side
    chains of proteins the values of Thurlkill et al., Protein Sci. 15, 1214 (2006) — Asp 3.9, Glu 4.3, His 6.5, Cys 8.6,
    Tyr 9.8, Lys 10.4, Arg 12.3): the neighbours of a group shift its pKa by units (an electron-withdrawing group, a
    charge nearby, a buried site of a protein), so a group within PKA_MARGIN of the pH is flagged as uncertain — compute
    its pKa (Сектант: pKa) for such a case. This is what Dimorphite-DL and Open Babel (-p) do with their tables of
    patterns.
§2 ALGORITHM
    The graph of the structure with its bond orders (those it has, else editing.perceived_orders); a group is found on
    its heavy atom (the one that gains or loses the proton) by its element, its hydrogens, its neighbours and bond
    orders: carboxylic acid / carboxylate (O of C(=O)O), phenol / phenolate (O on an aromatic C), thiol / thiolate,
    phosphate (O of P(=O)O; the first 2.1, a second on a P already charged 7.2), sulfonic acid (O of S(=O)(=O)O), amine /
    ammonium (sp³ N with C and H only, not on a carbonyl, sulfonyl or aromatic C — primary 10.6, secondary 10.7,
    tertiary 9.8; on an aromatic C — anilinium 4.6), amidine / guanidine (the =N of C(=N)N, 12.4 / 13.6), pyridine
    (aromatic N of a six-membered ring, no H, 5.2), imidazole (the N without H of a five-membered ring C–N–C–N(H), 7.0;
    histidine 6.5). The target state of each: protonated when pH < pKa. The changes: the protons put on first
    (structure_check.protonate — the H outward of its atom, its index appended), then the protons taken off at once
    (the last H of each atom), the charge changed by their difference.
§4 SPECIFICATION
    Group(atom, kind, pka, protonated (now)), Plan(groups, ph, add (atoms), remove (atoms), charge (the change));
    groups(molecule, residues=None) -> [Group]; plan(molecule, ph, residues=None) -> Plan; apply(molecule, plan) ->
    the structure; text(molecule, plan) -> the report.
§7 TESTS tests/compass/test_protonation.py — glycine (zwitterion at 7.4, cation at 1, anion at 12), acetic acid,
    phenol, pyridine, methylamine, guanidine, imidazole, a phosphate; the charge.
"""

from collections import deque
from dataclasses import dataclass

from azimuth.i18n import tr

PKA_MARGIN = 1.0
NAMES = {
    'carboxyl': 'карбоксильная группа', 'phenol': 'фенол', 'thiol': 'тиол', 'thiophenol': 'тиофенол',
    'phosphate': 'фосфат', 'phosphate2': 'фосфат (вторая ступень)', 'sulfonic': 'сульфокислота',
    'amine1': 'первичный амин', 'amine2': 'вторичный амин', 'amine3': 'третичный амин', 'aniline': 'анилин',
    'amidine': 'амидин', 'guanidine': 'гуанидин', 'pyridine': 'пиридин', 'imidazole': 'имидазол',
}
PHOSPHATE = (2.1, 7.2, 12.3)  # the steps of H3PO4
PKA = {'carboxyl': 4.2, 'phenol': 10.0, 'thiol': 8.3, 'thiophenol': 6.6, 'phosphate': 2.1, 'phosphate2': 7.2,
       'sulfonic': -1.0, 'amine1': 10.6, 'amine2': 10.7, 'amine3': 9.8, 'aniline': 4.6, 'amidine': 12.4,
       'guanidine': 13.6, 'pyridine': 5.2, 'imidazole': 7.0}
RESIDUE_PKA = {('ASP', 'carboxyl'): 3.9, ('GLU', 'carboxyl'): 4.3, ('HIS', 'imidazole'): 6.5,
               ('CYS', 'thiol'): 8.6, ('TYR', 'phenol'): 9.8, ('LYS', 'amine1'): 10.4, ('ARG', 'guanidine'): 12.3}


@dataclass(frozen=True)
class Group:
    atom: int
    kind: str
    pka: float
    protonated: bool

    @property
    def name(self):
        return NAMES[self.kind]


@dataclass(frozen=True)
class Plan:
    groups: tuple
    ph: float
    add: tuple
    remove: tuple

    @property
    def charge(self):
        return len(self.add) - len(self.remove)


class _Graph:
    def __init__(self, molecule):
        from modules.compass.chemistry.editing import perceived_orders

        self.symbols = [a.symbol for a in molecule.atoms]
        self.xyz = [a.position for a in molecule.atoms]
        n = len(self.symbols)
        self.near = [[] for _ in range(n)]
        self.order = {}
        for i, j, o in perceived_orders(molecule):
            self.near[i].append(j)
            self.near[j].append(i)
            self.order[(min(i, j), max(i, j))] = float(o)

    def bond(self, i, j):
        return self.order.get((min(i, j), max(i, j)), 0.0)

    def hydrogens(self, i):
        return [j for j in self.near[i] if self.symbols[j] in ('H', 'D')]

    def heavy(self, i):
        return [j for j in self.near[i] if self.symbols[j] not in ('H', 'D')]

    def aromatic(self, i):
        return self.ring_size(i) in (5, 6) and self._conjugated_ring(i)

    def multiple(self, i):
        return any(self.bond(i, j) >= 1.5 for j in self.near[i])

    def ring_size(self, i, limit=8):
        """The smallest ring through atom i (0 when none of at most limit atoms)."""
        best = 0
        for start in self.heavy(i):
            seen = {start: 1}
            queue = deque([start])
            while queue:
                a = queue.popleft()
                if seen[a] >= limit:
                    continue
                for b in self.heavy(a):
                    if b == i and a != start:
                        size = seen[a] + 1
                        best = size if not best or size < best else best
                    elif b != i and b not in seen:
                        seen[b] = seen[a] + 1
                        queue.append(b)
        return best

    def _ring_atoms(self, i, limit=6):
        """The atoms of the smallest ring through i (a path back to it), or []."""
        for start in self.heavy(i):
            parent = {start: None}
            queue = deque([start])
            while queue:
                a = queue.popleft()
                for b in self.heavy(a):
                    if b == i and a != start:
                        path = [a]
                        while parent[path[-1]] is not None:
                            path.append(parent[path[-1]])
                        if len(path) + 1 <= limit:
                            return [i] + path[::-1]
                    elif b != i and b not in parent:
                        parent[b] = a
                        queue.append(b)
        return []

    def _conjugated_ring(self, i):
        """An aromatic ring by its geometry (the bond orders of a charged ring are guessed badly): a flat ring of five
        or six atoms, each C with three neighbours, each N with at most three, O and S with two."""
        import numpy as np

        ring = self._ring_atoms(i)
        if len(ring) not in (5, 6):
            return False
        limits = {'C': 3, 'N': 3, 'O': 2, 'S': 2}
        if any(self.symbols[a] not in limits or len(self.near[a]) > limits[self.symbols[a]]
               or (self.symbols[a] == 'C' and len(self.near[a]) != 3) for a in ring):
            return False
        points = np.array([self.xyz[a] for a in ring], dtype=float)
        centred = points - points.mean(axis=0)
        # a ring of sp² atoms is flat; a drawn (or built from SMILES) one may be bent by tenths of an ångström
        return float(np.linalg.svd(centred, compute_uv=False)[-1]) / np.sqrt(len(ring)) < 0.3

    def double_partner(self, i, symbols):
        return next((j for j in self.near[i] if self.bond(i, j) >= 1.9 and self.symbols[j] in symbols), None)


def _residue(residues, atom):
    if residues and atom < len(residues) and residues[atom] is not None:
        return residues[atom].residue.upper()
    return ''


def groups(molecule, residues=None):
    """The ionizable groups of the structure with their typical pKa and present state."""
    g = _Graph(molecule)
    found = []
    phosphates = {}  # P -> [(O, protonated)]: the steps given after (§2)
    for i, symbol in enumerate(g.symbols):
        hs, heavy = g.hydrogens(i), g.heavy(i)
        kind, protonated = None, None
        if symbol == 'O' and len(heavy) == 1 and len(g.near[i]) <= 2 and g.bond(i, heavy[0]) < 1.9:
            c = heavy[0]
            protonated = bool(hs)
            if g.symbols[c] == 'C' and g.double_partner(c, ('O', 'S')) is not None:
                kind = 'carboxyl'
            elif g.symbols[c] == 'C' and any(g.symbols[o] == 'O' and o != i and len(g.near[o]) == 1
                                             for o in g.near[c]) and not hs:
                kind = 'carboxyl'  # a carboxylate drawn with both C–O single
            elif g.symbols[c] == 'C' and g.aromatic(c):
                kind = 'phenol'
            elif g.symbols[c] == 'P':
                if protonated or len(g.near[i]) == 1:
                    phosphates.setdefault(c, []).append((i, protonated))
                continue
            elif g.symbols[c] == 'S' and sum(1 for o in g.near[c] if g.symbols[o] == 'O' and g.bond(c, o) >= 1.9) >= 2:
                kind = 'sulfonic'
            if kind is not None and not protonated and len(g.near[i]) != 1:
                kind = None
        elif symbol == 'S' and len(heavy) == 1 and len(g.near[i]) <= 2 and g.bond(i, heavy[0]) < 1.9 \
                and g.symbols[heavy[0]] == 'C':
            kind = 'thiophenol' if g.aromatic(heavy[0]) else 'thiol'
            protonated = bool(hs)
        elif symbol == 'N':
            kind, protonated = _nitrogen(g, i, hs, heavy)
        if kind is None:
            continue
        pka = RESIDUE_PKA.get((_residue(residues, i), kind), PKA[kind])
        found.append(Group(i, kind, pka, bool(protonated)))
    for oxygens in phosphates.values():  # the O that lost their protons took the first steps, the others the next
        ordered = sorted(oxygens, key=lambda t: t[1])
        for step, (o, protonated) in enumerate(ordered):
            pka = PHOSPHATE[min(step, len(PHOSPHATE) - 1)]
            found.append(Group(o, 'phosphate' if step == 0 else 'phosphate2', pka, bool(protonated)))
    return sorted(found, key=lambda x: x.atom)


def _nitrogen(g, i, hs, heavy):
    n = len(g.near[i])
    single = all(g.bond(i, j) < 1.4 for j in g.near[i])
    if single and n in (3, 4) and not g.aromatic(i):
        # sp³: not an amide, a sulfonamide, an N on a C=N (amidine — below) or an N–N, N–O
        for j in heavy:
            if g.symbols[j] != 'C':
                return None, None
            if g.double_partner(j, ('O', 'S')) is not None:
                return None, None
            if g.double_partner(j, ('N',)) is not None:
                return None, None
        if any(g.aromatic(j) for j in heavy):
            return ('aniline', n == 4) if len(heavy) < 4 else (None, None)
        return {1: 'amine1', 2: 'amine2', 3: 'amine3'}.get(len(heavy)), n == 4
    partner = g.double_partner(i, ('C',))
    if partner is not None and n in (1, 2, 3) and not g.aromatic(i):
        nitrogens = [k for k in g.near[partner] if k != i and g.symbols[k] == 'N' and g.bond(partner, k) < 1.4]
        if nitrogens and n in (2, 3) and not any(g.double_partner(k, ('O', 'S')) is not None
                                                  for k in g.heavy(partner)):
            return ('guanidine' if len(nitrogens) >= 2 else 'amidine'), n == 3  # C=N⁺H₂ — the amidinium
        return None, None
    if g.aromatic(i):
        size = g.ring_size(i)
        if size == 6 and len(heavy) == 2:
            return 'pyridine', bool(hs)
        if size == 5 and len(heavy) == 2:
            ring = g._ring_atoms(i, 5)
            others = [k for k in ring if k != i and g.symbols[k] == 'N']
            if len(others) == 1 and (g.hydrogens(others[0]) or hs):
                if hs and g.hydrogens(others[0]) and i > others[0]:
                    return 'imidazole', True  # imidazolium: both N carry an H — told once, on the later N
                if not hs:
                    return 'imidazole', False
    return None, None


def plan(molecule, ph, residues=None):
    found = groups(molecule, residues)
    add, remove = [], []
    for group in found:
        wanted = ph < group.pka
        if wanted and not group.protonated:
            add.append(group.atom)
        elif not wanted and group.protonated:
            remove.append(group.atom)
    return Plan(tuple(found), float(ph), tuple(add), tuple(remove))


def apply(molecule, plan_):
    """The structure with the protons of the plan put on, then taken off (residues and labels follow by place)."""
    from modules.compass.chemistry import structure_check as sc
    from modules.compass.chemistry.editing import delete_atoms

    result = molecule
    for atom in plan_.add:
        result, _ = sc.protonate(result, atom)
    g = _Graph(result)
    gone = []
    for atom in plan_.remove:
        hs = [h for h in g.hydrogens(atom) if h not in gone]
        if hs:
            gone.append(max(hs))
    if gone:
        kept_bonds = result.bonds
        result = delete_atoms(result, gone)
        if kept_bonds is None:
            from azimuth.core import Molecule

            result = Molecule(result.title, result.atoms, None)
    return result


def text(molecule, plan_):
    symbols = [a.symbol for a in molecule.atoms]
    lines = [tr('Ионизуемые группы при pH {:.1f} (типичные pKa групп в воде):').format(plan_.ph)]
    if not plan_.groups:
        lines.append(tr('  нет'))
    for group in plan_.groups:
        target = plan_.ph < group.pka
        state = tr('протонирована') if target else tr('депротонирована')
        change = ''
        if group.atom in plan_.add:
            change = tr(' (+H)')
        elif group.atom in plan_.remove:
            change = tr(' (−H)')
        doubt = tr(' — близко к pH, состояние неочевидно') if abs(plan_.ph - group.pka) < PKA_MARGIN else ''
        lines.append(f'  {symbols[group.atom]}{group.atom + 1}: {tr(group.name)}, pKa {group.pka:.1f} — {state}{change}'
                     f'{doubt}')
    lines.append('')
    lines.append(tr('Протонов добавить: {}, снять: {}; заряд меняется на {:+d}.').format(
        len(plan_.add), len(plan_.remove), plan_.charge))
    return '\n'.join(lines)
