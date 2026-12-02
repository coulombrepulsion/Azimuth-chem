"""The bond lengths of a structure against the CSD means of Allen et al. 1987
(modules/compass/chemistry/bond_lengths.py).

Oracles: the rows of TABLE read off the paper (J. Chem. Soc., Perkin Trans. 2, 1987, S1–S19) — C*–C* 1.530, σ 0.015,
n 5777 (S6), C≈C of phenyl rings 1.384 / 0.013 / 3264 (S8), the C=O of ketones (C*)₂C=O 1.210 / 0.008 / 474 (S13),
Car–Cl with an ortho Cl 1.720 / 0.010 / 364 (S9); the kind of each bond of molecules whose chemistry fixes it (acetic
acid, methyl acetate, acetamide, nitrobenzene, dimethyl sulfone, pyridine, cyclopropane, 2,2,2-trifluorochloroethane);
z = (r − d)/σ by hand: a C–C of ethane stretched to 1.580 Å has z = (1.580 − 1.530)/0.015 = 3.3 — unusual; the crystal
structure of hexachlorobenzene (tests/data/crystal/clbenz.cif) — every bond found, none unusual, C–Cl as Car–Cl o-Cl₂.
"""

from pathlib import Path

import pytest

from math import cos, dist, pi, sin, sqrt

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import bond_lengths as bl


def test_the_rows_as_in_the_paper():
    assert bl.TABLE['C3-C3'][1:] == (1.530, 0.015, 5777, 'S6')
    assert bl.TABLE['Car~Car'][1:] == (1.384, 0.013, 3264, 'S8')
    assert bl.TABLE['C3-C=O ketone'][1:] == (1.210, 0.008, 474, 'S13')
    assert bl.TABLE['Car-Cl o'][1:] == (1.720, 0.010, 364, 'S9')
    for key, row in bl.TABLE.items():
        if '/1989' in row.page:  # Orpen et al. 1989
            assert 1.1 < row.d < 3.0 and 0 < row.sigma < 0.25 and row.n >= 4, key
            continue
        assert 0.9 < row.d < 2.2 and 0 < row.sigma < 0.05 and row.n >= 4, key
        assert row.page in {f'S{k}' for k in range(5, 18)}, key
    # Orpen et al. 1989, Table 3 (the first line of each metal): read off the pages
    assert bl.TABLE['CO:Cr'][1:] == (1.866, 0.037, 925, 'S11/1989')
    assert bl.TABLE['Cp:Fe'][1:] == (2.080, 0.035, 1309, 'S19–S20/1989')
    assert bl.TABLE['Cl:Pt'][1:] == (2.324, 0.038, 354, 'S65–S67/1989')
    assert bl.TABLE['PPh3:Rh'][1:] == (2.314, 0.050, 85, 'S55–S56/1989')
    assert bl.TABLE['CO C-O'][1:] == (1.145, 0.020, 10022, 'S11/1989')


def _kinds(smiles):
    from modules.compass.chemistry.formats_smiles import from_smiles

    molecule = from_smiles(smiles)
    found, missing = bl.check(molecule)
    s = [a.symbol for a in molecule.atoms]
    return {tuple(sorted((s[f.i], s[f.j]))) + (f.key,) for f in found}, missing


@pytest.mark.parametrize('smiles, expected', [
    ('CC(=O)O', {('C', 'C', 'C3-COOH'), ('C', 'O', 'C3-C(=O)OH'), ('C', 'O', 'C3-CO-OH'), ('H', 'O', 'O-H acid')}),
    ('CC(=O)OC', {('C', 'C', 'C3-COOC'), ('C', 'O', 'C3-C(=O)OC'), ('C', 'O', 'C3-CO-OC'), ('C', 'O', 'C3-O-CO')}),
    ('CC(=O)N', {('C', 'C', 'C3-CONH2'), ('C', 'O', 'C(=O)NH2'), ('C', 'N', 'CO-NH2'), ('H', 'N', 'N3-H')}),
    ('c1ccccc1[N+](=O)[O-]', {('C', 'N', 'Car-NO2'), ('N', 'O', 'NO2 Car'), ('C', 'C', 'Car~Car')}),
    ('CS(=O)(=O)C', {('C', 'S', 'C3-SO2'), ('O', 'S', 'S=O2')}),
    ('c1ccncc1', {('C', 'N', 'C~N'), ('C', 'H', 'Car-H')}),
    ('C1CC1', {('C', 'C', 'C3-C3 r3'), ('C', 'H', 'C3-H 2')}),
    ('ClCC(F)(F)F', {('C', 'Cl', 'C3-Cl 1'), ('C', 'F', 'C3-F3'), ('C', 'C', 'C3-C3')}),
])
def test_the_kind_of_each_bond(smiles, expected):
    found, missing = _kinds(smiles)
    assert expected <= found and not missing, (found, missing)


