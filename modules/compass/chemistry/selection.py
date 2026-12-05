"""Residues, chains and atom names of a structure (PDB) and the language of selection: «цепь A и остатки 10–50»,
«в 5 Å от лиганда», «остов», «вода», «не водороды» — and the same words of PyMOL («chain A and resi 10-50», «within 5
of ligand», «byres …»).

§1 THEORY
    A PDB file names each atom (columns 13–16), its residue (18–20), chain (22), residue number (23–26) and insertion
    code (27), and tells the standard residues (ATOM) from the others (HETATM: ligands, water, ions). PyMOL and VMD select
    atoms by an expression over these; the words here are those of PyMOL in Russian and in English:
      chain A B · цепь A                         resi 10-50 12 · остатки 10–50, остаток 12 (a number: the residue number)
      resn HOH ALA · остаток ALA, остатки HOH    name CA CB · атом CA         elem Fe · элемент Fe
      index 1-10 · номер 1–10 (from 1)           backbone · остов (N CA C O; nucleic acids P O5' C5' C4' C3' O3')
      sidechain · боковые цепи                   protein · белок      nucleic · нуклеиновые     water · вода
      ions · ионы (a residue of one atom of a metal or a halogen, not of a protein)
      ligand · лиганд, лиганды (HETATM — not water, not ions)    hydrogens · водороды   heavy · тяжёлые   metals · металлы
      selected · выделенные      all · все      none · ничего
      within 5 of X · в 5 Å от X (the atoms at most 5 Å from any atom of X, X included)
      byres X · остатки с X, целые остатки X (every atom of a residue that has an atom in X)
      and · и · &      or · или · ,  · |      not · не · !      ( )
    «and» binds tighter than «or»; «not» tighter than both; «within» and «byres» take what follows them up to the next
    «and»/«or» (as in PyMOL). A residue is (chain, number, insertion code, name). The words of residues select nothing in
    a structure without them (an XYZ) — said in the error.
§2 ALGORITHM
    A tokenizer (numbers, ranges 10-50 / 10–50, words, «Å», brackets), a recursive descent parser into a tree, its
    evaluation into a set of atom numbers; within — the distances to the atoms of X by blocks (numpy).
§4 SPECIFICATION
    AtomInfo (azimuth.core: name, residue, chain, number, insertion, hetero) — Molecule.residues; pdb_atoms(text) -> tuple of AtomInfo in the order of
    formats.read_pdb (its altLoc rule, its first model); select(text, molecule, info=None, selected=()) -> sorted list of
    atom numbers; ValueError for an expression not understood (the word said); carried(old, new) -> new with the
    residues of old (an edit); residues(info) -> {key: [atoms]};
    residue_of(info, atom) -> [atoms of its residue]; describe(info, atom) -> «A:Ala12 CA».
§7 TESTS tests/compass/test_selection.py — crambin (1CRN): chains, residue ranges, backbone, within, byres.
"""

import re
from dataclasses import replace

import numpy as np

from azimuth.core import AtomInfo
from azimuth.i18n import tr
from modules.compass.chemistry.formats import AMINO, NUCLEIC

WATER = {'HOH', 'WAT', 'SOL', 'H2O', 'DOD', 'TIP', 'TIP3', 'TIP4', 'SPC', 'T3P', 'T4P'}
ION_ELEMENTS = {'Li', 'Na', 'K', 'Rb', 'Cs', 'Be', 'Mg', 'Ca', 'Sr', 'Ba', 'Mn', 'Fe', 'Co', 'Ni', 'Cu', 'Zn', 'Cd',
                'Hg', 'Al', 'F', 'Cl', 'Br', 'I'}
METALS = {'Li', 'Be', 'Na', 'Mg', 'Al', 'K', 'Ca', 'Sc', 'Ti', 'V', 'Cr', 'Mn', 'Fe', 'Co', 'Ni', 'Cu', 'Zn', 'Ga', 'Rb',
          'Sr', 'Y', 'Zr', 'Nb', 'Mo', 'Tc', 'Ru', 'Rh', 'Pd', 'Ag', 'Cd', 'In', 'Sn', 'Cs', 'Ba', 'La', 'Ce', 'Pr',
          'Nd', 'Sm', 'Eu', 'Gd', 'Tb', 'Dy', 'Ho', 'Er', 'Tm', 'Yb', 'Lu', 'Hf', 'Ta', 'W', 'Re', 'Os', 'Ir', 'Pt',
          'Au', 'Hg', 'Tl', 'Pb', 'Bi', 'U'}
