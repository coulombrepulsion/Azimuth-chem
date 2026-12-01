"""The representations of the orbitals from the point group of the molecule (modules/spectrum/analysis/
orbital_symmetry.py: assign_classes, from_geometry, label) — for any program, the degenerate ones too.

Data: ORCA 6.0.1, HF/def2-SVP, tests/data/orbital_symmetry (README there); tests/data/orca_usesym; the Gaussian 16
water of tests/data/orbitals (cclib, BSD-3-Clause).
Oracles, independent of the code under test:
  * ORCA's own labels (UseSym with print[P_OrbEn] 2: all the orbitals) of the same molecule — water (a separate run),
    formaldehyde, CH₂Cl₂ (non-planar C2v), ethylene (D2h) — against those found from a run without UseSym or with the
    labels removed;
  * the textbook configurations (Cotton, ch. 8–10; Albright, Burdett, Whangbo «Orbital Interactions in Chemistry»):
    H₂O 1a₁² 2a₁² 1b₂² 3a₁² 1b₁²; NH₃ 1a₁² 2a₁² 1e⁴ 3a₁²; CH₄ 1a₁² 2a₁² 1t₂⁶; BF₃ … 1e″⁴ 1a₂′² (HOMO a₂′);
    benzene π 1a₂u, 1e₁g (HOMO), 1e₂u (LUMO), 1b₂g; SF₆ HOMO 1t₁g; the 1s of the four F of XeF₄ a₁g + b₁g + eᵤ;
  * the counting: the dimensions of the representations of a molecule add up to the number of its orbitals, and to
    ORCA's «Irrep A1 has 11 symmetry adapted basis functions …» for water;
  * the same water from a Gaussian 16 fchk (another program, another frame) labelled as from ORCA; MoOCl₄ of
    Gaussian 16 (with an ECP) found C4v with its e in pairs.
"""

import dataclasses
import re
from pathlib import Path

import pytest

from modules.spectrum.analysis import orbital_symmetry as osym
from modules.spectrum.readers import orbital_files as of

DATA = Path(__file__).resolve().parents[1] / 'data'
GEOMETRY = DATA / 'orbital_symmetry'


def _labels(name):
    found, group = osym.from_geometry(of.read_orca((GEOMETRY / f'{name}_HF_def2-SVP.out').read_text()))
    return found, group, [o.symmetry for o in found.orbitals]


def _orca_column(path):
    text = path.read_text()
    block = text[text.rindex('ORBITAL ENERGIES'):]
    return [of.mulliken(w) for w in re.findall(r'^\s*\d+\s+\S+\s+\S+\s+\S+\s+(\d+-\w+)\s*$', block, re.M)]


def _occupied(found):
    return [o.symmetry for o in found.orbitals if o.occupation > 0]


def test_against_the_labels_of_orca():
    _, group, water = _labels('H2O')
    assert group == 'C2v' and water == _orca_column(DATA / 'orca_usesym' / 'H2O_HF_def2-SVP_all_irreps.out')
    _, group, formaldehyde = _labels('CH2O')
    assert group == 'C2v' and formaldehyde == _orca_column(GEOMETRY / 'CH2O_usesym_HF_def2-SVP.out')
    for path in (GEOMETRY / 'CH2Cl2_usesym_HF_def2-SVP.out', DATA / 'orca_usesym' / 'C2H4_HF_def2-SVP.out'):
        own = of.read_orca(path.read_text())
        blank = dataclasses.replace(own, point_group='', symmetry_source='', orbitals=tuple(
            dataclasses.replace(o, symmetry='') for o in own.orbitals))
        found, group = osym.from_geometry(blank)
        assert group == own.point_group and [o.symmetry for o in found.orbitals] == [o.symmetry for o in own.orbitals]
    text = (DATA / 'orca_usesym' / 'H2O_HF_def2-SVP.out').read_text()
    for irrep, count in re.findall(r'Irrep\s+(\w+) has\s+(\d+) symmetry adapted basis functions', text):
        assert sum(1 for x in water if x.lstrip('0123456789') == of.mulliken(irrep)) == int(count)