def test_z_and_the_unusual_bonds():
    hydrogens = [Atom('H', x, y, z) for x in (-0.36, 1.94) for y, z in ((1.03, 0), (-0.51, 0.89), (-0.51, -0.89))]
    ethane = Molecule('ethane', (Atom('C', 0, 0, 0), Atom('C', 1.58, 0, 0), *hydrogens))
    found, missing = bl.check(ethane)
    cc = next(f for f in found if f.key == 'C3-C3')
    assert cc.z == pytest.approx(10 / 3) and bl.unusual(found) == [cc] and not missing
    assert 'необычных (|z| ≥ 3): 1' in bl.text(ethane, found, missing)


def test_a_crystal_structure():
    from modules.compass.chemistry import crystal as cr, crystal_symmetry as cs

    path = Path(__file__).resolve().parents[1] / 'data' / 'crystal' / 'clbenz.cif'
    molecule, _ = cs.whole_molecules(cr.parse_cif(path.read_text()))
    found, missing = bl.check(molecule)
    assert len(found) == 24 and not missing and not bl.unusual(found)
    assert {f.key for f in found} == {'Car~Car', 'Car-Cl o'}


# -- complexes of ideal geometry (the metal rows of Orpen et al. 1989) ------------------------------------------------
def _chromium_hexacarbonyl(mc=1.91, co=1.14):
    atoms = [Atom('Cr', 0, 0, 0)]
    for axis in range(3):
        for sign in (1, -1):
            v = [0, 0, 0]
            v[axis] = sign
            atoms.append(Atom('C', *[mc * x for x in v]))
            atoms.append(Atom('O', *[(mc + co) * x for x in v]))
    return Molecule('Cr(CO)6', tuple(atoms))


def _ferrocene(fe_c=2.05, height=1.66, ch=1.08):
    r = sqrt(fe_c ** 2 - height ** 2)
    atoms = [Atom('Fe', 0, 0, 0)]
    for z in (height, -height):
        for k in range(5):
            a = 2 * pi * k / 5 + (0 if z > 0 else pi / 5)
            atoms.append(Atom('C', r * cos(a), r * sin(a), z))
            atoms.append(Atom('H', (r + ch) * cos(a), (r + ch) * sin(a), z))
    return Molecule('ferrocene', tuple(atoms))


def _ammine(n_pos, direction):
    """N at n_pos, its three H pointing away along direction (unit vector)."""
    dx, dy, dz = direction
    # two vectors perpendicular to direction
    p = (-dy, dx, 0) if abs(dz) < 0.9 else (0, -dz, dy)
    norm = sqrt(sum(x * x for x in p))
    p = [x / norm for x in p]
    q = (dy * p[2] - dz * p[1], dz * p[0] - dx * p[2], dx * p[1] - dy * p[0])
    out = []
    for k in range(3):
        a = 2 * pi * k / 3
        v = [0.34 * d + 0.95 * (cos(a) * pp + sin(a) * qq) for d, pp, qq in zip(direction, p, q)]
        out.append(Atom('H', *[n + x for n, x in zip(n_pos, v)]))
    return out


