"""The approximate labels of the orbitals of a geometry a little off its group (modules/spectrum/analysis/
orbital_symmetry.py: approximate); the checkbox of the orbital window — tests/gui/test_orbital_symmetry_window.py.

Data: ORCA 6.0.1, HF/def2-SVP, tests/data/orbital_symmetry_approximate (README there): water, ammonia and benzene with
one atom moved by 0.12–0.18 Å, water with one H moved by 0.5 Å.
Oracles, independent of the code under test: the exact labels of the symmetric molecules
(tests/data/orbital_symmetry, from_geometry — checked against ORCA and the textbooks in 0.273.0): the approximate
label of each occupied orbital of the distorted one (and of the first virtual ones) must be that label with «≈»; the
six C 1s of the distorted benzene, localised by the distortion, one composite set a₁g + e₂g + b₁u + e₁u (the 1s of six
equivalent atoms); a distortion of 0.5 Å — no group above Cs within 0.3 Å, no approximate labels.
"""

from pathlib import Path

import pytest

from modules.spectrum.analysis import orbital_symmetry as osym
from modules.spectrum.readers import orbital_files as of

DATA = Path(__file__).resolve().parents[1] / 'data'


def _read(folder, name):
    return of.read_orca((DATA / folder / f'{name}_HF_def2-SVP.out').read_text())


@pytest.mark.parametrize('name, exact, group, first', [
    ('H2O_distorted', 'H2O', 'C2v', 0), ('NH3_distorted', 'NH3', 'C3v', 0), ('C6H6_distorted', 'C6H6', 'D6h', 6)])
def test_the_labels_of_the_symmetric_molecule(name, exact, group, first):
    distorted = _read('orbital_symmetry_approximate', name)
    strict, _ = osym.from_geometry(distorted)
    assert any(not o.symmetry for o in strict.orbitals)  # the exact labels leave orbitals out
    found, found_group, deviation = osym.approximate(distorted)
    assert found_group == group and 0.05 < deviation < 0.3 and found.symmetry_source == 'approximate'
    reference = [o.symmetry for o in osym.from_geometry(_read('orbital_symmetry', exact))[0].orbitals]
    labels = [o.symmetry for o in found.orbitals]
    occupied = sum(o.occupation > 0 for o in found.orbitals)
    assert all(x.startswith('≈') for x in labels if x)
    assert [x[1:] for x in labels[first:occupied + 2]] == reference[first:occupied + 2]
    if name == 'C6H6_distorted':
        assert set(labels[:6]) == {'≈1a₁g+1e₂g+1b₁u+1e₁u'}


def test_no_approximate_group():
    assert osym.approximate(_read('orbital_symmetry_approximate', 'H2O_far')) is None
    assert osym.approximate(_read('orbital_symmetry', 'H2O')) is None  # symmetric: the exact labels suffice