BACKBONE = {'N', 'CA', 'C', 'O', 'OXT', 'H', 'HA', 'H1', 'H2', 'H3'}
NUCLEIC_BACKBONE = {'P', 'OP1', 'OP2', 'O1P', 'O2P', "O5'", "C5'", "C4'", "C3'", "O3'"}


def pdb_atoms(text):
    """The AtomInfo of the atoms of a PDB file, in the order of formats.read_pdb."""
    out, alternate = [], {}
    for line in text.replace('\r', '').split('\n'):
        tag = line[:6].strip()
        if tag in ('ATOM', 'HETATM'):
            alt = line[16:17].strip()
            if alt:
                key = (line[21:27], line[17:20], line[12:16])
                if alternate.setdefault(key, alt) != alt:
                    continue
            number = line[22:26].strip()
            try:
                number = int(number)
            except ValueError:
                number = 0
            out.append(AtomInfo(line[12:16].strip(), line[17:20].strip(), line[21:22].strip(), number,
                                line[26:27].strip(), tag == 'HETATM'))
        elif tag in ('ENDMDL', 'END') and out:
            break
    return tuple(out)


def carried(old, new):
    """new with the residues of old when it has none: the same elements in order — atom by atom, else by the atom that
    stays where it was (an atom added or deleted elsewhere; the new ones get None) — as the own labels follow
    (viewer.remap_labels)."""
    if new is None or old is None or new.residues is not None or not old.residues or not new.atoms:
        return new
    if len(old.residues) != len(old.atoms):
        return new
    if [a.symbol for a in old.atoms] == [a.symbol for a in new.atoms]:
        return replace(new, residues=old.residues)
    place = {}
    for k, a in enumerate(old.atoms):
        place.setdefault((a.symbol, tuple(round(c, 5) for c in a.position)), k)
    found = [place.get((a.symbol, tuple(round(c, 5) for c in a.position))) for a in new.atoms]
    if all(k is None for k in found):
        return new
    return replace(new, residues=tuple(None if k is None else old.residues[k] for k in found))


def residues(info):
    """{residue key: [atom numbers]} in the order of the file."""
    out = {}
    for k, a in enumerate(info or ()):
        if a is not None:
            out.setdefault(a.key, []).append(k)
    return out


def residue_of(info, atom):
    """The atoms of the residue of atom (only atom when the structure has no residues)."""
    if not info or atom >= len(info) or info[atom] is None:
        return [atom]
    key = info[atom].key
    return [k for k, a in enumerate(info) if a is not None and a.key == key]


def describe(info, atom):
    """«A:Ala12 CA» — the residue and the name of an atom; '' without them."""
    if not info or atom >= len(info) or info[atom] is None:
        return ''
    a = info[atom]
    name = a.residue.capitalize() if a.residue.upper() in AMINO else a.residue
    return f'{a.chain + ":" if a.chain else ""}{name}{a.number}{a.insertion} {a.name}'.strip()


# -- the language ----------------------------------------------------------------------------------------------------

_TOKEN = re.compile(r"\s*(?:(?P<range>-?\d+\s*[-–—]\s*-?\d+)|(?P<number>-?\d+(?:[.,]\d+)?)|(?P<bracket>[()])|"
                    r"(?P<op>[&|!,])|(?P<word>[A-Za-zА-Яа-яЁё0-9_'*+.]+)|(?P<angstrom>Å))")