def _cisplatin(pt_cl=2.31, pt_n=2.05):
    atoms = [Atom('Pt', 0, 0, 0), Atom('Cl', pt_cl, 0, 0), Atom('Cl', 0, pt_cl, 0),
             Atom('N', -pt_n, 0, 0), Atom('N', 0, -pt_n, 0)]
    atoms += _ammine((-pt_n, 0, 0), (-1, 0, 0)) + _ammine((0, -pt_n, 0), (0, -1, 0))
    return Molecule('cisplatin', tuple(atoms))


def _pyridine_on(metal_pos, axis, mn=2.03, cc=1.39, cn=1.34):
    """A pyridine (regular hexagon, side cc) whose N is mn from metal_pos along axis (unit, in the xy plane)."""
    ax, ay = axis
    px, py = -ay, ax
    n = [metal_pos[0] + mn * ax, metal_pos[1] + mn * ay, 0]
    centre = [n[0] + cc * ax, n[1] + cc * ay, 0]
    atoms = [Atom('N', *n)]
    for k in range(1, 6):
        a = pi + 2 * pi * k / 6  # from the N side
        x, y = cc * cos(a), cc * sin(a)
        pos = [centre[0] + x * ax + y * px, centre[1] + x * ay + y * py, 0]
        atoms.append(Atom('C', *pos))
        h = [centre[0] + 2.47 * (cos(a) * ax + sin(a) * px), centre[1] + 2.47 * (cos(a) * ay + sin(a) * py), 0]
        atoms.append(Atom('H', *h))
    return atoms


def _pd_pyridine_chloride():
    atoms = [Atom('Pd', 0, 0, 0), Atom('Cl', 0, 2.30, 0), Atom('Cl', 0, -2.30, 0)]
    atoms += _pyridine_on((0, 0, 0), (1, 0)) + _pyridine_on((0, 0, 0), (-1, 0))
    return Molecule('trans-PdCl2(py)2', tuple(atoms))


def _nickel_hexaaqua(ni_o=2.06, oh=0.96):
    atoms = [Atom('Ni', 0, 0, 0)]
    for axis in range(3):
        for sign in (1, -1):
            v = [0, 0, 0]
            v[axis] = sign * ni_o
            atoms.append(Atom('O', *v))
            other = (axis + 1) % 3
            for s2 in (1, -1):
                h = list(v)
                h[axis] += sign * oh * cos(0.91)
                h[other] += s2 * oh * sin(0.91)
                atoms.append(Atom('H', *h))
    return Molecule('[Ni(H2O)6]2+', tuple(atoms))


def _pt_trimethylphosphine(pt_p=2.30, pc=1.82, ch=1.09):
    atoms = [Atom('Pt', 0, 0, 0), Atom('P', pt_p, 0, 0)]
    for k in range(3):
        a = 2 * pi * k / 3
        c = (pt_p + pc / 3, pc * 0.943 * cos(a), pc * 0.943 * sin(a))
        atoms.append(Atom('C', *c))
        for j in range(3):
            b = a + 2 * pi * j / 3
            atoms.append(Atom('H', c[0] + ch / 3, c[1] + ch * 0.943 * cos(b), c[2] + ch * 0.943 * sin(b)))
    return Molecule('Pt(PMe3)', tuple(atoms))


@pytest.mark.parametrize('build, expected', [
    (_chromium_hexacarbonyl, {'CO:Cr': 6, 'CO C-O': 6}),
    (_ferrocene, {'Cp:Fe': 10, 'Cp C-C': 10}),
    (_cisplatin, {'Cl:Pt': 2, 'NH3:Pt': 2, 'N3-H': 6}),
    (_pd_pyridine_chloride, {'Cl:Pd': 2, 'py:Pd': 2, 'py N-C2': 4, 'py C2-C3': 4, 'py C3-C4': 4, 'Car-H': 10}),
    (_nickel_hexaaqua, {'aqua:Ni': 6}),
    (_pt_trimethylphosphine, {'PMe3:Pt': 1, 'PMe3 P-C': 3, 'C3-H 3': 9}),
])
def test_the_bonds_of_metal_complexes(build, expected):
    molecule = build()
    found, missing = bl.check(molecule)
    counts = {}
    for f in found:
        counts[f.key] = counts.get(f.key, 0) + 1
    assert counts == expected, (counts, missing)
    assert not bl.unusual(found)
    # the C–H of Cp and the O–H of water have no row: listed, not guessed
    assert len(missing) == {'ferrocene': 10, '[Ni(H2O)6]2+': 12}.get(molecule.title, 0)


