"""The representations of the orbitals of linear molecules (modules/spectrum/analysis/orbital_symmetry.py: Linear,
from_geometry) — σ, π, δ … with g/u for D∞h.

Data: ORCA 6.0.1, HF/def2-SVP, tests/data/orbital_symmetry_linear (README there): N₂ along z, CO along (1, 1, 0), CO₂
along x, HCN along (1, 2, 2), C₂H₂ along y — and CO₂, HCN with UseSym and print[P_OrbEn] 2 (ORCA labels all the
orbitals in D2h, C2v).
Oracles, independent of the code under test:
  * ORCA's own labels in the abelian subgroup: each orbital of Azimuth's kind must have one of the labels it
    correlates with (D∞h → D2h with the axis z: σg → ag, σu → b1u, πu → b2u or b3u, πg → b2g or b3g, δg → ag or b1g,
    δu → au or b1u; C∞v → C2v: σ → a1, π → b1 or b2, δ → a1 or a2);
  * the counting: a function of l on the axis with |m| gives |λ| = |m| (|m| > 0: a pair); one at the centre of D∞h has
    the parity (−1)^l, a pair of atoms exchanged by i gives g and u alike;
  * the textbook: CO₂ HOMO 1πg, CO HOMO 5σ, HCN HOMO 1π, C₂H₂ HOMO 1πu (Herzberg; Albright, Burdett, Whangbo).
"""

import collections
import dataclasses
import re
from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.analysis import orbital_symmetry as osym
from modules.spectrum.readers import orbital_files as of

LINEAR = Path(__file__).resolve().parents[1] / 'data' / 'orbital_symmetry_linear'
CASES = [('N2', 'D∞h', '1πu'), ('CO', 'C∞v', '5σ'), ('CO2', 'D∞h', '1πg'), ('HCN', 'C∞v', '1π'),
         ('C2H2', 'D∞h', '1πu')]
ALLOWED = {'σg': {'ag'}, 'σu': {'b₁u'}, 'πu': {'b₂u', 'b₃u'}, 'πg': {'b₂g', 'b₃g'}, 'δg': {'ag', 'b₁g'},
           'δu': {'au', 'b₁u'}, 'σ': {'a₁'}, 'π': {'b₁', 'b₂'}, 'δ': {'a₁', 'a₂'}}


def _read(name):
    return of.read_orca((LINEAR / f'{name}_HF_def2-SVP.out').read_text())


def _kind(label):
    return label.lstrip('0123456789')


def _expected(orbital_set, inversion):
    positions = np.array([a.position for a in orbital_set.molecule.atoms])
    centre = positions.mean(axis=0) if inversion else None
    counts = collections.Counter()
    for shell in orbital_set.shells:
        ls = [shell.l] if shell.pure or shell.l < 2 else range(shell.l, -1, -2)
        for l in ls:
            for m in range(l + 1):
                name, size = 'σπδφγη'[m], 1 if m == 0 else 2
                if not inversion:
                    counts[name] += size
                elif np.linalg.norm(positions[shell.centre] - centre) < 0.01:
                    counts[name + ('g' if l % 2 == 0 else 'u')] += size
                else:  # one of a pair: half of g and u
                    counts[name + 'g'] += size / 2
                    counts[name + 'u'] += size / 2
    return {k: int(v) for k, v in counts.items() if v}


@pytest.mark.parametrize('name, group, homo', CASES)
def test_the_linear_molecules(name, group, homo):
    orbital_set = _read(name)
    found, found_group = osym.from_geometry(orbital_set)
    assert found_group == group and found.symmetry_source == 'azimuth'
    labels = [o.symmetry for o in found.orbitals]
    assert all(labels)
    assert dict(collections.Counter(_kind(x) for x in labels)) == _expected(orbital_set, group == 'D∞h')
    for label, n in collections.Counter(labels).items():  # σ alone, π, δ … a pair with one number
        assert n == (1 if _kind(label).startswith('σ') else 2), (label, n)
    occupied = [o.symmetry for o in found.orbitals if o.occupation > 0]
    assert occupied[-1] == homo


@pytest.mark.parametrize('name', ['CO2_usesym', 'HCN_usesym'])
def test_against_the_labels_of_orca(name):
    path = LINEAR / f'{name}_HF_def2-SVP.out'
    own = of.read_orca(path.read_text())
    text = path.read_text()
    block = text[text.rindex('ORBITAL ENERGIES'):]
    orca = [_kind(of.mulliken(w)) for w in re.findall(r'^\s*\d+\s+\S+\s+\S+\s+\S+\s+(\d+-\w+)\s*$', block, re.M)]
    blank = dataclasses.replace(own, point_group='', symmetry_source='', orbitals=tuple(
        dataclasses.replace(o, symmetry='') for o in own.orbitals))
    found, group = osym.from_geometry(blank)
    assert group in ('D∞h', 'C∞v') and len(orca) == len(found.orbitals)
    for k, (o, x) in enumerate(zip(found.orbitals, orca)):
        assert x in ALLOWED[_kind(o.symmetry)], (k, o.symmetry, x)


def test_the_label_shows_the_group():
    found = osym.label(_read('CO2'))
    assert found.point_group == 'D∞h' and found.orbitals[-1].symmetry


@pytest.mark.parametrize('name, mixed, label', [('N2', [4, 5, 6], '3σg+1πu'), ('CO2', [6, 7, 8], '3σu+1πu')])
def test_a_mixed_set_of_a_linear_molecule(name, mixed, label):
    """ORCA keeps σ and π apart; a set mixed by hand (the same energy, an orthogonal rotation of the three) stands for
    what another program may give: one composite label, the numbers of the rest as before."""
    orbital_set = _read(name)
    before = [o.symmetry for o in osym.from_geometry(orbital_set)[0].orbitals]
    rotation, _ = np.linalg.qr(np.random.default_rng(5).normal(size=(3, 3)))
    coefficients = orbital_set.coefficients.copy()
    coefficients[:, mixed] = coefficients[:, mixed] @ rotation
    energy = orbital_set.orbitals[mixed[0]].energy
    orbitals = tuple(dataclasses.replace(o, energy=energy) if k in mixed else o
                     for k, o in enumerate(orbital_set.orbitals))
    found, _ = osym.from_geometry(dataclasses.replace(orbital_set, coefficients=coefficients, orbitals=orbitals))
    after = [o.symmetry for o in found.orbitals]
    assert [after[k] for k in mixed] == [label] * 3
    assert sorted(label.split('+')) == sorted({before[k] for k in mixed})
    assert all(a == b for k, (a, b) in enumerate(zip(after, before)) if k not in mixed)
