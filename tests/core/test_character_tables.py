"""Character tables (azimuth/character_tables.py), checked by the relations every table obeys.

Oracles: for every group — as many irreducible representations as classes, Σ dim² = h, the rows orthogonal and of
norm h with the weights of the classes (the great orthogonality theorem); the characters of x, y, z of a proper rotation
by θ, 1 + 2 cos θ, and of an improper one, −1 + 2 cos θ, and of Rx, Ry, Rz, 1 ± 2 cos θ, are exactly the sums of the
irreducible representations the table assigns x, y, z and the rotations to. Counted by hand: the 9 coordinates of the
atoms of water in C₂v, the molecule in the plane xz, have χ = (9, −1, 3, 1) — 3A1 + A2 + 3B1 + 2B2 (Cotton,
ch. 10); χ = (1, 0, 0) of C₃v gives n(A1) = 1/6 — refused.
"""

import pytest

from azimuth import character_tables as ct


def _sum(group, axes):
    """The characters of the irreducible representations the table assigns the axes to, and how many axes they carry."""
    total, covered = [0] * len(group.classes), 0
    for _, characters, functions in group.irreps:
        found = [p for p in functions.replace('(', ' ').replace(')', ' ').replace(',', ' ').split() if p in axes]
        copies = len(found) // characters[0]
        total = [t + copies * x for t, x in zip(total, characters)]
        covered += len(found)
    return total, covered


@pytest.mark.parametrize('name', [n for n in ct.ORDER if n not in ct.LINEAR])
def test_the_relations_of_every_table(name):
    # a complex pair is one row of summed characters: two representations of dimension 1, norm 2h
    group = ct.GROUPS[name]
    h = ct.order(group)
    weights = [g for g, *_ in group.classes]
    merged = group.merged or (False,) * len(group.irreps)
    assert sum(2 if m else 1 for m in merged) == len(group.classes)
    assert sum(2 if m else c[0] ** 2 for (_, c, _), m in zip(group.irreps, merged)) == h
    for i, (_, a, _) in enumerate(group.irreps):
        assert len(a) == len(group.classes)
        for j, (_, b, _) in enumerate(group.irreps):
            norm = h * (2 if merged[i] else 1)
            assert abs(sum(g * x * y for g, x, y in zip(weights, a, b)) - (norm if i == j else 0)) < 1e-6, (name, i, j)
    for axes, chi in ((('x', 'y', 'z'), ct.vector(group)), (('Rx', 'Ry', 'Rz'), ct.axial(group))):
        total, covered = _sum(group, axes)
        assert covered == 3 and all(abs(t - c) < 1e-6 for t, c in zip(total, chi)), (name, axes, total, chi)
    if group.shown:  # the printed rows: a pair two, the rest one, as many cells as classes
        for k, rows in enumerate(group.shown):
            assert len(rows) == (2 if merged[k] else 1) and all(len(row) == len(group.classes) for row in rows)


def test_reduction():
    water = ct.GROUPS['C2v']
    assert ct.reduce(water, (9, -1, 3, 1)) == {'A1': 3, 'A2': 1, 'B1': 3, 'B2': 2}
    assert ct.text(ct.reduce(water, (9, -1, 3, 1))) == '3A1 + A2 + 3B1 + 2B2'
    assert ct.reduce(ct.GROUPS['Td'], ct.vector(ct.GROUPS['Td'])) == {'T2': 1}
    with pytest.raises(ValueError):
        ct.reduce(ct.GROUPS['C3v'], (1, 0, 0))
    with pytest.raises(ValueError):
        ct.reduce(water, (1, 1))


def test_the_classes_as_in_cotton():
    # Cotton (3rd ed., 1990), appendix IIA, pp. 428–434: the classes in his order and with his labels
    labels = lambda name: [label for _, label, *_ in ct.GROUPS[name].classes]  # noqa: E731
    assert labels('D3') == ['E', 'C₃', 'C₂'] and labels('D3h') == ['E', 'C₃', 'C₂', 'σh', 'S₃', 'σv']
    assert labels('D4h') == ['E', 'C₄', 'C₂', "C₂'", "C₂''", 'i', 'S₄', 'σh', 'σv', 'σd']
    assert labels('C2v') == ['E', 'C₂', 'σv(xz)', "σv'(yz)"] and ct.GROUPS['C2v'].irreps[2][2] == 'x, Ry'
    assert [count for count, *_ in ct.GROUPS['Oh'].classes] == [1, 8, 6, 6, 3, 1, 6, 8, 3, 6]