def test_z_of_a_metal_bond_and_the_note():
    molecule = _chromium_hexacarbonyl(mc=1.866 + 0.037 * 4)  # Cr–C four σ long
    found, missing = bl.check(molecule)
    assert all(f.z == pytest.approx(4.0) for f in found if f.key == 'CO:Cr')
    text = bl.text(molecule, found, missing)
    assert 'Orpen et al.' in text and 'S11/1989' in text


@pytest.mark.parametrize('smiles, expected', [
    # Allen et al. 1987, «in selected non-fused heterocycles», numbered from the heteroatom
    ('c1cc[nH]c1', {'pyrrole N1-C2': 2, 'pyrrole C2-C3': 2, 'pyrrole C3-C4': 1}),
    ('Cn1cccc1', {'pyrrole N1-C2': 2, 'pyrrole C2-C3': 2, 'pyrrole C3-C4': 1}),
    ('c1ccoc1', {'furan O1-C2': 2, 'furan C2-C3': 2, 'furan C3-C4': 1}),
    ('c1ccsc1', {'thiophene S1-C2': 2, 'thiophene C2-C3': 2, 'thiophene C3-C4': 1}),
    ('c1cn[nH]c1', {'pyrazole N1-N2': 1, 'pyrazole N2-C3': 1, 'pyrazole C3-C4': 1, 'pyrazole C4-C5': 1,
                    'pyrazole N1-C5': 1}),
    ('c1c[nH]cn1', {'imidazole N1-C2': 1, 'imidazole C2-N3': 1, 'imidazole N3-C4': 1, 'imidazole C4-C5': 1,
                    'imidazole N1-C5': 1}),
    ('c1cnoc1', {'isoxazole O1-N2': 1, 'isoxazole N2-C3': 1, 'isoxazole C3-C4': 1, 'isoxazole C4-C5': 1,
                 'isoxazole O1-C5': 1}),
    ('c1ccc2[nH]ccc2c1', {}),  # indole: fused — no row of the pyrrole
    ('c1cocn1', {}),  # oxazole: no row in the paper
])
def test_the_five_membered_rings(smiles, expected):
    from collections import Counter

    from modules.compass.chemistry.formats_smiles import from_smiles

    found, _ = bl.check(from_smiles(smiles))
    rings = Counter(f.key for f in found if f.key.split()[0] in bl.FIVE)
    assert dict(rings) == expected


def test_the_positions_in_substituted_rings():
    # the methyl marks the position: 3-methylpyrazole — its carbon is C3 (N2=C3); 4-methyl-1H-imidazole — C4 (N3–C4)
    from modules.compass.chemistry.formats_smiles import from_smiles

    for smiles, key in (('Cc1cc[nH]n1', 'pyrazole N2-C3'), ('Cc1c[nH]cn1', 'imidazole N3-C4')):
        molecule = from_smiles(smiles)
        found, _ = bl.check(molecule)
        methyl_carbon = 1  # the ring atom after the methyl in the SMILES
        assert any(f.key == key and methyl_carbon in (f.i, f.j) for f in found), (smiles, key)
    assert bl.TABLE['thiophene S1-C2'][1:] == (1.712, 0.013, 60, 'S14')
    assert bl.TABLE['imidazole C2-N3'][1:] == (1.313, 0.011, 44, 'S11')
    assert bl.TABLE['isoxazole O1-N2'][1:] == (1.425, 0.010, 9, 'S15')


def _attach(smiles, metal, donors, d):
    """A ligand from SMILES with a metal d from each donor atom (index), along the donor's free direction."""
    from modules.compass.chemistry.formats_smiles import from_smiles

    molecule = from_smiles(smiles)
    xyz = [(a.x, a.y, a.z) for a in molecule.atoms]
    atoms = list(molecule.atoms)
    for k in donors:
        near = [j for j in range(len(xyz))
                if j != k and dist(xyz[j], xyz[k]) < (1.2 if atoms[j].symbol == 'H' else 1.9)]
        v = [xyz[k][c] - sum(xyz[j][c] for j in near) / len(near) for c in range(3)]
        norm = sqrt(sum(x * x for x in v))
        atoms.append(Atom(metal, *[xyz[k][c] + d * v[c] / norm for c in range(3)]))
    return Molecule(smiles, tuple(atoms))


