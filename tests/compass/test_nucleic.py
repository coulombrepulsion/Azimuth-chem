"""Nucleic acids from a sequence: modules/compass/chemistry/nucleic.py (the templates: tools/nucleic_templates.py).

Oracles: the molecular formulas of the nucleosides and of the dinucleoside phosphates (dA C10H13N5O3, rG C10H13N5O5,
dApdA C20H25N10O8P — the nucleosides minus one water per phosphodiester, plus H3PO4); a charge of −1 a phosphate;
the geometry of the crystals the templates come from (1BNA, 1SDR) and of the fibre models: O3′–P 1.60 Å, the
Watson–Crick hydrogen bonds N···N, N···O 2.8–3.0 Å (two in A·T, three in G·C), C1′–C1′ of a pair 10.3–10.8 Å, about
10 pairs a turn of B-DNA (a turn of 36° ± 2, a rise of 3.3–3.4 Å) and 11 of A-RNA (33° ± 2, 2.6–2.9 Å); no atoms
nearer than they may be (heavy atoms more than three bonds apart ≥ 2.8 Å, H ≥ 1.75 Å).
"""

import json
from collections import Counter

import numpy as np
import pytest

from modules.compass.chemistry import nucleic


def formula(molecule):
    count = Counter(a.symbol for a in molecule.atoms)
    return ''.join(f'{e}{count[e] if count[e] > 1 else ""}' for e in 'CHNOP' if count[e])


def geometry(molecule):
    xyz = np.array([[a.x, a.y, a.z] for a in molecule.atoms])
    symbols = [a.symbol for a in molecule.atoms]
    neighbours = {i: set() for i in range(len(symbols))}
    for i, j, _ in molecule.bonds:
        neighbours[i].add(j)
        neighbours[j].add(i)
    return xyz, symbols, neighbours


@pytest.mark.parametrize('sequence, kind, double, expected', [
    ('A', 'dna', False, 'C10H13N5O3'),
    ('G', 'rna', False, 'C10H13N5O5'),
    ('AA', 'dna', False, 'C20H25N10O8P'),
    ('AA', 'rna', False, 'C20H25N10O10P'),
    ('TC', 'dna', False, 'C19H26N5O11P'),  # dT C10H14N2O5 + dC C9H13N3O4 + H3PO4 − 2 H2O
])
def test_formulas(sequence, kind, double, expected):
    assert formula(nucleic.build(sequence, kind, double).molecule) == expected


def test_charges_and_strands():
    duplex = nucleic.build('ACGT', 'dna')
    assert duplex.charge == 0 and duplex.pairs == 4
    charged = nucleic.build('ACGT', 'dna', neutral=False)
    assert charged.charge == -6  # three phosphates a strand
    assert len(charged.molecule.atoms) == len(duplex.molecule.atoms) - 6
    assert nucleic.build('ACGU', 'rna', double=False).pairs == 0
    assert nucleic.complement('AACG') == 'CGTT' and nucleic.complement('AAG', 'rna') == 'CUU'
    assert nucleic.clean_sequence("5′-ac gt-3′") == 'ACGT'


@pytest.mark.parametrize('text, kind', [('ACGU', 'dna'), ('ACGT', 'rna'), ('', 'dna'), ('AX', 'dna'),
                                        ('A' * (nucleic.MAX_LENGTH + 1), 'dna')])
def test_refusals(text, kind):
    with pytest.raises(ValueError):
        nucleic.build(text, kind)


@pytest.mark.parametrize('sequence, kind', [('CGCGAATTCGCG', 'dna'), ('GGACUUCGGUCC', 'rna')])
def test_geometry_of_a_duplex(sequence, kind):
    molecule = nucleic.build(sequence, kind).molecule
    xyz, symbols, neighbours = geometry(molecule)
    for i, j, _ in molecule.bonds:
        d = np.linalg.norm(xyz[i] - xyz[j])
        if {symbols[i], symbols[j]} == {'P', 'O'}:
            assert 1.44 < d < 1.65, d  # P=O 1.48, P–O 1.60 (with the joints O3′–P)
        elif 'H' in (symbols[i], symbols[j]):
            assert 0.9 < d < 1.15, d
        else:
            assert 1.18 < d < 1.56, (symbols[i], symbols[j], d)
    # the joints O3′(i)–P(i + 1): an O between a C and a P, one a phosphate less than the nucleotides
    joints = [o for o in range(len(symbols)) if symbols[o] == 'O' and sorted(symbols[k] for k in neighbours[o]) ==
              ['C', 'P']]
    assert len(joints) == 2 * 2 * (len(sequence) - 1)  # O3′ and O5′ of every phosphate
    hydrogen_bonds = 0
    distance = np.linalg.norm(xyz[:, None] - xyz[None], axis=2)
    for i in range(len(symbols)):
        near = neighbours[i] | {k for j in neighbours[i] for k in neighbours[j]}
        near |= {m for k in near for m in neighbours[k]}
        for j in range(i + 1, len(symbols)):
            if j in near:
                continue
            heavy = symbols[i] != 'H' and symbols[j] != 'H'
            assert distance[i, j] >= (2.8 if heavy else 1.75), (symbols[i], symbols[j], distance[i, j])
            if symbols[i] in 'NO' and symbols[j] in 'NO' and distance[i, j] < 3.0:
                hydrogen_bonds += 1
    pairs = Counter(sequence)
    assert hydrogen_bonds == 3 * (pairs['G'] + pairs['C']) + 2 * (len(sequence) - pairs['G'] - pairs['C'])
    # C1′: the sp³ C bonded to an O (O4′), an N (the glycosidic one) and an H; its partner 10.3–10.8 Å away
    c1 = [c for c in range(len(symbols)) if symbols[c] == 'C' and len(neighbours[c]) == 4
          and {'O', 'N', 'H'} <= {symbols[k] for k in neighbours[c]}]
    assert len(c1) == 2 * len(sequence)
    # (one sugar-phosphate unit for all, so every pair has the same C1′–C1′; other C1′ pairs differ)
    across = Counter(round(float(distance[a, b]), 2) for a in c1 for b in c1 if a < b and 10.3 < distance[a, b] < 10.8)
    assert across and across.most_common(1)[0][1] == len(sequence)


@pytest.mark.parametrize('form, turn, rise', [('B-DNA', (34.0, 38.0), (3.2, 3.45)),
                                              ('A-RNA', (31.0, 35.0), (2.55, 2.95))])
def test_the_helix(form, turn, rise):
    data = json.loads(nucleic.TEMPLATES.read_text(encoding='utf-8'))[form]
    assert turn[0] < data['turn'] < turn[1] and rise[0] < data['rise'] < rise[1]
    unit = {a[0]: np.array(a[1:]) for a in data['backbone']}
    rotation, shift = np.array(data['step']['rotation']), np.array(data['step']['shift'])
    assert np.linalg.norm(unit["O3'"] - (rotation @ unit['P'] + shift)) == pytest.approx(1.60, abs=0.01)
