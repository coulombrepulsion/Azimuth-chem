"""A fragment searched in a crystal (crystal_fragments.py).

Oracles, counted by hand:
  * benzoic acid (COD 7133168, P2₁/n, Z = 4; one molecule in the asymmetric unit): one carboxyl group C7, O1, O2, H2A
    per molecule — 4 in the cell, one row; 4 benzene rings C1–C6; its O2–H2A is the only hydroxyl — 4; no carboxylate
    (O2 has two bonds), no water;
  * rock salt is a framework: every Na has six Cl — 4 × 6 = 24 bonds Na–Cl in the cell, no molecule in the row;
  * a chain of carbon along a (one atom in a cell of 1.4 Å, bonded to its own images): one C–C and one C–C–C in the
    cell — the same place reached in two directions or from the next cell counts once;
  * a ring reached from each of its six atoms both ways is one place.
"""

from pathlib import Path

import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_fragments as cf
from tests.compass.test_crystal_symmetry import rock_salt

ROOT = Path(__file__).resolve().parents[2]


def benzoic():
    return cr.parse_cif((ROOT / 'examples' / '10-crystals' / 'benzoic_acid.cif').read_text(encoding='utf-8'))


def group(name):
    return next(g for g in cf.GROUPS if g.name.startswith(name))


def test_the_groups_of_benzoic_acid():
    crystal = benzoic()
    found = cf.find(crystal, group('Карбоксильная'))
    assert found.rows == (('C7, H2A, O1, O2', 4, 'C₇H₆O₂'),) or [r[:2] for r in found.rows] == [('C7, H2A, O1, O2', 4)]
    assert len(found.places) == 4 and not found.full
    ring = cf.find(crystal, group('Бензольное'))
    assert [r[:2] for r in ring.rows] == [('C1, C2, C3, C4, C5, C6', 4)]
    assert [r[:2] for r in cf.find(crystal, group('Гидроксил')).rows] == [('H2A, O2', 4)]
    assert cf.find(crystal, group('Карбоксилат')).rows == ()
    assert cf.find(crystal, group('Вода')).rows == ()


def test_a_framework_and_a_chain():
    found = cf.find(rock_salt(), cf.Fragment('Na–Cl', ('Na', 'Cl'), ((0, 1),)))
    assert sum(n for _, n, _ in found.rows) == 24 and all(formula == '' for *_, formula in found.rows)
    chain = cr.Crystal('C', cr.Cell(1.4, 6.0, 6.0), (cr.Site('C1', 'C', 0.0, 0.0, 0.0),), (cr.operation('x, y, z'),),
                       'P 1', (), 1, 'C', 1)
    assert [r[:2] for r in cf.find(chain, cf.Fragment('CC', ('C', 'C'), ((0, 1),))).rows] == [('C1', 1)]
    assert [r[:2] for r in cf.find(chain, cf.Fragment('CCC', ('C', 'C', 'C'), ((0, 1), (1, 2)))).rows] == [('C1', 1)]


@pytest.mark.parametrize('fragment, why', [
    (cf.Fragment('C', ('C',), ()), 'два атома'),
    (cf.Fragment('C C', ('C', 'C'), ()), 'связаны'),
    (cf.Fragment('many', ('C',) * 31, tuple((k, k + 1) for k in range(30))), 'не больше'),
])
def test_a_fragment_that_cannot_be_searched(fragment, why):
    with pytest.raises(ValueError, match=why):
        cf.find(rock_salt(), fragment)


def test_the_fragment_of_the_atoms_chosen_on_the_model_and_its_places_there():
    from modules.compass.chemistry import crystal_symmetry as cs

    crystal = benzoic()
    model, _ = cs.whole_molecules(crystal)  # the four whole molecules of the cell
    carboxyl = [k for k, a in enumerate(model.atoms) if a.symbol == 'O'][:1]
    assert carboxyl
    o = carboxyl[0]
    xyz = [a.position for a in model.atoms]
    near = [k for k, a in enumerate(model.atoms)
            if a.symbol == 'C' and sum((xyz[k][i] - xyz[o][i]) ** 2 for i in range(3)) < 1.6 ** 2]
    fragment = cf.from_model(model, [o, near[0]])
    assert sorted(fragment.elements) == ['C', 'O'] and fragment.bonds == ((0, 1),)
    places = cf.on_model(model, crystal, fragment)
    assert places and all(len(p) == 2 for group_ in places.values() for p in group_)
    # the carboxyl on the model: four whole molecules — four places, named as the row of find
    allowed = {r[0] for r in cf.find(crystal, group('Карбоксильная')).rows}
    shown = cf.on_model(model, crystal, group('Карбоксильная'), allowed)
    assert list(shown) == ['C7, H2A, O1, O2'] and len(shown['C7, H2A, O1, O2']) == 4
    with pytest.raises(ValueError):
        cf.from_model(model, [o])


def test_the_carboxylic_dimers_as_pairs_of_places():
    # benzoic acid: the four COOH make two centrosymmetric dimers in the cell — two pairs, their nearest atoms the
    # H2A···O1 of the hydrogen bonds (O···O 2.617 Å, so H···O well under 2.2 Å); nothing nearer than 1 Å
    crystal = benzoic()
    found = cf.find(crystal, group('Карбоксильная'))
    near = cf.pairs(crystal, found, 2.2)
    assert len(near) == 2 and all(1.4 < p.distance < 2.2 for p in near)
    labels = {crystal_label(crystal, a) for p in near for a in p.atoms}
    assert labels == {'H2A', 'O1'}
    assert cf.pairs(crystal, found, 1.0) == ()


def crystal_label(crystal, atom):
    from modules.compass.chemistry import crystal as cr

    return cr.unit_cell(crystal)[atom][4]


def test_a_fragment_drawn_as_smiles():
    # 0.317.0 (Mercury: a query drawn apart from the crystal). Oracles — the groups of benzoic acid counted by hand
    # above: without hydrogens a SMILES is a substructure of heavy atoms — the ring c1ccccc1 is the benzene ring of the
    # list (C1–C6, 4 in the cell), «OC=O» the carboxyl C7, O1, O2 (4); with hydrogens it is the whole molecule with
    # exactly its bonds — C₇H₆O₂, 4 in the cell, every atom of the molecule in the row.
    crystal = benzoic()
    ring = cf.from_smiles('c1ccccc1')
    assert ring.elements == ('C',) * 6 and ring.degrees is None and len(ring.bonds) == 6
    assert [r[:2] for r in cf.find(crystal, ring).rows] == [r[:2] for r in cf.find(crystal, group('Бензольное')).rows]
    assert [r[:2] for r in cf.find(crystal, cf.from_smiles('OC=O')).rows] == [('C7, O1, O2', 4)]
    whole = cf.from_smiles('OC(=O)c1ccccc1', hydrogens=True)
    assert len(whole.elements) == 15 and whole.elements.count('H') == 6 and whole.degrees[0] == 2  # the O of O–H
    rows = cf.find(crystal, whole).rows
    assert len(rows) == 1 and rows[0][1] == 4 and rows[0][0].count(',') == 14
    assert cf.find(crystal, cf.from_smiles('OC(=O)c1ccncc1')).rows == ()  # no nitrogen in benzoic acid
    for bad in ('O', 'C(', 'C.C'):
        with pytest.raises(ValueError):
            cf.from_smiles(bad)
