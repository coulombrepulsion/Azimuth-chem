"""The topology of nets (crystal_topology.py).

Oracles: the coordination sequences of the cubic nets are known in closed form — pcu Nₖ = 4k² + 2, bcu 6k² + 2,
fcu 10k² + 2 (Conway & Sloane 1997), the square and triangular layers 4k and 6k, the honeycomb 3k; td10 of diamond
is 981 (O'Keeffe 1995). The point symbols of the nets are those of RCSR and of Blatov, O'Keeffe & Proserpio,
CrystEngComm 12, 44 (2010): dia and lon {6⁶}, qtz and nbo {6⁴·8²}, sod {4²·6⁴}, pcu {4¹²·6³}, bcu {4²⁴·6⁴},
fcu {3²⁴·4³⁶·5⁶}, hcb {6³}, sql {4⁴·6²}, hxl {3⁶·4⁶·5³}. Structures: diamond (a = 3.567 Å), lonsdaleite, α-quartz
(Si of Le Page & Donnay 1976, O midway between Si), sodalite framework of T atoms, NbO, rock salt, CsCl, copper, graphene; sql and hxl —
abstract layers of carbon at 1.6 Å with 10 Å between them.
"""

import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_topology as ct
from tests.compass.test_crystal_symmetry import rock_salt

P1 = (cr.operation('x, y, z'),)


def p1(title, cell, sites):
    return cr.Crystal(title, cell, tuple(cr.Site(f'{s}{n + 1}', s, x, y, z) for n, (s, x, y, z) in enumerate(sites)),
                      P1, 'P 1', (), 1, title, 1)


FCC = ((0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0))


def diamond():
    return p1('C', cr.Cell(3.567, 3.567, 3.567),
              [('C', *f) for f in FCC] + [('C', f[0] + .25, f[1] + .25, f[2] + .25) for f in FCC])


def lonsdaleite():
    z = 1 / 16
    return p1('C', cr.Cell(2.51, 2.51, 4.12, 90, 90, 120),
              [('C', 1 / 3, 2 / 3, z), ('C', 2 / 3, 1 / 3, z + .5), ('C', 2 / 3, 1 / 3, -z), ('C', 1 / 3, 2 / 3, .5 - z)])


def quartz():
    """α-quartz: Si of P3₁21 at (x, 0, 1/3), (0, x, 2/3), (−x, −x, 0), x = 0.4697 (Si–Si 3.06 Å); an O midway on each
    Si···Si of the framework — the net does not depend on where the O is."""
    import numpy as np

    x = 0.4697
    si = np.array([(x, 0, 1 / 3), (0, x, 2 / 3), (1 - x, 1 - x, 0)])
    cell = cr.Cell(4.9134, 4.9134, 5.4052, 90, 90, 120)
    rows = np.array(cell.vectors())
    oxygen = set()
    for i in range(3):
        for j in range(3):
            for t in np.ndindex(3, 3, 3):
                g = si[j] + np.array(t) - 1
                if 0.1 < np.linalg.norm((g - si[i]) @ rows) < 3.2:
                    oxygen.add(tuple(np.round((si[i] + g) / 2 % 1.0, 6) % 1.0))
    return p1('SiO2', cell, [('Si', *f) for f in si] + [('O', *f) for f in sorted(oxygen)])


def sodalite():
    a = 1.5 / 0.125 ** 0.5  # T–T 1.5 Å, the next at a/2
    half = [(.25, 0, .5), (.75, 0, .5), (.5, .25, 0), (.5, .75, 0), (0, .5, .25), (0, .5, .75)]
    sites = [('C', *f) for f in half] + [('C', f[0] + .5, f[1] + .5, f[2] + .5) for f in half]
    return p1('T', cr.Cell(a, a, a), sites)


def nbo():
    return p1('NbO', cr.Cell(4.21, 4.21, 4.21), [('Nb', 0, .5, .5), ('Nb', .5, 0, .5), ('Nb', .5, .5, 0),
                                                ('O', .5, 0, 0), ('O', 0, .5, 0), ('O', 0, 0, .5)])


def cscl():
    return p1('CsCl', cr.Cell(4.12, 4.12, 4.12), [('Cs', 0, 0, 0), ('Cl', .5, .5, .5)])


def copper():
    return p1('Cu', cr.Cell(3.615, 3.615, 3.615), [('Cu', *f) for f in FCC])