AND = {'and', 'и', '&'}
OR = {'or', 'или', '|', ','}
NOT = {'not', 'не', '!'}
FLAGS = {  # a word → the keyword it is (the words of one keyword in Russian and in English)
    'all': 'all', 'все': 'all', 'всё': 'all', 'none': 'none', 'ничего': 'none',
    'backbone': 'backbone', 'bb': 'backbone', 'остов': 'backbone',
    'sidechain': 'sidechain', 'sc': 'sidechain',
    'protein': 'protein', 'белок': 'protein', 'nucleic': 'nucleic', 'нуклеиновые': 'nucleic',
    'water': 'water', 'solvent': 'water', 'вода': 'water', 'воду': 'water', 'воды': 'water',
    'ions': 'ions', 'ion': 'ions', 'ионы': 'ions', 'ион': 'ions',
    'ligand': 'ligand', 'ligands': 'ligand', 'organic': 'ligand', 'лиганд': 'ligand', 'лиганды': 'ligand',
    'лиганда': 'ligand', 'лигандов': 'ligand', 'лигандам': 'ligand',
    'hydrogens': 'hydrogens', 'hydro': 'hydrogens', 'h.': 'hydrogens', 'водороды': 'hydrogens', 'водород': 'hydrogens',
    'водородов': 'hydrogens',
    'heavy': 'heavy', 'тяжёлые': 'heavy', 'тяжелые': 'heavy',
    'metals': 'metals', 'metal': 'metals', 'металлы': 'metals', 'металл': 'metals', 'металлов': 'metals',
    'selected': 'selected', 'sele': 'selected', 'выделенные': 'selected', 'выделенных': 'selected',
    'выделение': 'selected', 'выделенными': 'selected', 'выделенным': 'selected', 'выделенного': 'selected',
}
LISTS = {  # a word → the keyword that takes a list of values after it
    'chain': 'chain', 'c.': 'chain', 'цепь': 'chain', 'цепи': 'chain',
    'resi': 'resi', 'resid': 'resi', 'i.': 'resi',
    'resn': 'resn', 'r.': 'resn',
    'остаток': 'residue', 'остатки': 'residue', 'остатка': 'residue', 'остатков': 'residue',
    'name': 'name', 'n.': 'name', 'атом': 'name', 'атомы': 'name',
    'elem': 'elem', 'element': 'elem', 'e.': 'elem', 'элемент': 'elem', 'элементы': 'elem',
    'index': 'index', 'id': 'index', 'номер': 'index', 'номера': 'index', 'атомы№': 'index',
}
RESIDUE_WORDS = {'chain', 'resi', 'resn', 'residue', 'name', 'backbone', 'sidechain', 'protein', 'nucleic', 'water',
                 'ions', 'ligand'}
BYRES = {'byres', 'br.'}