def _chelate(smiles, metal, donors, d):
    """A ligand with a metal d from both donors, on the side away from the ligand's centre."""
    from modules.compass.chemistry.formats_smiles import from_smiles

    molecule = from_smiles(smiles)
    xyz = [(a.x, a.y, a.z) for a in molecule.atoms]
    a, b = xyz[donors[0]], xyz[donors[1]]
    mid = [(x + y) / 2 for x, y in zip(a, b)]
    ab = [y - x for x, y in zip(a, b)]
    centre = [sum(p[c] for p in xyz) / len(xyz) for c in range(3)]
    u = [m - c for m, c in zip(mid, centre)]
    t = sum(x * y for x, y in zip(u, ab)) / sum(x * x for x in ab)
    u = [x - t * y for x, y in zip(u, ab)]
    norm = sqrt(sum(x * x for x in u))
    h = sqrt(max(d * d - dist(a, b) ** 2 / 4, 0.01))
    return Molecule(smiles, molecule.atoms + (Atom(metal, *[m + h * x / norm for m, x in zip(mid, u)]),))


def _acac_chromium():
    # the planar ring Cr–O 1.95, O–Cα 1.26, Cα–Cβ 1.40, Cα–CH₃ 1.52
    atoms = [Atom('Cr', 0, 0, 0), Atom('O', -1.40, 1.35, 0), Atom('O', 1.40, 1.35, 0), Atom('C', -1.22, 2.60, 0),
             Atom('C', 1.22, 2.60, 0), Atom('C', 0, 3.29, 0), Atom('H', 0, 4.37, 0), Atom('C', -2.52, 3.38, 0),
             Atom('C', 2.52, 3.38, 0)]
    for x in (-2.52, 2.52):
        s = 1 if x > 0 else -1
        atoms += [Atom('H', x + s * 0.55, 3.38 + 0.90, 0.30), Atom('H', x + s * 0.55, 3.38 - 0.60, 0.80),
                  Atom('H', x - s * 0.20, 3.38 - 0.25, -1.03)]
    return Molecule('Cr(acac)', tuple(atoms))


def _arene_chromium(methyl=False, cr_c=2.20, cc=1.40):
    h = sqrt(cr_c ** 2 - cc ** 2)
    atoms = [Atom('Cr', 0, 0, h)]
    for k in range(6):
        a = 2 * pi * k / 6
        atoms.append(Atom('C', cc * cos(a), cc * sin(a), 0))
        if methyl and k == 0:
            atoms.append(Atom('C', 2.91, 0, 0))
            atoms += [Atom('H', 3.27, 0, 1.03), Atom('H', 3.27, 0.89, -0.51), Atom('H', 3.27, -0.89, -0.51)]
        else:
            atoms.append(Atom('H', 2.48 * cos(a), 2.48 * sin(a), 0))
    return Molecule('η6-toluene-Cr' if methyl else 'η6-benzene-Cr', tuple(atoms))


def _index(smiles, symbol, n=0):
    from modules.compass.chemistry.formats_smiles import from_smiles

    return [k for k, a in enumerate(from_smiles(smiles).atoms) if a.symbol == symbol][n]


