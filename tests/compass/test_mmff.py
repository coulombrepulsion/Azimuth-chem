"""MMFF94 by RDKit (mmff.py, rdkit_mmff.py), where RDKit is found on the computer.

Oracles: ethane, its C–C stretched to 1.80 Å, comes back to the MMFF94 minimum 1.51 ± 0.02 Å (Halgren 1996: C–C of
alkanes about 1.51–1.53 Å) and C–H 1.09 ± 0.01 Å, the energy lower than at the start; with the hydrogens of one carbon
selected the other atoms keep their coordinates exactly; a structure MMFF94 has no type for (a hydrogen with two
bonds) is refused with RDKit's reason; an unknown variant is refused before RDKit.
"""

import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import embed3d, mmff


def _ethane(cc=1.80):
    """Ethane of from_smiles with its second carbon and the hydrogens on it moved along C–C to make it cc Å long:
    (molecule, (c1, c2), the atoms of the second CH₃)."""
    from modules.compass.chemistry import formats

    made = formats.from_smiles('CC')
    c1, c2 = (k for k, a in enumerate(made.atoms) if a.symbol == 'C')
    side = {c2} | {i + j - c2 for i, j, _ in made.bonds if c2 in (i, j) and made.atoms[i + j - c2].symbol == 'H'}
    axis = [q - p for p, q in zip(made.atoms[c1].position, made.atoms[c2].position)]
    length = sum(x * x for x in axis) ** 0.5
    move = [x / length * (cc - length) for x in axis]
    atoms = tuple(Atom(t.symbol, *(p + (m if k in side else 0.0) for p, m in zip(t.position, move)))
                  for k, t in enumerate(made.atoms))
    return Molecule('ethane', atoms, made.bonds), (c1, c2), side


def _distance(m, i, j):
    return sum((p - q) ** 2 for p, q in zip(m.atoms[i].position, m.atoms[j].position)) ** 0.5


def test_mmff_of_rdkit():
    python = embed3d.find_python(None)
    if python is None:
        pytest.skip('no Python with RDKit on this computer')
    ethane, (c1, c2), side = _ethane()
    assert abs(_distance(ethane, c1, c2) - 1.80) < 1e-6
    found = mmff.optimize(python, ethane)
    assert abs(_distance(found.molecule, c1, c2) - 1.51) < 0.02 and found.energy < found.start and found.converged
    hydrogens = [k for k, a in enumerate(found.molecule.atoms) if a.symbol == 'H']
    assert all(abs(min(_distance(found.molecule, h, c) for c in (c1, c2)) - 1.09) < 0.01 for h in hydrogens)
    assert found.molecule.bonds == ethane.bonds
    moving = sorted(side - {c2})  # the hydrogens of the second carbon only
    held = mmff.optimize(python, ethane, selected=moving)
    assert all(held.molecule.atoms[k].position == pytest.approx(ethane.atoms[k].position, abs=1e-4)
               for k in range(len(ethane.atoms)) if k not in moving)
    odd = Molecule('odd', (Atom('H', 0, 0, 0), Atom('H', 0.9, 0, 0), Atom('H', -0.9, 0, 0)), ((0, 1, 1), (0, 2, 1)))
    with pytest.raises(ValueError, match='MMFF94'):
        mmff.optimize(python, odd)


def test_an_unknown_variant():
    with pytest.raises(ValueError):
        mmff.optimize('python', _ethane()[0], variant='MMFF95')


def test_mmff_while_building():
    # 0.326.0: a process of RDKit kept running (rdkit_mmff.py --serve) — the same ethane comes back to 1.51 Å, a second
    # request is answered by the same process; the atoms held stay; an atom without parameters is said, the process
    # goes on; cleanup.tidy_new(field='mmff') moves the new atoms by it
    python = embed3d.find_python(None)
    if python is None:
        pytest.skip('no Python with RDKit on this computer')
    ethane, (c1, c2), side = _ethane()
    found = mmff.live(python, ethane, range(len(ethane.atoms)), steps=500)
    assert abs(_distance(found, c1, c2) - 1.51) < 0.02 and found.bonds == ethane.bonds
    first = mmff.server(python)
    moving = sorted(side - {c2})
    held = mmff.live(python, ethane, moving)
    assert mmff.server(python) is first and first.alive()
    assert all(held.atoms[k].position == pytest.approx(ethane.atoms[k].position, abs=1e-4)
               for k in range(len(ethane.atoms)) if k not in moving)
    odd = Molecule('odd', (Atom('H', 0, 0, 0), Atom('H', 0.9, 0, 0), Atom('H', -0.9, 0, 0)), ((0, 1, 1), (0, 2, 1)))
    with pytest.raises(ValueError, match='MMFF94'):
        mmff.live(python, odd, (0, 1, 2))
    assert first.alive()
    from modules.compass.chemistry import cleanup, formats

    propane = formats.from_smiles('CCC')
    carbons = [k for k, a in enumerate(propane.atoms) if a.symbol == 'C']
    bent = Molecule('propane', tuple(Atom(a.symbol, a.x + (0.4 if k == carbons[2] else 0.0), a.y, a.z)
                                     for k, a in enumerate(propane.atoms)), propane.bonds)
    tidy = cleanup.tidy_new(bent, [carbons[2]], field='mmff', python=python)
    assert abs(_distance(tidy, carbons[1], carbons[2]) - 1.52) < 0.03
    first.close()
    assert mmff.server(python) is not first and mmff.server(python).alive()  # started again when it died