class _Parser:
    def __init__(self, text):
        self.tokens = []
        pos = 0
        text = text.strip()
        while pos < len(text):
            found = _TOKEN.match(text, pos)
            if not found or found.end() == pos:
                raise ValueError(tr('не понятно: «{}»').format(text[pos:pos + 12]))
            kind = found.lastgroup
            value = found.group(kind).strip()
            self.tokens.append((kind, value))
            pos = found.end()
        self.k = 0

    def peek(self, offset=0):
        k = self.k + offset
        return self.tokens[k] if k < len(self.tokens) else (None, None)

    def word(self, offset=0):
        kind, value = self.peek(offset)
        return value.lower() if kind in ('word', 'op') else None

    def take(self):
        token = self.peek()
        self.k += 1
        return token

    def parse(self):
        if not self.tokens:
            raise ValueError(tr('пустое условие'))
        tree = self.disjunction()
        if self.k < len(self.tokens):
            raise ValueError(tr('не понятно: «{}»').format(self.peek()[1]))
        return tree

    def disjunction(self):
        parts = [self.conjunction()]
        while self.word() in OR:
            self.take()
            parts.append(self.conjunction())
        return parts[0] if len(parts) == 1 else ('or', parts)

    def conjunction(self):
        parts = [self.negation()]
        while True:
            if self.word() in AND:
                self.take()
                parts.append(self.negation())
            else:
                break
        return parts[0] if len(parts) == 1 else ('and', parts)

    def negation(self):
        if self.word() in NOT:
            self.take()
            return ('not', self.negation())
        return self.primary()

    def primary(self):
        kind, value = self.peek()
        if kind is None:
            raise ValueError(tr('условие оборвано'))
        if kind == 'bracket' and value == '(':
            self.take()
            tree = self.disjunction()
            if self.peek() != ('bracket', ')'):
                raise ValueError(tr('нет закрывающей скобки'))
            self.take()
            return tree
        word = value.lower()
        if word == 'within':  # within 5 of X
            self.take()
            distance = self.distance()
            if self.word() != 'of':
                raise ValueError(tr('после «within 5» нужно «of»'))
            self.take()
            return ('within', distance, self.negation())
        if word == 'в' and self.peek(1)[0] == 'number':  # в 5 Å от X
            self.take()
            distance = self.distance()
            if self.peek()[0] == 'angstrom' or self.word() in ('a', 'а', 'ангстрем', 'ангстремах'):
                self.take()
            if self.word() not in ('от', 'вокруг'):
                raise ValueError(tr('после «в 5 Å» нужно «от»'))
            self.take()
            return ('within', distance, self.negation())
        if word in BYRES:
            self.take()
            return ('byres', self.negation())
        if word in ('целые',) and self.word(1) in ('остатки',):
            self.take()
            self.take()
            return ('byres', self.negation())
        if word in ('остатки', 'остаток') and self.word(1) in ('с', 'со'):
            self.take()
            self.take()
            return ('byres', self.negation())
        if word in FLAGS:
            self.take()
            return (FLAGS[word],)
        if word in LISTS:
            self.take()
            values = self.values()
            if not values:
                raise ValueError(tr('после «{}» нужны значения').format(value))
            keyword = LISTS[word]
            if keyword == 'residue':  # numbers — residue numbers, names — residue names
                keyword = 'resi' if all(isinstance(v, tuple) for v in values) else 'resn'
            return (keyword, values)
        if word == 'боковые' and self.word(1) in ('цепи', 'цепь'):
            self.take()
            self.take()
            return ('sidechain',)
        raise ValueError(tr('не понятное слово «{}»').format(value))

    def _value_next(self):
        kind, value = self.peek(1)
        return kind in ('range', 'number') or (kind == 'word' and value.lower() not in set(FLAGS) | set(LISTS) | AND | OR
                                               | NOT | BYRES | {'within', 'в', 'целые', 'боковые'})

    def distance(self):
        kind, value = self.take()
        if kind != 'number':
            raise ValueError(tr('нужно расстояние в Å'))
        return float(value.replace(',', '.'))

    def values(self):
        """Numbers and ranges (as (low, high)), names (as strings) until a word of the language or a bracket."""
        out = []
        while True:
            kind, value = self.peek()
            if kind == 'range':
                low, high = re.split(r'(?<=\d)\s*[-–—]\s*', value)
                out.append((int(low), int(high)))
            elif kind == 'number' and re.fullmatch(r'-?\d+', value):
                out.append((int(value), int(value)))
            elif kind == 'word' and value.lower() not in AND | OR | NOT | set(FLAGS) | set(LISTS) | BYRES | {
                    'within', 'в', 'целые', 'боковые'}:
                for v in (v for v in value.split('+') if v):  # PyMOL: «resn ALA+GLY», «resi 1+3+5»
                    numbers = re.fullmatch(r'(-?\d+)(?:[-–—](-?\d+))?', v)
                    out.append((int(numbers[1]), int(numbers[2] or numbers[1])) if numbers else v)
            elif kind == 'op' and value == ',' and out and self._value_next():
                pass  # «остатки 10, 12, 20–25» — a list, not «or»
            else:
                return out
            self.take()


def _in(number, ranges):
    return any(low <= number <= high for low, high in ranges)


