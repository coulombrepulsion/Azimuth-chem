"""The bonds of metals on the model (builder.RADII — the covalent radii of all elements, Cordero et al. 2008).

Oracles: ferrocene of the tests (ORCA, HF/def2-SVP, eclipsed D5h) — Fe bonded to the ten C of its rings (Fe–C about
2.05 Å; the radii 1.32 + 0.76 = 2.08 Å, × 1.22), 30 bonds in all (10 C–C, 10 C–H, 10 Fe–C), no Fe–H (the H of the rings
are 2.9 Å from Fe); a Zn–O of 1.94 Å is a bond; Na and Cl 5 Å apart are not; a new single bond Fe–C is built 2.08 Å
long (was 0.8 + 0.76 = 1.56 Å, the default radius of an element without one)."""

import re
from pathlib import Path

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import builder

ROOT = Path(__file__).resolve().parents[2]


def ferrocene():
    text = (ROOT / 'tests' / 'data' / 'orbital_symmetry_groups' / 'Fc_eclipsed_D5h_HF_def2-SVP.inp').read_text()
    atoms = [Atom(m.group(1), *(float(m.group(k)) for k in (2, 3, 4)))
             for m in re.finditer(r'^\s*([A-Z][a-z]?)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s*$', text, re.M)]
    return Molecule('ferrocene', tuple(atoms), None)


def test_ferrocene_has_its_iron_bonded_to_the_rings():
    molecule = ferrocene()
    bonds = builder.connections(molecule)
    kinds = {}
    for i, j, _ in bonds:
        key = '-'.join(sorted((molecule.atoms[i].symbol, molecule.atoms[j].symbol)))
        kinds[key] = kinds.get(key, 0) + 1
    assert kinds == {'C-C': 10, 'C-H': 10, 'C-Fe': 10}


def test_a_zinc_oxygen_bond_and_ions_far_apart():
    zn = Molecule('ZnO', (Atom('Zn', 0, 0, 0), Atom('O', 1.94, 0, 0)), None)
    assert len(builder.connections(zn)) == 1
    far = Molecule('NaCl', (Atom('Na', 0, 0, 0), Atom('Cl', 5.0, 0, 0)), None)
    assert builder.connections(far) == ()
    assert abs(builder.bond_length('Fe', 'C') - 2.08) < 1e-9
    assert builder.RADII['H'] == 0.31 and builder.RADII['Cs'] == 2.44
