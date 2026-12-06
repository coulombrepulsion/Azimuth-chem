"""The flat drawing of a structure (modules/compass/chemistry/layout2d.py)."""

from math import atan2, degrees

import pytest

from modules.compass.chemistry import layout2d as L
from modules.compass.chemistry.formats_smiles import from_smiles

RING = 1.45


def drawing(smiles):
    molecule = from_smiles(smiles)
    graph = L.Graph(molecule)
    places, drawn = L.layout(molecule)
    return molecule, graph, places, drawn


def lengths(graph, places):
    return [L._far(places[i], places[j]) for i, j in graph.links]


def closest(places, drawn):
    return min((L._far(places[a], places[b]) for k, a in enumerate(drawn) for b in drawn[k + 1:]), default=9.0)


@pytest.mark.parametrize('name,smiles,atoms,rings', [
    ('benzene', 'c1ccccc1', 6, 1),
    ('naphthalene', 'c1ccc2ccccc2c1', 10, 2),
    ('octane', 'CCCCCCCC', 8, 0),
    ('caffeine', 'Cn1cnc2n(C)c(=O)n(C)c(=O)c12', 14, 2),
    ('aspirin', 'CC(=O)Oc1ccccc1C(=O)O', 14, 1),
    ('biphenyl', 'c1ccccc1-c1ccccc1', 12, 2),
    ('spiro', 'C1CCC2(CC1)CCCC2', 10, 2),
    ('penicillin', 'CC1(C)SC2C(NC(=O)Cc3ccccc3)C(=O)N2C1C(=O)O', 25, 3),
    ('cholesterol', 'CC(C)CCCC(C)C1CCC2(C)C1CCC1C2CC=C2CC(O)CCC12C', 29, 4),
])
def test_a_drawing_without_crossings(name, smiles, atoms, rings):
    molecule, graph, places, drawn = drawing(smiles)
    assert len(drawn) == atoms and len(L.rings(graph)) == rings  # the H of the carbons are not drawn
    assert L.crossings(places, graph.links) == 0
    # no two atoms on one another; a crowded polycycle (penicillin) comes out tight — half the bond
    assert closest(places, drawn) > 0.5 * RING
    assert max(lengths(graph, places)) == pytest.approx(RING, abs=1e-6)  # every bond of one length


def test_benzene_is_a_hexagon_and_octane_a_zig_zag():
    molecule, graph, places, drawn = drawing('c1ccccc1')
    centre = (sum(places[k][0] for k in drawn) / 6, sum(places[k][1] for k in drawn) / 6)
    radius = [L._far(places[k], centre) for k in drawn]
    assert max(radius) - min(radius) < 1e-9 and radius[0] == pytest.approx(RING, abs=1e-9)
    molecule, graph, places, drawn = drawing('CCCCCCCC')
    chain = sorted(drawn, key=lambda k: places[k][0])
    angles = []
    for a, b, c in zip(chain, chain[1:], chain[2:]):
        first = atan2(places[a][1] - places[b][1], places[a][0] - places[b][0])
        second = atan2(places[c][1] - places[b][1], places[c][0] - places[b][0])
        angles.append(abs(degrees((second - first + 3.14159) % 6.28318 - 3.14159)))
    assert all(abs(a - 120) < 1e-6 for a in angles)  # 120° all along
    assert len({round(places[k][1], 6) for k in chain}) == 2  # the zig-zag: two rows


def test_carbon_dioxide_is_straight():
    molecule, graph, places, drawn = drawing('O=C=O')
    o1, c, o2 = sorted(drawn, key=lambda k: places[k][0])
    side = ((places[c][0] - places[o1][0]) * (places[o2][1] - places[o1][1])
            - (places[c][1] - places[o1][1]) * (places[o2][0] - places[o1][0]))
    assert abs(side) < 1e-9 and L._far(places[o1], places[o2]) == pytest.approx(2 * RING)


def test_flat_keeps_the_bonds_and_drops_the_h_of_carbons():
    molecule = from_smiles('CC(=O)O')
    flat = L.flat(molecule)
    assert all(abs(a.z) < 1e-12 for a in flat.atoms)
    assert [a.symbol for a in flat.atoms] == ['C', 'C', 'O', 'O', 'H']  # the H of the acid stays
    assert len(flat.bonds) == 4


def test_too_large_is_said():
    from azimuth.core import Atom, Molecule

    big = Molecule('big', tuple(Atom('C', k, 0, 0) for k in range(L.MAX_ATOMS + 1)))
    with pytest.raises(ValueError, match='больше'):
        L.layout(big)


@pytest.mark.parametrize('smiles', ['OC(=O)C(O)C(O)C(O)C(=O)O', 'OC(=O)C(C)C(Br)C(C)C(=O)O', 'CC(C)C(C)C(C)C(C)C'])
def test_a_branched_chain_stays_a_zig_zag(smiles):
    # 0.345.0: the substituents took the turn of the chain and it curled into a ring (two atoms on one place), and
    # the straightening turned one atom of a branch without the rest of it (bonds of 2.9 Å)
    molecule, graph, places, drawn = drawing(smiles)
    assert all(abs(d - RING) < 1e-6 for d in lengths(graph, places))
    assert closest(places, drawn) > L.CLOSE * RING
    assert L.crossings(places, graph.links) == 0


@pytest.mark.parametrize('name,smiles,size', [
    ('norbornane', 'C1CC2CCC1C2', 7), ('adamantane', 'C1C2CC3CC1CC(C2)C3', 10), ('bicyclo[2.2.2]octane', 'C1CC2CCC1CC2', 8),
    ('quinuclidine', 'C1CN2CCC1CC2', 8), ('cubane', 'C12C3C4C1C5C2C3C45', 8), ('camphor', 'CC1(C)C2CCC1(C)C(=O)C2', 7),
    ('tropine', 'OC1CC2CCC(C1)N2C', 8)])
def test_a_bridged_system_drawn_in_perspective(name, smiles, size):
    # 0.347.0: a bridged system (or a cage the fused polygons cannot draw) is its own 3D shape projected on the plane
    # that crowds it least; before, its bridge was a chain stretched over the ring (bonds of 3–5 Å in camphor)
    molecule, graph, places, drawn = drawing(smiles)
    systems = L.bridged(L.rings(graph), graph)
    assert [len(s) for s in systems] == [size]
    assert all(0.55 * RING < d < 1.5 * RING for d in lengths(graph, places)), name
    assert closest(places, drawn) > 0.55 * RING
    assert L.crossings(places, graph.links) <= 2


def test_fused_and_spiro_systems_are_not_bridged():
    for smiles in ('c1ccc2ccccc2c1', 'C1CCC2(CC1)CCCC2', 'CC(C)CCCC(C)C1CCC2(C)C1CCC1C2CC=C2CC(O)CCC12C',
                   'c1ccc2cc3ccccc3cc2c1', 'c1cc2ccc3cccc4ccc(c1)c2c34', 'c1ccc2c(c1)c1ccccc1c1ccccc21'):
        molecule, graph, places, drawn = drawing(smiles)
        assert L.bridged(L.rings(graph), graph) == [], smiles