@pytest.mark.parametrize('build, expected', [
    # Orpen et al. 1989 (0.282.0): the class of each ligand and the bonds inside it
    (lambda: _attach('CC#N', 'Cu', [_index('CC#N', 'N')], 2.12), {'NCR:Cu': 1, 'NCR N-C': 1}),
    (lambda: _attach('[C-]#[N+]C', 'Mo', [0], 2.11), {'CNR:Mo': 1, 'CNR C-N': 1}),
    (lambda: _attach('C[O-]', 'Mo', [_index('C[O-]', 'O')], 1.91), {'OR:Mo': 1, 'OR O-C': 1}),
    (lambda: _attach('C[S-]', 'Fe', [_index('C[S-]', 'S')], 2.27), {'SR:Fe': 1, 'SR S-C': 1}),
    (lambda: _attach('c1ccccc1[S-]', 'Fe', [_index('c1ccccc1[S-]', 'S')], 2.30), {'SAr:Fe': 1, 'SAr S-C': 1}),
    (lambda: _attach('CC(=O)[O-]', 'Co', [3], 1.99), {'OAc:Co': 1, 'OAc O-C': 1, 'OAc C=O': 1, 'OAc C-C': 1}),
    (lambda: _attach('CC(=O)[O-]', 'Rh', [2, 3], 2.04), {'mu-OAc:Rh': 2, 'mu-OAc O-C': 2, 'mu-OAc C-C': 1}),
    (lambda: _attach('CCC(=O)[O-]', 'Cu', [4], 2.02), {'O2CR:Cu': 1, 'O2CR O-C': 1, 'O2CR C=O': 1, 'O2CR C-C': 1}),
    (lambda: _attach('c1ccccc1C(=O)[O-]', 'Cu', [8], 1.99),
     {'O2CAr:Cu': 1, 'O2CAr O-C': 1, 'O2CAr C=O': 1, 'O2CAr C-C': 1}),
    (lambda: _chelate('c1cnc2c(c1)ccc1cccnc12', 'Cu', [_index('c1cnc2c(c1)ccc1cccnc12', 'N', 0),
                                                       _index('c1cnc2c(c1)ccc1cccnc12', 'N', 1)], 2.06),
     {'phen:Cu': 2, 'phen N-C': 4, 'phen C-C': 1}),
    (_acac_chromium, {'acac:Cr': 2, 'acac O-C': 2, 'acac C-C': 2, 'acac C-R': 2}),
    (_arene_chromium, {'C6H6:Cr': 6, 'C6H6 C-C': 6}),
    (lambda: _arene_chromium(methyl=True), {'C6R6:Cr': 6, 'C6R6 C-C': 6}),
])
def test_the_further_ligands(build, expected):
    found, _ = bl.check(build())
    counts = {}
    for f in found:
        if f.key.split(':')[0].split()[0] in bl.METAL_CLASSES:
            counts[f.key] = counts.get(f.key, 0) + 1
    assert counts == expected


def test_the_further_rows_as_in_the_paper():
    # Orpen et al. 1989, Table 3, read off the pages: the first line of the metal
    assert bl.TABLE['phen:Cu'][1:] == (2.059, 0.069, 51, 'S32–S33/1989')
    assert bl.TABLE['acac:Cr'][1:] == (1.959, 0.008, 39, 'S45/1989')
    assert bl.TABLE['mu-OAc:Rh'][1:] == (2.038, 0.025, 97, 'S42/1989')
    assert bl.TABLE['C6R6:Cr'][1:] == (2.216, 0.045, 412, 'S22/1989')
    assert bl.TABLE['mu-SR:Fe'][1:] == (2.298, 0.059, 109, 'S59/1989')
    assert bl.TABLE['OR:Mo'][1:] == (1.911, 0.046, 114, 'S39/1989')
    assert bl.TABLE['CNR C-N'][1:] == (1.149, 0.016, 220, 'S10/1989')


