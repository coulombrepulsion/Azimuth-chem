"""The point group of molecules too large for Compass (modules/spectrum/analysis/orbital_symmetry.py: group_of,
_large) and the representations of their orbitals.

Oracles, independent of the code under test:
  * Compass's analysis (modules/compass/chemistry/symmetry.analyze) of every molecule it takes — the same group and
    the same 3×3 matrices from _large;
  * molecules built from their group: graphene flakes C₆ₙ²H₆ₙ (D6h, 180–540 atoms), orbits of Ih and T of a few
    points (216–360 atoms); with one s function per atom and Hückel-like orbitals (H_ij = −exp(−r_ij / 2)), which
    commute with the group, the orbitals of each representation must be as many as the permutation representation of
    the atoms holds: n_i = (1/h) Σ_R (atoms R keeps in place) χ_i(R);
  * noise of 0.01 Å on every coordinate: still D6h, the operations exact.
"""

import collections
import time
from pathlib import Path

import numpy as np
import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import symmetry
from modules.compass.chemistry.geometry_tools import BOHR
from modules.spectrum.analysis import orbital_symmetry as osym
from modules.spectrum.analysis.gto import Shell
from modules.spectrum.analysis.orbitals import Orbital, OrbitalSet
from modules.spectrum.readers import orbital_files as of

DATA = Path(__file__).resolve().parents[1] / 'data'


def _flake(n, d=1.42):
    """The hexagonal graphene flake of n rings a side (C₆ₙ²H₆ₙ), in the xy plane."""
    a1, a2 = np.array([np.sqrt(3) * d, 0, 0]), np.array([np.sqrt(3) * d / 2, 1.5 * d, 0])
    carbons = []
    for i in range(-(n - 1), n):
        for j in range(-(n - 1), n):
            if abs(i + j) <= n - 1:
                for k in range(6):
                    t = np.radians(30 + 60 * k)
                    p = i * a1 + j * a2 + d * np.array([np.cos(t), np.sin(t), 0])
                    if all(np.linalg.norm(p - q) > 0.1 for q in carbons):
                        carbons.append(p)
    carbons = np.array(carbons)
    hydrogens = []
    for p in carbons:
        near = carbons[(np.linalg.norm(carbons - p, axis=1) > 0.1) & (np.linalg.norm(carbons - p, axis=1) < 1.6)]
        if len(near) == 2:
            v = 2 * p - near[0] - near[1]
            hydrogens.append(p + 1.08 * v / np.linalg.norm(v))
    return [('C', p) for p in carbons] + [('H', p) for p in hydrogens]


def _orbit(name, seeds):
    from azimuth.symmetry_engine import symmetry as engine

    group = [np.array(g) for g in engine.closure(engine.GROUP_GENS[name])]
    out = []
    for symbol, p in seeds:
        for g in group:
            q = g @ np.array(p, dtype=float)
            if all(np.linalg.norm(q - r) > 0.3 for _, r in out):
                out.append((symbol, q))
    return out


def _molecule(atoms):
    return Molecule(title='x', atoms=tuple(Atom(s, *p) for s, p in atoms))


