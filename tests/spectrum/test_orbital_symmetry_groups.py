"""The representations of the orbitals in every point group Compass finds (modules/spectrum/analysis/
orbital_symmetry.py: table, assign_classes, from_geometry) — the groups with complex characters (C₃, S₄, C₃h, T) whose
pairs are merged into one real representation, and the groups outside the handbook (C₅v, C₆v, D₅h, D₅d, D₄d, Ih).

Data: ORCA 6.0.1, HF/def2-SVP, tests/data/orbital_symmetry_groups (README there), and tests/data/orbital_symmetry.
Oracle, independent of the labelling of the orbitals: the representation the basis functions span. A shell of l on an
atom that R keeps in place adds χ_l(θ) = sin((2l+1)θ/2) / sin(θ/2) for a rotation by θ, (−1)^l χ_l(θ′) for an improper
R = −R′ (a Cartesian shell: the sum over l, l−2, …); the orbitals are combinations of the basis functions, so each
representation holds as many orbitals as the reduction of that one gives — n_i · dim_i (a merged pair: halved, two
orbitals each).
"""

import collections
from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.analysis import orbital_symmetry as osym
from modules.spectrum.readers import orbital_files as of

DATA = Path(__file__).resolve().parents[1] / 'data'
GROUPS = DATA / 'orbital_symmetry_groups'
CASES = [('BOH3_C3h', 'C3h'), ('NOH3_C3', 'C3'), ('SiOH4_S4', 'S4'), ('CMe4_T', 'T'), ('CpLi_C5v', 'C5v'),
         ('C6H6Li_C6v', 'C6v'), ('Fc_eclipsed_D5h', 'D5h'), ('Fc_staggered_D5d', 'D5d'), ('S8_D4d', 'D4d'),
         ('B12H12_Ih', 'Ih')]


def _read(path):
    return of.read_orca(path.read_text())


def _chi_l(l, theta):
    if abs(np.sin(theta / 2)) < 1e-9:
        return 2 * l + 1
    return np.sin((2 * l + 1) * theta / 2) / np.sin(theta / 2)


def _basis_counts(orbital_set):
    """{kind: number of orbitals} from the representation of the basis functions."""
    from azimuth.core import Z
    from modules.compass.chemistry import symmetry

    found = symmetry.analyze(orbital_set.molecule, 0.1, whole=True)
    ops = [np.array(g) for g in found['operations']]
    positions = np.array([a.position for a in orbital_set.molecule.atoms]) - np.array(found['centre'])
    classes = osym.assign_classes(found['name'], ops, positions, [Z.get(a.symbol, 0) for a in orbital_set.molecule.atoms])
    table = osym.table(found['name'])
    gamma = []
    for R in ops:
        sign = 1 if np.linalg.det(R) > 0 else -1
        theta = np.arccos(np.clip((np.trace(sign * R) - 1) / 2, -1, 1))
        value = 0.0
        for shell in orbital_set.shells:
            p = positions[shell.centre]
            if np.linalg.norm(R @ p - p) < 0.1:
                ls = [shell.l] if shell.pure or shell.l < 2 else range(shell.l, -1, -2)
                value += sum(sign ** m * _chi_l(m, theta) for m in ls)
        gamma.append(value)
    counts = {}
    for (name, chars, _), merged in zip(table.irreps, table.merged):
        n = sum(gamma[j] * chars[t] for t, members in classes.items() for j in members) / len(ops) / (1 + merged)
        assert abs(n - round(n)) < 1e-6
        if round(n):
            counts[of.mulliken(name)] = int(round(n)) * int(round(chars[0]))
    return found['name'], counts