def test_the_new_groups_as_in_cotton():
    # Cotton (3rd ed., 1990), appendix IIA, pp. 426–436, compared on the page: the classes in his order, the rows of
    # the pairs with ε, the functions; where his print is off, the table from the matrices (§6 of the module)
    labels = lambda name: [label for _, label, *_ in ct.GROUPS[name].classes]  # noqa: E731
    assert labels('C3') == ['E', 'C₃', 'C₃²'] and ct.GROUPS['C3'].shown[1] == (('1', 'ε', 'ε*'), ('1', 'ε*', 'ε'))
    assert labels('S6') == ['E', 'C₃', 'C₃²', 'i', 'S₆⁵', 'S₆'] and ct.GROUPS['S6'].irreps[1][2] == '(Rx, Ry)'
    assert labels('O') == ['E', 'C₃', 'C₂ = C₄²', 'C₄', 'C₂']
    assert [g for g, *_ in ct.GROUPS['O'].classes] == [1, 8, 3, 6, 6]
    assert labels('D5d') == ['E', 'C₅', 'C₅²', 'C₂', 'i', 'S₁₀³', 'S₁₀', 'σd']
    assert labels('D4d') == ['E', 'S₈', 'C₄', 'S₈³', 'C₂', "C₂'", 'σd']
    assert [n for n, *_ in ct.GROUPS['D4d'].irreps][:4] == ['A1', 'A2', 'B1', 'B2']
    assert ct.GROUPS['D4d'].irreps[3][2] == 'z' and ct.GROUPS['D4d'].irreps[6][2] == '(Rx, Ry)'  # B2, E3
    assert ct.GROUPS['Ih'].shown[1][0][:3] == ('3', '½(1+√5)', '½(1−√5)')
    assert ct.GROUPS['C5'].shown[1][0] == ('1', 'ε', 'ε²', 'ε²*', 'ε*')
    th = dict((n, c) for n, c, _ in ct.GROUPS['Th'].irreps)
    assert th['Tg'][4] == 3 and th['Tu'][4] == -3  # χ(i) of a gerade 3-dimensional representation is 3
    assert ct.reduce(ct.GROUPS['C5'], (5, 0, 0, 0, 0)) == {'A': 1, 'E1': 1, 'E2': 1}  # the regular representation
    assert ct.reduce(ct.GROUPS['T'], (12, 0, 0, 0)) == {'A': 1, 'E': 1, 'T': 3}
    assert set(ct.LINEAR) == {'C∞v', 'D∞h'} and ct.ORDER[-2:] == ('C∞v', 'D∞h') and len(ct.ORDER) == 49


def test_the_groups_worked_out_from_their_structure():
    # 0.297.0: C₆, C₇, C₈, C₄h, C₅h, C₆h, S₈, D₆d — the representations and their functions as in Cotton (3rd ed., 1990,
    # appendix IIA): C₄h Ag Bg Eg Au Bu Eu with Rz in Ag, z in Au, (x, y) in Eu, (Rx, Ry) in Eg; C₆h E1u (x, y);
    # C₅h E1′ (x, y), E1″ (Rx, Ry); S₈ z in B, (x, y) in E1, (Rx, Ry) in E3; D₆d z in B2, (x, y) in E1, (Rx, Ry) in E5
    functions = lambda name: {n: f for n, _, f in ct.GROUPS[name].irreps}  # noqa: E731
    assert [n for n, *_ in ct.GROUPS['C4h'].irreps] == ['Ag', 'Bg', 'Eg', 'Au', 'Bu', 'Eu']
    assert functions('C4h') == {'Ag': 'Rz', 'Bg': '', 'Eg': '(Rx, Ry)', 'Au': 'z', 'Bu': '', 'Eu': '(x, y)'}
    assert [n for n, *_ in ct.GROUPS['C6h'].irreps] == ['Ag', 'Bg', 'E1g', 'E2g', 'Au', 'Bu', 'E1u', 'E2u']
    assert functions('C6h')['E1u'] == '(x, y)' and functions('C6h')['E1g'] == '(Rx, Ry)'
    assert functions('C5h')["E1'"] == '(x, y)' and functions('C5h')["E1''"] == '(Rx, Ry)'
    assert functions('S8') == {'A': 'Rz', 'B': 'z', 'E1': '(x, y)', 'E2': '', 'E3': '(Rx, Ry)'}
    d6d = functions('D6d')
    assert d6d['B2'] == 'z' and d6d['E1'] == '(x, y)' and d6d['E5'] == '(Rx, Ry)' and d6d['A2'] == 'Rz'
    assert [n for n, *_ in ct.GROUPS['C7'].irreps] == ['A', 'E1', 'E2', 'E3'] and functions('C7')['A'] == 'z, Rz'
    assert [label for _, label, *_ in ct.GROUPS['C6h'].classes] == ['E', 'C₆', 'C₃', 'C₂', 'C₃²', 'C₆⁵', 'σh', 'S₆',
                                                                     'S₃', 'i', 'S₃⁵', 'S₆⁵']
    assert ct.order(ct.GROUPS['D6d']) == 24 and ct.GROUPS['D6d'].shown[4][0][:3] == ('2', '√3', '1')
    assert ct.reduce(ct.GROUPS['C8'], (8,) + (0,) * 7) == {'A': 1, 'B': 1, 'E1': 1, 'E2': 1, 'E3': 1}
