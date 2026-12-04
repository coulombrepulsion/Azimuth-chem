"""Nucleic acids built from a sequence: «Правка → Построить нуклеиновую кислоту…» — DNA as the B form, RNA as the A
form, one strand or the double helix with its complementary strand.

§1 PURPOSE
    A piece of DNA or RNA for a first look at the grooves and the stacking, the Watson–Crick pairs, or a start for a
    calculation (a pair of bases, a short duplex), as the peptides of peptide.py.
§2 ALGORITHM
    1. The geometry comes from two crystal structures (tools/nucleic_templates.py, nucleic_templates.json): B-DNA of
       1BNA, A-RNA of 1SDR — the mean helical step of the crystal (a turn of 34.7° and a rise of 3.32 Å along the screw
       axis for B-DNA, 33.4° and 2.70 Å for A-RNA); one sugar-phosphate unit for every nucleotide (as in the fibre
       models of Arnott), its O3′ set so that the joint O3′–P to the next one is 1.60 Å; the two bases of a pair of
       every kind in the frame of the pair, moved a little as rigid bodies so that the hydrogen bonds of the pair are
       2.90 Å, their glycosidic N sits on the C1′ of the unit and no base comes nearer than 3.2 Å to the bases of the
       pairs next to it (3.5 Å to the backbone).
    2. Pair i is the template of its kind and the unit of each strand (the second one turned by the dyad of the pair,
       180° about its y) moved by the step i times (X₀ = 1, X_{i+1} = X_i · step): the first strand 5′ → 3′ in the
       order of the sequence, the second one antiparallel; a single strand — the first nucleotides only. The 5′ ends
       keep no phosphate (5′-OH), the 3′ ends end in 3′-OH.
    3. The hydrogens by ideal geometry from the heavy atoms (_HYDROGENS: the atom, its neighbours, the kind): an
       aromatic C–H or N–H on the bisector outside the ring (1.08 / 1.01 Å); an amino group NH₂ flat in the plane of
       the base, its two H at 120°; an sp³ CH (the opposite of its three neighbours), CH₂ (tetrahedral, 1.09 Å), the
       methyl of thymine staggered; an O–H (0.96 Å) at 109.5° to its C, anti to a neighbour of that C. The phosphates
       are neutral (an H on OP1) or charged (−1 each), as chosen.
    4. The hydrogens settled by the simple field of «Выровнять геометрию» (cleanup.py), the heavy atoms kept.
§4 SPECIFICATION
    KINDS = {'dna': …, 'rna': …}; MAX_LENGTH; clean_sequence(text, kind) -> str; complement(sequence, kind) -> str;
    build(sequence, kind='dna', double=True, neutral=True, relax=True) -> Built(molecule, charge, pairs); ValueError
    for a letter that is not a base of the kind (T in RNA, U in DNA), fewer than 1 or more than MAX_LENGTH bases.
§7 TESTS tests/compass/test_nucleic.py — the formulas, the O3′–P bonds between neighbours, no atoms too near, the
    C1′–C1′ of a pair and its hydrogen bonds, the helical repeat.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from azimuth.core import Atom, Molecule
from azimuth.i18n import tr

MAX_LENGTH = 28  # 67 atoms a pair with the hydrogens: a double helix of 28 pairs keeps under core.MAX_ATOMS (2000)
TEMPLATES = Path(__file__).with_name('nucleic_templates.json')
RELAX_STEPS = 1500
KINDS = {'dna': ('B-DNA', 'ACGT', {'A': 'T', 'T': 'A', 'G': 'C', 'C': 'G'}, 'ДНК (B-форма)'),
         'rna': ('A-RNA', 'ACGU', {'A': 'U', 'U': 'A', 'G': 'C', 'C': 'G'}, 'РНК (A-форма)')}
PHOSPHATE = ('P', 'OP1', 'OP2')
DYAD = np.diag([-1.0, 1.0, -1.0])  # the twofold axis of a pair (y of its frame)
CH, NH, OH = 1.08, 1.01, 0.96
SP3 = 1.09

# (H, the atom it is on, the neighbours that place it, how) — the names of the PDB; 'ring' an aromatic C–H or N–H,
# 'amino' the two H of NH₂ (the neighbour of N, then the atom that sets the plane), 'ch' sp³ CH, 'ch2' sp³ CH₂ (two
# names), 'methyl' (three names; the neighbour, then the atom it is staggered to)
_SUGAR = [("H1'", "C1'", ("O4'", "C2'", 'N*'), 'ch'), ("H3'", "C3'", ("C4'", "O3'", "C2'"), 'ch'),
          ("H4'", "C4'", ("C5'", "C3'", "O4'"), 'ch'), (("H5'", "H5''"), "C5'", ("O5'", "C4'"), 'ch2')]
_DNA_SUGAR = [(("H2'", "H2''"), "C2'", ("C3'", "C1'"), 'ch2')]
_RNA_SUGAR = [("H2'", "C2'", ("C3'", "C1'", "O2'"), 'ch'), ("HO2'", "O2'", ("C2'", "C1'"), 'oh')]
_BASES = {
    'A': [('H8', 'C8', ('N7', 'N9'), 'ring'), ('H2', 'C2', ('N1', 'N3'), 'ring'),
          (('H61', 'H62'), 'N6', ('C6', 'N1'), 'amino')],
    'G': [('H8', 'C8', ('N7', 'N9'), 'ring'), ('H1', 'N1', ('C2', 'C6'), 'ring'),
          (('H21', 'H22'), 'N2', ('C2', 'N1'), 'amino')],
    'C': [('H5', 'C5', ('C4', 'C6'), 'ring'), ('H6', 'C6', ('C5', 'N1'), 'ring'),
          (('H41', 'H42'), 'N4', ('C4', 'N3'), 'amino')],
    'T': [('H6', 'C6', ('C5', 'N1'), 'ring'), ('H3', 'N3', ('C2', 'C4'), 'ring'),
          (('H71', 'H72', 'H73'), 'C7', ('C5', 'C4'), 'methyl')],
    'U': [('H5', 'C5', ('C4', 'C6'), 'ring'), ('H6', 'C6', ('C5', 'N1'), 'ring'), ('H3', 'N3', ('C2', 'C4'), 'ring')],
}


# the bonds of a nucleotide by the names of its atoms (2 — a C=O of a base); the bond O3′(i)–P(i + 1) joins them
_BACKBONE = [('P', 'OP1'), ('P', 'OP2'), ('P', "O5'"), ("O5'", "C5'"), ("C5'", "C4'"), ("C4'", "O4'"), ("C4'", "C3'"),
             ("C3'", "O3'"), ("C3'", "C2'"), ("C2'", "C1'"), ("C1'", "O4'"), ("C2'", "O2'")]
_RINGS = {
    'A': [('N9', 'C8'), ('C8', 'N7'), ('N7', 'C5'), ('C5', 'C6'), ('C6', 'N6'), ('C6', 'N1'), ('N1', 'C2'),
          ('C2', 'N3'), ('N3', 'C4'), ('C4', 'C5'), ('C4', 'N9')],
    'G': [('N9', 'C8'), ('C8', 'N7'), ('N7', 'C5'), ('C5', 'C6'), ('C6', 'O6', 2), ('C6', 'N1'), ('N1', 'C2'),
          ('C2', 'N2'), ('C2', 'N3'), ('N3', 'C4'), ('C4', 'C5'), ('C4', 'N9')],
    'C': [('N1', 'C2'), ('C2', 'O2', 2), ('C2', 'N3'), ('N3', 'C4'), ('C4', 'N4'), ('C4', 'C5'), ('C5', 'C6'),
          ('C6', 'N1')],
    'T': [('N1', 'C2'), ('C2', 'O2', 2), ('C2', 'N3'), ('N3', 'C4'), ('C4', 'O4', 2), ('C4', 'C5'), ('C5', 'C7'),
          ('C5', 'C6'), ('C6', 'N1')],
    'U': [('N1', 'C2'), ('C2', 'O2', 2), ('C2', 'N3'), ('N3', 'C4'), ('C4', 'O4', 2), ('C4', 'C5'), ('C5', 'C6'),
          ('C6', 'N1')],
}


@dataclass(frozen=True)
class Built:
    molecule: Molecule
    charge: int
    pairs: int  # base pairs (0 for a single strand)


_DATA = {}


def _templates():
    if not _DATA:
        _DATA.update(json.loads(TEMPLATES.read_text(encoding='utf-8')))
    return _DATA


def clean_sequence(text, kind='dna'):
    if kind not in KINDS:
        raise ValueError(kind)
    letters = KINDS[kind][1]
    # spaces, digits (numbering, 5′ and 3′), dashes and primes are skipped
    sequence = ''.join(ch for ch in str(text).upper() if not ch.isspace() and not ch.isdigit() and ch not in '-–—\'′')
    wrong = sorted({ch for ch in sequence if ch not in letters})
    if wrong:
        raise ValueError(tr('Не основание {}: {} — допустимы {}.').format(
            tr('ДНК') if kind == 'dna' else tr('РНК'), ', '.join(wrong), ', '.join(letters)))
    if not 1 <= len(sequence) <= MAX_LENGTH:
        raise ValueError(tr('Нужно от 1 до {} оснований.').format(MAX_LENGTH))
    return sequence


def complement(sequence, kind='dna'):
    """The complementary strand 5′ → 3′."""
    pairs = KINDS[kind][2]
    return ''.join(pairs[ch] for ch in reversed(sequence))


def _unit(v):
    return v / np.linalg.norm(v)


def _hydrogens(atoms, base, rna, ends):
    """{name: xyz} of the H of one nucleotide (atoms {name: xyz}); ends — 'five' / 'three' for its free ends."""
    out = {}
    glyco = 'N9' if base in 'AG' else 'N1'
    rules = _SUGAR + (_RNA_SUGAR if rna else _DNA_SUGAR) + _BASES[base]
    for names, on, near, how in rules:
        near = tuple(glyco if n == 'N*' else n for n in near)
        if on not in atoms or any(n not in atoms for n in near):
            continue
        c = atoms[on]
        u = [_unit(atoms[n] - c) for n in near]
        if how == 'ring':
            out[names] = c + (CH if on.startswith('C') else NH) * _unit(-(u[0] + u[1]))
        elif how == 'ch':
            out[names] = c + SP3 * _unit(-(u[0] + u[1] + u[2]))
        elif how == 'ch2':
            bisector = _unit(-(u[0] + u[1]))
            normal = _unit(np.cross(u[0], u[1]))
            half = np.radians(109.47 / 2)
            for name, sign in zip(names, (1, -1)):
                out[name] = c + SP3 * (np.cos(half) * bisector + sign * np.sin(half) * normal)
        elif how == 'amino':  # flat: at 120° to the bond to the ring, in the plane of the bond and its neighbour
            bond = u[0]
            side = _unit(atoms[near[1]] - atoms[near[0]])
            side = _unit(side - np.dot(side, bond) * bond)
            for name, sign in zip(names, (1, -1)):
                out[name] = c + NH * (np.cos(np.radians(120)) * bond + sign * np.sin(np.radians(120)) * side)
        elif how == 'methyl':
            out.update(_tetrahedral(c, atoms[near[0]], atoms[near[1]], names, SP3))
        elif how == 'oh':
            out[names] = _hydroxyl(c, atoms[near[0]], atoms[near[1]])
    if 'five' in ends and "O5'" in atoms:
        out["HO5'"] = _hydroxyl(atoms["O5'"], atoms["C5'"], atoms["C4'"])
    if 'three' in ends and "O3'" in atoms:
        out["HO3'"] = _hydroxyl(atoms["O3'"], atoms["C3'"], atoms["C4'"])
    return out


def _hydroxyl(o, c, far, length=OH):
    """An H on O bonded to c, at 109.5° to O–c, anti to far across the bond (the dihedral H–O–c–far 180°)."""
    return list(_tetrahedral(o, c, far, ('H',), length).values())[0]


def _tetrahedral(centre, neighbour, far, names, length):
    """H on centre at 109.47° to centre–neighbour, the first anti to far (dihedral 180°), the others at ±120°."""
    axis = _unit(centre - neighbour)
    ref = far - neighbour
    ref = _unit(ref - np.dot(ref, axis) * axis)
    other = np.cross(axis, ref)
    out = {}
    cos_t, sin_t = np.cos(np.radians(180 - 109.47)), np.sin(np.radians(180 - 109.47))
    for name, turn in zip(names, (180.0, 60.0, -60.0)):
        t = np.radians(turn)
        out[name] = centre + length * (cos_t * axis + sin_t * (np.cos(t) * ref + np.sin(t) * other))
    return out


def build(sequence, kind='dna', double=True, neutral=True, relax=True):
    sequence = clean_sequence(sequence, kind)
    form, _, pairs_of, name = KINDS[kind]
    data = _templates()[form]
    rotation = np.array(data['step']['rotation'])
    shift = np.array(data['step']['shift'])
    n = len(sequence)
    frames, r, t = [], np.eye(3), np.zeros(3)
    for _ in range(n):
        frames.append((r, t))
        t = t + r @ shift
        r = r @ rotation
    unit = {a[0]: np.array(a[1:4]) for a in data['backbone']}
    places = {'first': unit, 'second': {name: DYAD @ xyz for name, xyz in unit.items()}}
    first, second = [], []
    for i, letter in enumerate(sequence):
        pair = data['pairs'][letter + pairs_of[letter]]
        r, t = frames[i]
        for side, into in (('first', first), ('second', second)):
            atoms = {name: xyz for name, xyz in places[side].items()}
            atoms.update({a[0]: np.array(a[1:4]) for a in pair[side] if a[0] != "C1'"})
            into.append({name: r @ xyz + t for name, xyz in atoms.items()})
    strands = [(sequence, first)]
    if double:
        strands.append((complement(sequence, kind), list(reversed(second))))  # 5′ → 3′: from the last pair
    atoms, phosphates, bonds = [], 0, []
    for letters, residues in strands:
        previous_o3 = None
        for k, (letter, residue) in enumerate(zip(letters, residues)):
            residue = dict(residue)
            if k == 0:
                for p in PHOSPHATE:
                    residue.pop(p, None)
            else:
                phosphates += 1
            ends = ('five',) * (k == 0) + ('three',) * (k == len(letters) - 1)
            h = _hydrogens(residue, letter, kind == 'rna', ends)
            if k and neutral:
                h['HOP1'] = _hydroxyl(residue['OP1'], residue['P'], residue["O5'"])
            index = {}
            for atom, xyz in list(residue.items()) + list(h.items()):
                symbol = 'H' if atom.startswith('H') else atom[0]
                index[atom] = len(atoms)
                atoms.append(Atom(symbol, *(round(float(v), 4) for v in xyz)))
            glyco = 'N9' if letter in 'AG' else 'N1'
            for bond in _BACKBONE + [("C1'", glyco)] + _RINGS[letter]:
                a, b, order = (bond + (1,))[:3]
                if a in index and b in index:
                    bonds.append((index[a], index[b], order))
            for hydrogen in h:
                bonds.append((index[hydrogen], index[_carrier(hydrogen, letter)], 1))
            if previous_o3 is not None and 'P' in index:
                bonds.append((previous_o3, index['P'], 1))
            previous_o3 = index["O3'"]
    strand_text = sequence if not double else f'{sequence}/{complement(sequence, kind)}'
    molecule = Molecule(f"{tr(name)} 5′-{strand_text}-3′", tuple(atoms), tuple(bonds))
    if relax:
        molecule = _mend(molecule)
    return Built(molecule, 0 if neutral else -phosphates, n if double else 0)


def _carrier(hydrogen, letter):
    """The atom an H of the PDB names is on."""
    special = {"HO5'": "O5'", "HO3'": "O3'", "HO2'": "O2'", 'HOP1': 'OP1', "H5''": "C5'", "H2''": "C2'",
               'H61': 'N6', 'H62': 'N6', 'H21': 'N2', 'H22': 'N2', 'H41': 'N4', 'H42': 'N4', 'H71': 'C7', 'H72': 'C7',
               'H73': 'C7'}
    if hydrogen in special:
        return special[hydrogen]
    return 'C' + hydrogen[1:] if hydrogen.endswith("'") else ('N' + hydrogen[1:] if hydrogen in ('H1', 'H3')
                                                               else 'C' + hydrogen[1:])


def _mend(molecule):
    """§2.4: the hydrogens settled by the simple field (cleanup.py) — the heavy atoms stay where the templates put
    them (an amino H of a G and the imino H of the G of the other strand at a CpG step came to 1.6 Å, an H2″ and the
    H8 of the next purine to 1.8 Å)."""
    from modules.compass.chemistry.cleanup import clean

    hydrogens = [i for i, atom in enumerate(molecule.atoms) if atom.symbol == 'H']
    return Molecule(molecule.title, clean(molecule, hydrogens, steps=RELAX_STEPS, method='lbfgs')[0].atoms,
                    molecule.bonds)