def graphene():
    return p1('C', cr.Cell(2.46, 2.46, 10, 90, 90, 120), [('C', 1 / 3, 2 / 3, 0), ('C', 2 / 3, 1 / 3, 0)])


def square():
    return p1('C', cr.Cell(1.6, 1.6, 10), [('C', 0, 0, 0)])


def triangular():
    return p1('C', cr.Cell(1.6, 1.6, 10, 90, 90, 120), [('C', 0, 0, 0)])


def srs():
    """The net of SrSi₂ (I4₁32, 8a: (1/8, 1/8, 1/8) …), every node 3-connected at 120°."""
    base = [(1 / 8, 1 / 8, 1 / 8), (3 / 8, 7 / 8, 5 / 8), (7 / 8, 5 / 8, 3 / 8), (5 / 8, 3 / 8, 7 / 8)]
    nodes = base + [((x + .5) % 1, (y + .5) % 1, (z + .5) % 1) for x, y, z in base]
    return p1('C', cr.Cell(4.0, 4.0, 4.0), [('C', *f) for f in nodes])


def cooperite():
    return p1('PtS', cr.Cell(3.47, 3.47, 6.10), [('Pt', 0, .5, 0), ('Pt', .5, 0, .5), ('S', 0, 0, .25),
                                                 ('S', 0, 0, .75)])


def rutile():
    x = 0.305
    return p1('TiO2', cr.Cell(4.594, 4.594, 2.959), [('Ti', 0, 0, 0), ('Ti', .5, .5, .5), ('O', x, x, 0),
                                                     ('O', 1 - x, 1 - x, 0), ('O', .5 + x, .5 - x, .5),
                                                     ('O', .5 - x, .5 + x, .5)])


def fluorite():
    corners = [((f[0] + s[0]) % 1, (f[1] + s[1]) % 1, (f[2] + s[2]) % 1) for f in FCC
               for s in ((.25, .25, .25), (.75, .75, .75))]
    return p1('CaF2', cr.Cell(5.46, 5.46, 5.46), [('Ca', *f) for f in FCC] + [('F', *f) for f in corners])


def sphalerite():
    return p1('ZnS', cr.Cell(5.41, 5.41, 5.41),
              [('Zn', *f) for f in FCC] + [('S', f[0] + .25, f[1] + .25, f[2] + .25) for f in FCC])


def wurtzite():
    u = 3 / 8
    return p1('ZnS', cr.Cell(3.82, 3.82, 6.26, 90, 90, 120), [('Zn', 1 / 3, 2 / 3, 0), ('Zn', 2 / 3, 1 / 3, .5),
                                                              ('S', 1 / 3, 2 / 3, u), ('S', 2 / 3, 1 / 3, .5 + u)])


def nickeline():
    return p1('NiAs', cr.Cell(3.62, 3.62, 5.03, 90, 90, 120), [('Ni', 0, 0, 0), ('Ni', 0, 0, .5),
                                                               ('As', 1 / 3, 2 / 3, .25), ('As', 2 / 3, 1 / 3, .75)])


CASES = [
    ('dia', diamond, {}, 3), ('lon', lonsdaleite, {}, 3), ('qtz', quartz, {}, 3), ('sod', sodalite, {}, 3),
    ('nbo', nbo, {'hetero': True}, 3), ('pcu', rock_salt, {'hetero': True}, 3), ('bcu', cscl, {'hetero': True}, 3),
    ('fcu', copper, {}, 3), ('hcb', graphene, {}, 2), ('sql', square, {}, 2), ('hxl', triangular, {}, 2),
    ('srs', srs, {}, 3),
]


@pytest.mark.parametrize('net, make, options, period', CASES, ids=[c[0] for c in CASES])
def test_nets(net, make, options, period):
    found = ct.topology(make(), **options)
    assert found.period == period
    p, cn, cs, point = ct.NETS[net]
    for kind in found.kinds:
        assert (kind.cn, kind.cs, kind.point) == (cn, cs, point), (net, kind)
    assert found.net == net


def test_closed_forms():
    k = range(1, 11)
    assert ct.NETS['pcu'][2] == tuple(4 * n * n + 2 for n in k)
    assert ct.NETS['bcu'][2] == tuple(6 * n * n + 2 for n in k)
    assert ct.NETS['fcu'][2] == tuple(10 * n * n + 2 for n in k)
    assert ct.NETS['sql'][2] == tuple(4 * n for n in k) and ct.NETS['hxl'][2] == tuple(6 * n for n in k)
    assert ct.NETS['hcb'][2] == tuple(3 * n for n in k)
    assert 1 + sum(ct.NETS['dia'][2]) == 981


