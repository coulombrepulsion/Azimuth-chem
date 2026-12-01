"""The irreducible representations of the orbitals of an ORCA output with UseSym
(modules/spectrum/readers/orbital_files.py: mulliken, orca_irreps, read_orca; modules/spectrum/analysis/
orbital_symmetry.py: the orbitals ORCA did not label).

Data: ORCA 6.0.1, HF/def2-SVP with «! UseSym», print[p_mos] 1 print[p_basis] 2 — water (C2v, the molecule in the
plane yz) and the OH radical (UHF, C∞v, labelled by ORCA in its subgroup C2v), tests/data/orca_usesym.
Oracles: the column «Irrep» of «ORBITAL ENERGIES» as printed; the textbook configuration of water
1a₁² 2a₁² 1b₂² 3a₁² 1b₁² (the HOMO 1b₁ — the p orbital of O perpendicular to the molecule); and, independently of
ORCA's labels, the orbitals themselves: ψ(R r) = χ(R) ψ(r) at random points for C₂(z), σv(xz), σv′(yz) with the
characters χ of the irreducible representation in the table of C2v (azimuth/character_tables.py, Cotton). The
labels completed from the orbitals against ORCA's own with «%output print[P_OrbEn] 2 end» (it then labels all): water
(the same geometry, a separate run) and ethylene (D2h, labels past the tenth virtual orbital removed first), and the
numbers of orbitals of each representation against ORCA's «Irrep A1 has 11 symmetry adapted basis functions».
"""

import dataclasses
import re
from pathlib import Path

import numpy as np

from azimuth import character_tables
from modules.spectrum.analysis import gto, orbital_symmetry
from modules.spectrum.readers import orbital_files as of

DATA = Path(__file__).resolve().parents[1] / 'data' / 'orca_usesym'


def _irrep_column(path):
    text = path.read_text()
    block = text[text.rindex('ORBITAL ENERGIES'):]
    return re.findall(r'^\s*\d+\s+\S+\s+\S+\s+\S+\s+(\d+-\w+)\s*$', block, re.M)


def test_the_labels_as_chemists_write_them():
    assert of.mulliken('3-A1') == '3a₁' and of.mulliken('1-B2g') == '1b₂g' and of.mulliken("A'") == "a'"
    assert of.mulliken('2-E') == '2e' and of.mulliken('') == '' and of.mulliken('X1') == 'X1'


def test_water_closed_shell():
    found = of.read_orca((DATA / 'H2O_HF_def2-SVP.out').read_text())
    assert found.point_group == 'C2v'
    labels = [o.symmetry for o in found.orbitals]
    assert labels[:5] == ['1a₁', '2a₁', '1b₂', '3a₁', '1b₁'] and labels[5:7] == ['4a₁', '2b₂']
    assert labels[15] == '3b₁'  # ORCA printed 10 virtual orbitals only, the rest from the orbitals:
    complete = [of.mulliken(w) for w in _irrep_column(DATA / 'H2O_HF_def2-SVP_all_irreps.out')]
    assert labels == complete and len(labels) == 24
    text = (DATA / 'H2O_HF_def2-SVP.out').read_text()
    for irrep, count in re.findall(r'Irrep\s+(\w+) has\s+(\d+) symmetry adapted basis functions', text):
        assert sum(1 for x in labels if x.lstrip('0123456789') == of.mulliken(irrep)) == int(count)
    # the labels against the orbitals: the characters of C2v under C2(z), σ(xz), σ(yz)
    rows = {name.lower(): chars for name, chars, _ in character_tables.GROUPS['C2v'].irreps}
    operations = (np.diag([-1, -1, 1]), np.diag([1, -1, 1]), np.diag([-1, 1, 1]))
    points = np.random.default_rng(7).normal(scale=1.5, size=(12, 3)) + found.centres.mean(axis=0) * [0, 0, 1]
    for k, o in enumerate(found.orbitals[:16]):
        name = o.symmetry.lstrip('0123456789').translate(str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789'))
        psi = gto.values_at(found.shells, found.centres, found.coefficients[:, k], points)
        for R, chi in zip(operations, rows[name][1:]):
            moved = gto.values_at(found.shells, found.centres, found.coefficients[:, k], points @ R.T)
            assert np.allclose(moved, chi * psi, atol=1e-6 * np.abs(psi).max()), (o.symmetry, chi)


def test_the_open_shell_tables():
    text = (DATA / 'HO_HF_def2-SVP.out').read_text()
    irreps, group = of.orca_irreps(text)
    assert group == 'C2v'  # «Point group .... C(inf)v», the orbitals in C2v
    assert irreps[('alpha', 3)] == '1b₁' and irreps[('beta', 3)] == '1b₂' and irreps[('beta', 4)] == '1b₁'
    found = of.read_orca(text)
    beta = [o for o in found.orbitals if o.spin == 'beta']
    assert [o.symmetry for o in beta[:5]] == ['1a₁', '2a₁', '3a₁', '1b₂', '1b₁'] and beta[4].occupation == 0


def test_no_symmetry_no_labels():
    assert of.orca_irreps('ORBITAL ENERGIES\n----------------\n\n  NO   OCC  E(Eh)  E(eV)\n') == ({}, '')


def test_ethylene_completed_as_orca_labels_it():
    found = of.read_orca((DATA / 'C2H4_HF_def2-SVP.out').read_text())
    full = [o.symmetry for o in found.orbitals]
    assert found.point_group == 'D2h' and len(full) == 48 and all(full)
    assert full[:8] == ['1ag', '1b₁u', '2ag', '2b₁u', '1b₂u', '3ag', '1b₃g', '1b₃u']  # the HOMO: π, 1b₃u
    homo = max(k for k, o in enumerate(found.orbitals) if o.occupation > 0)
    cut = dataclasses.replace(found, orbitals=tuple(
        dataclasses.replace(o, symmetry=o.symmetry if k <= homo + 10 else '') for k, o in enumerate(found.orbitals)))
    assert [o.symmetry for o in orbital_symmetry.complete(cut).orbitals] == full


def test_a_label_against_the_orbital_refuses_the_completion():
    found = of.read_orca((DATA / 'H2O_HF_def2-SVP.out').read_text())
    wrong = dataclasses.replace(found, orbitals=tuple(
        dataclasses.replace(o, symmetry='1b₂' if k == 4 else o.symmetry if k < 16 else '')
        for k, o in enumerate(found.orbitals)))
    assert orbital_symmetry.complete(wrong) is wrong  # 1b₁ said to be b₂: the frame is not the one assumed
