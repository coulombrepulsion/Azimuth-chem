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


@pytest.mark.parametrize('name', ct.ORDER)
def test_the_relations_of_every_table(name):
    group = ct.GROUPS[name]
    h = ct.order(group)
    weights = [g for g, *_ in group.classes]
    assert len(group.irreps) == len(group.classes) and sum(c[0] ** 2 for _, c, _ in group.irreps) == h
    for i, (_, a, _) in enumerate(group.irreps):
        assert len(a) == len(group.classes)
        for j, (_, b, _) in enumerate(group.irreps):
            assert sum(g * x * y for g, x, y in zip(weights, a, b)) == (h if i == j else 0), (name, i, j)
    for axes, chi in ((('x', 'y', 'z'), ct.vector(group)), (('Rx', 'Ry', 'Rz'), ct.axial(group))):
        total, covered = _sum(group, axes)
        assert covered == 3 and all(abs(t - c) < 1e-9 for t, c in zip(total, chi)), (name, axes, total, chi)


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