def test_quartz_is_simplified_to_its_silicon():
    found = ct.topology(quartz())
    assert found.removed == 6 and len(found.kinds) == 1 and [k.symbol for k in found.kinds] == ['Si'] and found.kinds[0].count == 3
    assert ct.topology(quartz(), simplify=False).net == ''


def test_texts():
    assert ct.point_text(((4, 12), (6, 3))) == '4¹²·6³'
    found = ct.topology(rock_salt(), hetero=True)
    assert ct.total_text(found.kinds) == '{4¹²·6³}{4¹²·6³}' and len(found.kinds) == 2


def test_rock_salt_by_all_bonds_and_a_molecule():
    found = ct.topology(rock_salt())  # Na–Na are bonds at the default factor: not pcu
    assert found.period == 3
    molecule = p1('Cl2', cr.Cell(8, 8, 8), [('Cl', 0, 0, 0), ('Cl', 0.25, 0, 0)])
    with pytest.raises(ValueError):
        ct.topology(molecule)


def paddle_wheel():
    """A square grid of Cu₂ «paddle wheels» (a = 8 Å, layers 10 Å apart): two Cu 2.6 Å apart across the layer, each
    end carbon of the four C₄ linkers along ±a and ±b bonded to both Cu (2.39 Å)."""
    a, c = 8.0, 10.0
    sites = [('Cu', 0, 0, 1.3 / c), ('Cu', 0, 0, -1.3 / c)]
    for x in (2.0, 3.4, 4.6, 6.0):
        sites += [('C', x / a, 0, 0), ('C', 0, x / a, 0)]
    return p1('Cu2C8', cr.Cell(a, a, c), sites)


def test_building_units():
    atoms = ct.topology(paddle_wheel())
    assert atoms.net != 'sql' and atoms.groups == 0
    ligands = ct.topology(paddle_wheel(), nodes='ligands')
    assert ligands.net != 'sql' and ligands.groups == 2
    units = ct.topology(paddle_wheel(), nodes='clusters')
    assert units.net == 'sql' and units.groups == 3 and units.period == 2
    (kind,) = units.kinds
    assert kind.symbol == 'Cu2' and kind.count == 1 and kind.cn == 4
    assert ct.formula(['C', 'O', 'C', 'H', 'O']) == 'C2HO2' and ct.formula(['Cu', 'O', 'Cu']) == 'Cu2O'


# two kinds of nodes: the point symbols of RCSR (Blatov, O'Keeffe & Proserpio 2010) — rutile {4·6²}₂{4²·6¹⁰·8³},
# fluorite {4⁶}₂{4¹²·6¹²·8⁴}, cooperite {4²·8⁴}{4²·8⁴}, NiAs {4⁹·6⁶}{4¹²·6³}; sphalerite and wurtzite are dia and lon
TWO = [('rtl', rutile, {'Ti': ((4, 2), (6, 10), (8, 3)), 'O': ((4, 1), (6, 2))}),
       ('flu', fluorite, {'Ca': ((4, 12), (6, 12), (8, 4)), 'F': ((4, 6),)}),
       ('pts', cooperite, {'Pt': ((4, 2), (8, 4)), 'S': ((4, 2), (8, 4))}),
       ('nia', nickeline, {'Ni': ((4, 12), (6, 3)), 'As': ((4, 9), (6, 6))}),
       ('dia', sphalerite, {'Zn': ((6, 6),), 'S': ((6, 6),)}),
       ('lon', wurtzite, {'Zn': ((6, 6),), 'S': ((6, 6),)})]


@pytest.mark.parametrize('net, make, points', TWO, ids=[c[0] for c in TWO])
def test_nets_of_two_kinds(net, make, points):
    found = ct.topology(make(), hetero=True)
    assert {k.symbol: k.point for k in found.kinds} == points
    assert found.net == net


def test_srs_sequence():
    assert ct.topology(srs()).kinds[0].td == 530  # srs: td10 = 530 (RCSR)


