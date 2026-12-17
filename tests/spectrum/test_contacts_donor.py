"""The type of the donor atom of a bond of a metal (modules/spectrum/analysis/contacts.py: donor_kind, DONORS).

Oracles: by hand, from the structures — a copper glycinate with a water and a chloride built by its coordinates (the
amine N has C and two H, the bound O a carbon with a second O, the water O two H, Cl nothing); small molecules by their
SMILES: what a chemist calls each atom.
"""

import pytest

from azimuth.core import read_xyz
from modules.compass.chemistry import formats
from modules.spectrum.analysis import contacts

GLYCINATE = """14
Cu glycinate
Cu 0.000 0.000 0.000
N  1.400 1.450 0.000
H  1.200 2.050 0.800
H  1.200 2.050 -0.800
C  2.780 0.950 0.000
H  3.300 1.300 0.900
H  3.300 1.300 -0.900
C  2.700 -0.580 0.000
O  1.520 -1.100 0.000
O  3.720 -1.270 0.000
O  -1.400 -1.400 0.000
H  -1.300 -2.000 0.760
H  -1.300 -2.000 -0.760
Cl -1.600 1.600 0.000
"""


def test_the_donor_atoms_of_a_glycinate_are_named_by_themselves():
    """The owner, 2026-12-17: the amine nitrogen of glycinate stood as «анион» — the charge of its ligand."""
    molecule = read_xyz(GLYCINATE)
    found = {f'{molecule.atoms[c.acceptor].symbol}{c.acceptor + 1}': c.donor_kind
             for c in contacts.classify(molecule) if c.kind in ('coordination', 'ionic')}
    assert found == {'N2': 'amine', 'O9': 'carboxylate', 'O11': 'water', 'Cl14': 'halide'}
    header, rows = contacts.table(contacts.classify(molecule), [a.symbol for a in molecule.atoms])
    assert header[-2:] == ['Донорный атом', 'q(донора), e']
    named = {row[1].split('–')[-1].split()[0]: row[-2] for row in rows if row[-2]}
    assert set(named.values()) == {'N амина', 'O карбоксилата', 'O воды', 'галогенид'}
    assert all(row[-1] == '' for row in rows)  # no AIM charges without the basins


@pytest.mark.parametrize('smiles, atom, kind', [
    ('CC(=O)C', 'O', 'carbonyl'), ('c1ccncc1', 'N', 'imine'), ('CC#N', 'N', 'nitrile'), ('CP(C)(C)=O', 'O', 'phosphoryl'),
    ('CP(C)C', 'P', 'phosphine'), ('CSC', 'S', 'thioether'), ('C[S-]', 'S', 'thiolate'), ('CC(=O)N(C)C', 'O', 'amide'),
    ('C[O-]', 'O', 'alkoxide'), ('[O-]c1ccccc1', 'O', 'alkoxide'), ('COC', 'O', 'ether'), ('CO', 'O', 'alcohol'),
    ('O', 'O', 'water'), ('N', 'N', 'amine'), ('CN(C)C', 'N', 'amine'), ('CS(C)=O', 'O', 'sulfur_oxo'),
])
def test_small_molecules(smiles, atom, kind):
    made = formats.from_smiles(smiles)
    molecule = made[0] if isinstance(made, tuple) else made
    symbols = [a.symbol for a in molecule.atoms]
    xyz = [tuple(float(v) for v in a.position) for a in molecule.atoms]
    neighbours = contacts._bonds(symbols, xyz)
    found = {contacts.donor_kind(k, symbols, neighbours, xyz) for k in range(len(symbols)) if symbols[k] == atom}
    assert found == {kind} and kind in contacts.DONORS