def _huckel(atoms):
    positions = np.array([p for _, p in atoms]) / BOHR
    distance = np.linalg.norm(positions[:, None] - positions[None], axis=2)
    energies, vectors = np.linalg.eigh(-np.exp(-distance / 2) + np.diag([0.0 if s == 'C' else 0.3 for s, _ in atoms]))
    orbitals = tuple(Orbital(k + 1, 'alpha', float(e), 2.0 if k < len(atoms) // 2 else 0.0)
                     for k, e in enumerate(energies))
    shells = tuple(Shell(k, 0, False, [0.5], [1.0]) for k in range(len(atoms)))
    return OrbitalSet('x', _molecule(atoms), (), shells, positions, orbitals, vectors, '', 0.0)


def _kinds(found, group):
    size = {of.mulliken(n): round(c[0]) for n, c, _ in osym.table(group).irreps}
    kinds = collections.Counter()
    for label in set(o.symmetry for o in found.orbitals):
        for part in label.split('+'):
            kinds[part.lstrip('0123456789')] += size[part.lstrip('0123456789')]
    return dict(kinds)


def _permutation(orbital_set, group):
    from azimuth.core import Z

    found = osym.group_of(orbital_set.molecule)
    ops = [np.array(g) for g in found['operations']]
    positions = np.array([a.position for a in orbital_set.molecule.atoms]) - np.array(found['centre'])
    classes = osym.assign_classes(group, ops, positions, [Z[a.symbol] for a in orbital_set.molecule.atoms])
    kept = [sum(np.linalg.norm(R @ p - p) < 0.1 for p in positions) for R in ops]
    table = osym.table(group)
    counts = {}
    for (name, chars, _), merged in zip(table.irreps, table.merged):
        n = sum(kept[j] * chars[t] for t, members in classes.items() for j in members) / len(ops) / (1 + merged)
        if round(n):
            counts[of.mulliken(name)] = round(n) * round(chars[0])
    return counts


def _all_molecules():
    for folder in ('orbital_symmetry', 'orbital_symmetry_groups'):
        for path in sorted((DATA / folder).glob('*_HF_def2-SVP.out')):
            if 'usesym' not in path.name or 'CH2Cl2' in path.name:
                yield path


@pytest.mark.parametrize('path', list(_all_molecules()), ids=lambda p: p.stem)
def test_the_same_group_as_compass(path):
    molecule = of.read_orca(path.read_text()).molecule
    compass = symmetry.analyze(molecule, 0.1, whole=True)
    large = osym._large(molecule, 0.1)
    assert large['name'] == compass['name']
    ours = [np.array(g) for g in large['operations']]
    theirs = [np.array(g) for g in compass['operations']]
    assert len(ours) == len(theirs) and all(any(np.allclose(a, b, atol=1e-6) for b in ours) for a in theirs)
    assert np.allclose(large['centre'], compass['centre'])


@pytest.mark.parametrize('atoms, group', [
    (_flake(6), 'D6h'),  # 252 atoms
    (_orbit('Ih', [('C', (0.3, 0.5, 4.0)), ('C', (1.1, 0.4, 6.0)), ('H', (0.9, 1.7, 8.0))]), 'Ih'),  # 360
    (_orbit('T', [('C', (1.0 + 0.37 * k, 0.2 * k, 2.0 + 0.9 * k)) for k in range(14)] +
            [('H', (3.0, 1.0 + 0.5 * k, 9.0)) for k in range(4)]), 'T'),  # 216
], ids=['flake_D6h', 'Ih', 'T'])
def test_large_molecules(atoms, group):
    assert len(atoms) > symmetry.MAX_ATOMS
    orbital_set = _huckel(atoms)
    start = time.perf_counter()
    found, name = osym.from_geometry(orbital_set)
    assert time.perf_counter() - start < 60
    assert name == group and all(o.symmetry for o in found.orbitals)
    assert _kinds(found, group) == _permutation(orbital_set, group)


def test_noise_and_limits():
    rng = np.random.default_rng(1)
    noisy = [(s, p + rng.normal(scale=0.01, size=3)) for s, p in _flake(6)]
    found = osym.group_of(_molecule(noisy))
    assert found['name'] == 'D6h' and len(found['operations']) == 24
    for R in map(np.array, found['operations']):  # exact: orthogonal, of the engine's group
        assert np.allclose(R @ R.T, np.eye(3), atol=1e-12)
    small = _flake(5)  # 180 atoms: _large; 150 and fewer: Compass itself
    assert osym.group_of(_molecule(small))['name'] == 'D6h'
    water = of.read_orca((DATA / 'orbital_symmetry' / 'H2O_HF_def2-SVP.out').read_text()).molecule
    assert osym.group_of(water) == symmetry.analyze(water, 0.1, whole=True)
    line = [('C', (0, 0, 1.2 * k)) for k in range(160)]
    assert 'err' in osym.group_of(_molecule(line))