def mof5():
    """An idealised MOF-5 (Zn₄O(BDC)₃) of one Zn₄O cluster per cubic cell of 12.92 Å (half the real Fm-3m cell; the
    real one alternates the orientation of the clusters, the net is the same): the μ₄-O at the origin, Zn at
    (±s, ±s, ±s) of even parity (Zn–O 1.94 Å), along ±a, ±b, ±c a terephthalate whose carboxylate O bond the two Zn on
    that side (1.94 Å). The linker turns by 90° between its ends — not a real molecule, the same graph."""
    import numpy as np

    a, s, t = 12.92, 1.12, 0.80
    zn = [(s, s, s), (s, -s, -s), (-s, s, -s), (-s, -s, s)]
    v, w = np.array((0, 1, 1)) / 2 ** 0.5, np.array((0, 1, -1)) / 2 ** 0.5
    x = np.array((1.0, 0, 0))
    linker = [('C', 3.56 * x), ('O', 3.005 * x + t * 2 ** 0.5 * v), ('O', 3.005 * x - t * 2 ** 0.5 * v),
              ('C', (a - 3.56) * x), ('O', (a - 3.005) * x + t * 2 ** 0.5 * w), ('O', (a - 3.005) * x - t * 2 ** 0.5 * w)]
    for k in range(6):
        angle = np.radians(60 * k)
        linker.append(('C', (a / 2 + 1.4 * np.cos(angle)) * x + 1.4 * np.sin(angle) * v))
    sites = [('O', 0, 0, 0)] + [('Zn', *(np.array(p) / a % 1)) for p in zn]
    for symbol, p in linker:
        for turn in range(3):  # (x, y, z) -> (z, x, y): the linkers along a, b, c
            q = np.roll(p, turn)
            sites.append((symbol, *(q / a % 1)))
    return p1('MOF-5', cr.Cell(a, a, a), sites)


def test_mof5_is_pcu():
    found = ct.topology(mof5(), nodes='clusters')
    assert found.net == 'pcu' and found.groups == 4
    (kind,) = found.kinds
    assert kind.symbol == 'OZn4' and kind.cn == 6  # the carboxylate O belong to the linkers


def test_the_net_on_the_model():
    # rock salt, bonds Na–Cl only, the cell 0…1: the 27 nodes of a cubic grid of a/2 and its 54 edges
    found = ct.topology(rock_salt(), hetero=True)
    rows = rock_salt().cell.vectors()
    points, segments = ct.model_lines(found, rows, (0, 0, 0), (1, 1, 1))
    assert len(points) == 27 and len(segments) == 54
    a = 5.6402
    import numpy as np

    assert all(abs(np.linalg.norm(np.subtract(p, q)) - a / 2) < 1e-6 for p, q in segments)


def test_the_node_chosen_by_hand():
    # «Выделенные атомы — узел»: the Zn₄O cluster of MOF-5 chosen (the five atoms of the cell, as the window gets them
    # from the atoms selected on the model) — the same pcu as «Лиганды и кластеры — узлы»
    crystal = mof5()
    cluster = [0, 1, 2, 3, 4]  # O and the four Zn
    found = ct.topology(crystal, nodes='chosen', chosen=[cluster])
    assert found.net == 'pcu'
    (kind,) = found.kinds
    assert kind.symbol == 'OZn4' and kind.cn == 6
    with pytest.raises(ValueError, match='Выделите'):
        ct.topology(crystal, nodes='chosen', chosen=[[0]])


def test_the_node_from_the_atoms_selected_on_the_model():
    # the window takes the atoms selected on the model: a Zn₄O cluster drawn whole (as on a block of cells) is found in
    # the crystal (crystal_fragments; Zn–O 1.94 Å is a bond by the radii of the crystal) and becomes the node — pcu
    from types import SimpleNamespace

    from azimuth.core import Atom, Molecule
    from modules.compass.actions.topology_window import chosen_groups_of

    crystal = mof5()
    s = 1.12
    model = Molecule('cluster', (Atom('O', 0.0, 0.0, 0.0),) + tuple(
        Atom('Zn', *p) for p in ((s, s, s), (s, -s, -s), (-s, s, -s), (-s, -s, s))), None)
    groups = chosen_groups_of(SimpleNamespace(viewer=SimpleNamespace(molecule=model, selected=[0, 1, 2, 3, 4])),
                              crystal)
    assert len(groups) == 1 and len(groups[0]) == 5
    assert ct.topology(crystal, nodes='chosen', chosen=groups).net == 'pcu'
    with pytest.raises(ValueError, match='Выделите'):
        chosen_groups_of(SimpleNamespace(viewer=SimpleNamespace(molecule=model, selected=[0])), crystal)