def select(text, molecule, info=None, selected=()):
    """The atoms (numbers from 0, sorted) of the expression. info — the AtomInfo of the atoms (or None)."""
    tree = _Parser(text).parse()
    n = len(molecule.atoms)
    symbols = [a.symbol for a in molecule.atoms]
    info = tuple(info) if info else ()
    has = bool(info) and len(info) == n
    xyz = np.array([a.position for a in molecule.atoms], dtype=float).reshape(-1, 3)
    groups = residues(info) if has else {}

    def need(word):
        if not has:
            raise ValueError(tr('в структуре нет остатков и цепей (она не из PDB) — «{}» не к чему применить').format(word))

    def each(test):
        return {k for k in range(n) if info[k] is not None and test(info[k])}

    def evaluate(node):
        kind = node[0]
        if kind == 'or':
            return set().union(*(evaluate(p) for p in node[1]))
        if kind == 'and':
            out = evaluate(node[1][0])
            for p in node[1][1:]:
                out &= evaluate(p)
            return out
        if kind == 'not':
            return set(range(n)) - evaluate(node[1])
        if kind == 'all':
            return set(range(n))
        if kind == 'none':
            return set()
        if kind == 'selected':
            return {k for k in selected if 0 <= k < n}
        if kind == 'hydrogens':
            return {k for k in range(n) if symbols[k] in ('H', 'D', 'T')}
        if kind == 'heavy':
            return {k for k in range(n) if symbols[k] not in ('H', 'D', 'T')}
        if kind == 'metals':
            return {k for k in range(n) if symbols[k] in METALS}
        if kind == 'elem':
            names = {str(v).capitalize() for v in node[1] if isinstance(v, str)}
            return {k for k in range(n) if symbols[k] in names}
        if kind == 'index':
            ranges = [v for v in node[1] if isinstance(v, tuple)]
            return {k for k in range(n) if _in(k + 1, ranges)}
        if kind == 'within':
            target = sorted(evaluate(node[2]))
            if not target:
                return set()
            out = set(target)
            centres = xyz[target]
            limit = node[1] ** 2
            for start in range(0, n, 4096):
                block = xyz[start:start + 4096]
                near = np.zeros(len(block), dtype=bool)
                for t in range(0, len(centres), 512):
                    d = ((block[:, None, :] - centres[None, t:t + 512, :]) ** 2).sum(axis=2)
                    near |= (d <= limit).any(axis=1)
                out.update(start + int(k) for k in np.nonzero(near)[0])
            return out
        if kind == 'byres':
            inner = evaluate(node[1])
            if not has:
                return inner
            keys = {info[k].key for k in inner if info[k] is not None}
            return {k for key in keys for k in groups[key]}
        need({'chain': 'цепь', 'resi': 'остатки', 'resn': 'остаток', 'name': 'атом', 'backbone': 'остов',
              'sidechain': 'боковые цепи', 'protein': 'белок', 'nucleic': 'нуклеиновые', 'water': 'вода',
              'ions': 'ионы', 'ligand': 'лиганд'}.get(kind, kind))
        if kind == 'chain':
            names = {str(v) if isinstance(v, str) else str(v[0]) for v in node[1]}
            return each(lambda a: a.chain in names or a.chain.upper() in {x.upper() for x in names})
        if kind == 'resi':
            ranges = [v for v in node[1] if isinstance(v, tuple)]
            return each(lambda a: _in(a.number, ranges))
        if kind == 'resn':
            names = {str(v).upper() for v in node[1] if isinstance(v, str)}
            return each(lambda a: a.residue.upper() in names)
        if kind == 'name':
            names = {str(v).upper() for v in node[1] if isinstance(v, str)}
            return each(lambda a: a.name.upper() in names)
        if kind == 'protein':
            return each(lambda a: a.residue.upper() in AMINO)
        if kind == 'nucleic':
            return each(lambda a: a.residue.upper() in NUCLEIC)
        if kind == 'backbone':
            return each(lambda a: (a.residue.upper() in AMINO and a.name.upper() in BACKBONE)
                        or (a.residue.upper() in NUCLEIC and a.name.upper() in NUCLEIC_BACKBONE))
        if kind == 'sidechain':
            return each(lambda a: a.residue.upper() in AMINO and a.name.upper() not in BACKBONE)
        if kind == 'water':
            return each(lambda a: a.residue.upper() in WATER)
        if kind == 'ions':
            return {k for k in each(lambda a: a.residue.upper() not in AMINO | WATER)
                    if symbols[k] in ION_ELEMENTS and len(groups[info[k].key]) == 1}
        if kind == 'ligand':
            ions = evaluate(('ions',))
            return {k for k in each(lambda a: a.hetero and a.residue.upper() not in WATER | AMINO)} - ions
        raise ValueError(tr('не понятно: «{}»').format(kind))

    return sorted(evaluate(tree))


EXAMPLES = ('цепь A и остатки 10–50', 'в 5 Å от лиганда', 'целые остатки в 4 Å от лиганда', 'остов', 'вода',
            'белок и не водороды', 'остаток HOH или ионы', 'атом CA', 'элемент Fe', 'номер 1–20',
            'chain A and resi 10-50', 'byres within 5 of ligand')