def _eta2(metal='Pt', substituents=0, alkyne=False):
    """A C=C (C≡C) along x under the metal; substituents — how many H of the right-hand carbon are methyls."""
    if alkyne:
        atoms = [Atom(metal, 0, 0, 2.0), Atom('C', -0.64, 0, 0), Atom('C', 0.64, 0, 0), Atom('C', -1.95, 0, -0.5),
                 Atom('C', 1.95, 0, -0.5)]
        for x, s in ((-1.95, -1), (1.95, 1)):
            atoms += [Atom('H', x + s * 0.5, 0, 0.4), Atom('H', x + s * 0.4, 0.9, -1.0),
                      Atom('H', x + s * 0.4, -0.9, -1.0)]
        return Molecule(f'{metal}-MeC≡CMe', tuple(atoms))
    atoms = [Atom(metal, 0, 0, 2.10), Atom('C', -0.70, 0, 0), Atom('C', 0.70, 0, 0)]
    for x, s in ((-0.70, -1), (0.70, 1)):
        for k, (y, z) in enumerate(((0.92, -0.3), (-0.92, -0.3))):
            if x > 0 and k < substituents:
                c = (x + s * 0.85, y * 1.4, z * 1.4)
                atoms += [Atom('C', *c), Atom('H', c[0] + 0.6, c[1], c[2] + 0.8),
                          Atom('H', c[0] + 0.6, c[1] + 0.6, c[2] - 0.6), Atom('H', c[0] + 0.4, c[1] - 0.6, c[2] - 0.7)]
            else:
                atoms.append(Atom('H', x + s * 0.55, y, z))
    return Molecule(f'{metal}-ethene+{substituents}Me', tuple(atoms))


def _phenoxide(co=1.32, cu_o=1.91):
    """PhO–Cu in the xy plane, the ring a regular hexagon of 1.39 Å."""
    atoms = [Atom('Cu', -co - cu_o, 0, 0), Atom('O', -co, 0, 0)]
    for k in range(6):
        a = pi + 2 * pi * k / 6
        x, y = 1.39 + 1.39 * cos(a), 1.39 * sin(a)
        atoms.append(Atom('C', x, y, 0))
        if k:
            atoms.append(Atom('H', 1.39 + 2.47 * cos(a), 2.47 * sin(a), 0))
    return Molecule('PhO-Cu', tuple(atoms))


@pytest.mark.parametrize('build, expected', [
    # Orpen et al. 1989 (0.283.0): η²-alkenes by the carbons on the double bond, alkynes, aryloxides, chelates
    (lambda: _eta2('Pt'), {'C2H4:Pt': 2, 'C2H4 C=C': 1}),  # Zeise's anion without its Cl
    (lambda: _eta2('Pt', 1), {'CH2CHR:Pt': 2, 'CH2CHR C=C': 1}),
    (lambda: _eta2('Fe', 2), {'CH2CR2:Fe': 2, 'CH2CR2 C=C': 1}),
    (lambda: _eta2('W', alkyne=True), {'alkyne:W': 2, 'alkyne C=C': 1}),
    (lambda: _attach('c1ccccc1[O-]', 'Cu', [_index('c1ccccc1[O-]', 'O')], 1.91), {'OAr:Cu': 1, 'OAr O-C': 1}),
    (lambda: _phenoxide(1.28), {'OAr:Cu': 1, 'OAr O-C': 1}),  # a short C–O: perceived C=O, the ring still a phenyl
    (lambda: _chelate('CC(=O)[O-]', 'U', [2, 3], 2.47), {'chel-OAc:U': 2, 'chel-OAc O-C': 2, 'chel-OAc C-C': 1}),
])
def test_alkenes_alkynes_and_chelates(build, expected):
    molecule = build()
    found, missing = bl.check(molecule)
    counts = {}
    for f in found:
        if f.key.split(':')[0].split()[0] in bl.METAL_CLASSES:
            counts[f.key] = counts.get(f.key, 0) + 1
    assert counts == expected
    metals = [k for k, a in enumerate(molecule.atoms) if a.symbol in bl.METALS]
    assert not any(i in metals or j in metals for i, j, _ in missing)  # the C of the chelate: no false M–C


def test_the_rows_of_0_283():
    assert bl.TABLE['C2H4:Pt'][1:] == (2.172, 0.042, 28, 'S15–S16/1989')
    assert bl.TABLE['CHRCHR:Rh'][1:] == (2.157, 0.049, 206, 'S16/1989')
    assert bl.TABLE['alkyne C=C'][1:] == (1.285, 0.030, 73, 'S17/1989')
    assert bl.TABLE['OAr:Co'][1:] == (1.907, 0.051, 93, 'S40/1989')
    assert bl.TABLE['chel-OAc:U'][1:] == (2.467, 0.025, 20, 'S42/1989')