@pytest.mark.parametrize('name, group', CASES)
def test_the_orbitals_span_what_the_basis_spans(name, group):
    orbital_set = _read(GROUPS / f'{name}_HF_def2-SVP.out')
    found, found_group = osym.from_geometry(orbital_set)
    assert found_group == group and found.point_group == group and found.symmetry_source == 'azimuth'
    labels = [o.symmetry for o in found.orbitals]
    kinds = collections.Counter(x.lstrip('0123456789') for x in labels if x)
    _, want = _basis_counts(orbital_set)
    if name == 'S8_D4d':  # the 2p of the eight S within 10⁻⁵ Eh: six orbitals of four kinds mixed — not labelled
        assert labels.count('') == 6
        missing = {k: want[k] - kinds.get(k, 0) for k in want}
        assert {k: v for k, v in missing.items() if v} == {'a₁': 1, 'b₂': 1, 'e₁': 2, 'e₃': 2}
        return
    assert all(labels) and dict(kinds) == want
    table = osym.table(group)
    size = {of.mulliken(n): round(c[0]) for n, c, _ in table.irreps}
    for label, n in collections.Counter(labels).items():  # a degenerate set (a merged pair too) has one number
        assert n == size[label.lstrip('0123456789')], (label, n)


@pytest.mark.parametrize('name', ['H2O', 'NH3', 'CH4', 'BF3', 'C6H6', 'SF6', 'XeF4', 'CH2O'])
def test_the_groups_of_the_handbook_as_well(name):
    orbital_set = _read(DATA / 'orbital_symmetry' / f'{name}_HF_def2-SVP.out')
    found, _ = osym.from_geometry(orbital_set)
    kinds = collections.Counter(o.symmetry.lstrip('0123456789') for o in found.orbitals)
    assert dict(kinds) == _basis_counts(orbital_set)[1]


def test_the_tables_of_the_engine():
    c3 = osym.table('C3')
    assert [n for n, _, _ in c3.irreps] == ['A', 'E'] and c3.merged == (False, True)
    d5h = osym.table('D5h')
    assert [n for n, _, _ in d5h.irreps][:3] == ["A1'", "A2'", "E1'"] and not any(d5h.merged)
    assert osym.table('C2v').classes[3][1] == "σv'(yz)"  # the handbook's own (Cotton) where it has the group
    assert osym.table('C∞v') is None  # linear: not yet
    ih = osym.table('Ih')
    for t in (c3, d5h, ih):  # orthogonality: Σ g χ_i χ_j = h δ_ij (a merged pair: 2h)
        h = sum(g for g, *_ in t.classes)
        for i, (_, a, _) in enumerate(t.irreps):
            for j, (_, b, _) in enumerate(t.irreps):
                s = sum(g * x * y for (g, *_), x, y in zip(t.classes, a, b))
                assert abs(s - (h * (1 + t.merged[i]) if i == j else 0)) < 1e-6


def test_the_complex_classes_need_no_choice():
    """C₃ and C₃² differ only in the complex characters: either assignment gives the same labels."""
    from modules.compass.chemistry import symmetry

    orbital_set = _read(GROUPS / 'NOH3_C3_HF_def2-SVP.out')
    found = symmetry.analyze(orbital_set.molecule, whole=True)
    ops = [np.array(g) for g in found['operations']]
    positions = np.array([a.position for a in orbital_set.molecule.atoms]) - np.array(found['centre'])
    classes = osym.assign_classes('C3', ops, positions, [7, 8, 1, 8, 1, 8, 1])
    assert classes is not None and sorted(len(m) for m in classes.values()) == [1, 1, 1]
    assert osym.assign_classes('C3v', ops, positions, [7, 8, 1, 8, 1, 8, 1]) is None


def test_the_cyclopentadienyl_and_the_boranes():
    """Textbook: the π of C₅H₅⁻ a₁ + e₁ occupied, e₂ empty (Albright, Burdett, Whangbo, ch. 12); the skeleton of
    B₁₂H₁₂²⁻ — its HOMO gᵤ, a bonding set of the skeleton (Wade; Cotton & Wilkinson)."""
    cp = osym.from_geometry(_read(GROUPS / 'CpLi_C5v_HF_def2-SVP.out'))[0]
    occupied = [o.symmetry for o in cp.orbitals if o.occupation > 0]
    assert occupied[-2:] == ['4e₁', '4e₁']  # HOMO: the π e₁ pair
    borane = osym.from_geometry(_read(GROUPS / 'B12H12_Ih_HF_def2-SVP.out'))[0]
    occupied = [o.symmetry for o in borane.orbitals if o.occupation > 0]
    assert len(occupied) == 37 and occupied[-4:] == ['1gu'] * 4  # 74 electrons