def test_the_textbook_configurations():
    assert _occupied(_labels('NH3')[0]) == ['1a₁', '2a₁', '1e', '1e', '3a₁']
    assert _occupied(_labels('CH4')[0]) == ['1a₁', '2a₁', '1t₂', '1t₂', '1t₂']
    bf3, group, _ = _labels('BF3')
    assert group == 'D3h' and _occupied(bf3)[-3:] == ["1e''", "1e''", "1a₂'"]
    benzene, group, labels = _labels('C6H6')
    occupied = _occupied(benzene)
    assert group == 'D6h' and occupied[-5:] == ['1a₂u', '3e₂g', '3e₂g', '1e₁g', '1e₁g']
    assert labels[len(occupied):len(occupied) + 2] == ['1e₂u', '1e₂u'] and '1b₂g' in labels
    sf6, group, _ = _labels('SF6')
    assert group == 'Oh' and _occupied(sf6)[-3:] == ['1t₁g'] * 3
    xef4, group, _ = _labels('XeF4')
    assert group == 'D4h' and _occupied(xef4)[:4] == ['1a₁g', '1b₁g', '1eu', '1eu']  # the 1s of F (Xe: ECP)


@pytest.mark.parametrize('name', ['H2O', 'NH3', 'CH4', 'BF3', 'SF6', 'XeF4'])
def test_every_orbital_once(name):
    from azimuth import character_tables

    found, group, labels = _labels(name)
    assert all(labels), [k for k, x in enumerate(labels) if not x]
    size = {of.mulliken(n): c[0] for n, c, _ in character_tables.GROUPS[group].irreps}
    kinds = {}
    for x in labels:
        kinds.setdefault(x, 0)
        kinds[x] += 1
    for x, n in kinds.items():  # a degenerate set is one number for all its orbitals
        assert n == size[x.lstrip('0123456789')], (x, n)


def test_another_program_and_the_labels_of_a_file():
    gaussian = of.read_orbitals((DATA / 'orbitals' / 'water_mp2_g16.fchk').read_text())
    found = osym.label(gaussian)
    assert found.point_group == 'C2v' and found.symmetry_source == 'azimuth'
    assert [o.symmetry for o in found.orbitals] == ['1a₁', '2a₁', '1b₂', '3a₁', '1b₁', '4a₁', '2b₂']
    molden = of.read_orbitals((DATA / 'orbitals' / 'molden5.7_water_mp2.molden').read_text())
    assert {o.symmetry for o in molden.orbitals} == {'a'}  # a calculation in C1: relabelled
    assert osym.label(molden).orbitals[4].symmetry == '1b₁'
    own = of.read_orca((DATA / 'orca_usesym' / 'H2O_HF_def2-SVP.out').read_text())
    assert osym.label(own) is own and own.symmetry_source == 'program'  # ORCA's labels are kept


def test_no_group_no_labels():
    benzene, _, labels = _labels('C6H6')
    # a₁g and e₂g 4·10⁻⁵ Eh apart: one set cut at its gap; each part fitted to the printed coefficients (FIT)
    assert all(labels) and labels[54:57] == ['7a₁g', '8e₂g', '8e₂g']
    moocl4 = osym.label(of.read_orbitals((DATA / 'orbitals' / 'Mo4OCl4-sp_g16.fchk').read_text()))
    assert moocl4.point_group == 'C4v'  # Gaussian 16 with an ECP: the square pyramid, its e in pairs
    pairs = [o.symmetry for o in moocl4.orbitals if o.symmetry.endswith('e')]
    assert pairs and all(pairs.count(x) == 2 for x in pairs)
    water = of.read_orca((GEOMETRY / 'H2O_HF_def2-SVP.out').read_text())
    from modules.compass.chemistry import symmetry
    import numpy as np

    found = symmetry.analyze(water.molecule, whole=True)
    ops = [np.array(g) for g in found['operations']]
    positions = np.array([a.position for a in water.molecule.atoms]) - np.array(found['centre'])
    assert osym.assign_classes('C3v', ops, positions, [8, 1, 1]) is None  # the operations of C2v are not C3v
    assert osym.assign_classes('C2v', ops, positions, [8, 1, 1]) is not None
