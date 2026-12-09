"""NAO, NPA and NBO computed here: modules/spectrum/analysis/natural.py, natural_bonds.py.

Oracles: the analyses of the NBO programs on the same wavefunctions —
- water (tests/data/orbitals/molden5.7_water_mp2.molden; the Gaussian 16 run of cclib-data printed NBO 3.1 at that
  geometry): natural charges −0.37667, +0.18833; Val(2s) of O 1.76109, Cor(1s) −20.14104 hartree; BD(1) O–H 1.99837 e,
  −0.78162 hartree, 59.43 % on O, sp5.33; LP(1) sp0.46, LP(2) p; BD* 0.00163 e; E(2) BD(1) O1–H2 → BD*(1) O1–H3
  1.46 kcal/mol, ΔE 1.42, F 0.041 — the numbers of that NBO 3.1 output, copied by eye;
- divinylbenzene, B3LYP/STO-3G, and its cation: the ORCA 5.0.4 outputs with their orbitals printed and the NBO 7.0.10
  analysis of the same runs (tests/data/nbo, cclib): the natural charges to 2e-5 e, the Lewis structure (C1=C3,
  C2=C5, C4=C6 and two vinyl C=C), the occupancies of the NBOs to 3e-4 e, every E(2) NBO 7 prints to 0.07 kcal/mol
  (π → π* 23.46 / 23.36 / 21.58; the cation, α: 11.27, 11.19). Water is NBO 3.1 (scheme 'nbo3'), the rest NBO 7.
Plus what must hold whatever the wavefunction: the NAOs orthonormal, their occupancies adding up to N, charges to the
total charge, the hybrids of a symmetric molecule equal (CH₄: four C–H of sp3.00).
"""

from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.analysis import natural, natural_bonds, nbo
from modules.spectrum.readers.orbital_files import read_orbitals

DATA = Path(__file__).parents[1] / 'data'


def orbitals(name):
    return read_orbitals((DATA / name).read_text(encoding='utf-8'))


def key(o):
    return o.kind, o.index, o.atoms


def test_water_as_nbo_3_1():
    o = orbitals('orbitals/molden5.7_water_mp2.molden')
    npa = natural.analyse(o, 'nbo3')
    assert npa.charges == pytest.approx((-0.37667, 0.18833, 0.18833), abs=2e-5)
    oxygen = {n.label: n for n in npa.naos if n.atom == 0}
    assert oxygen['Val( 2s)'].occupancy == pytest.approx(1.76109, abs=2e-5)
    assert oxygen['Cor( 1s)'].energy == pytest.approx(-20.14104, abs=1e-4)
    assert npa.configurations[0] == '[core]2s( 1.76)2p( 4.62)'
    (part,) = natural_bonds.analyse(o, npa, 'nbo3').parts
    by = {nbo.label(x, npa.symbols): x for x in part.orbitals.values()}
    bond = by['BD(1) O1–H2']
    assert bond.occupancy == pytest.approx(1.99837, abs=2e-5) and bond.energy == pytest.approx(-0.78162, abs=1e-4)
    assert (bond.centers[0].share, bond.centers[0].hybrid) == (pytest.approx(59.43, abs=0.01), 'sp5.33')
    assert by['BD(1) O1–H3'].occupancy == pytest.approx(bond.occupancy, abs=1e-5)  # the same, by symmetry
    assert {by['LP(1) O1'].centers[0].hybrid, by['LP(2) O1'].centers[0].hybrid} == {'sp0.46', 'p'}
    assert by['BD*(1) O1–H2'].occupancy == pytest.approx(0.00163, abs=2e-5)
    first = part.interactions[0]
    assert (first.e2, first.gap, first.fock) == (1.46, 1.42, 0.041)


def test_divinylbenzene_as_nbo_7():
    o = orbitals('nbo/dvb_sp.out')
    ours = natural_bonds.analyse(o)
    reference = nbo.read((DATA / 'nbo' / 'dvb_sp.nbo.out').read_text(encoding='utf-8'))
    assert ours.charges == pytest.approx(reference.charges, abs=2e-5)
    mine, theirs = ours.parts[0], reference.parts[0]
    lewis = lambda part: sorted(key(x) for x in part.orbitals.values() if nbo.lewis(x.kind))  # noqa: E731
    assert lewis(mine) == lewis(theirs)  # the same Lewis structure, the same Kekulé structure of the ring
    for x in mine.orbitals.values():
        if nbo.lewis(x.kind):
            y = next(y for y in theirs.orbitals.values() if key(y) == key(x))
            assert x.occupancy == pytest.approx(y.occupancy, abs=3e-4)
    e2 = {(key(mine.orbitals[i.donor]), key(mine.orbitals[i.acceptor])): i.e2 for i in mine.interactions}
    for i in theirs.interactions:  # every one NBO 7 prints
        assert e2[(key(theirs.orbitals[i.donor]), key(theirs.orbitals[i.acceptor]))] == pytest.approx(i.e2, abs=0.07)
    assert [i.e2 for i in mine.interactions[:3]] == pytest.approx([23.46, 23.36, 21.58], abs=0.05)


def test_open_shell_as_nbo_7():
    ours = natural_bonds.analyse(orbitals('nbo/dvb_sp_un.out'))
    reference = nbo.read((DATA / 'nbo' / 'dvb_sp_un.nbo.out').read_text(encoding='utf-8'))
    assert [p.spin for p in ours.parts] == ['alpha', 'beta']
    # the printed coefficients are rounded (6 decimals): N to 1e-5
    assert sum(ours.charges) == pytest.approx(1.0, abs=1e-4) and sum(ours.spins) == pytest.approx(1.0, abs=1e-4)
    assert ours.spins == pytest.approx(reference.spins, abs=2e-5)
    assert ours.charges == pytest.approx(reference.charges, abs=2e-5)
    for mine, theirs in zip(ours.parts, reference.parts):  # α; β with two three-centre allyls C1–C12–C16, C2–C11–C15
        assert sorted(key(x) for x in mine.orbitals.values() if nbo.lewis(x.kind)) == \
            sorted(key(x) for x in theirs.orbitals.values() if nbo.lewis(x.kind))
        e2 = {(key(mine.orbitals[i.donor]), key(mine.orbitals[i.acceptor])): i.e2 for i in mine.interactions}
        for i in theirs.interactions:  # one spin: printed from 0.25 kcal/mol (four of 0.26–0.27 here are just below)
            found = e2.get((key(theirs.orbitals[i.donor]), key(theirs.orbitals[i.acceptor])))
            assert found == pytest.approx(i.e2, abs=0.07) or (found is None and i.e2 < 0.3)
    assert [i.e2 for i in ours.parts[0].interactions[:2]] == pytest.approx([11.27, 11.19], abs=0.05)
    three = {nbo.label(x, ours.symbols): x.occupancy for x in ours.parts[1].orbitals.values() if x.kind.startswith('3C')}
    assert three == pytest.approx({'3C(1) C1–C12–C16': 0.92591, '3C(1) C2–C11–C15': 0.92591,
                                   '3Cn(1) C1–C12–C16': 0.16708, '3Cn(1) C2–C11–C15': 0.16708,
                                   '3C*(1) C1–C12–C16': 0.00015, '3C*(1) C2–C11–C15': 0.00015}, abs=2e-5)
    assert all(x.occupancy <= 1.0 + 1e-9 for p in ours.parts for x in p.orbitals.values())


@pytest.mark.parametrize('name', ['multiwfn/ch4_orca.molden.input', 'multiwfn/csf_ecp/CsF_B3LYP_def2-SVP.molden.input',
                                  'orbitals/water_mp2_g16.fchk'])
def test_what_must_hold(name):
    o = orbitals(name)
    npa = natural.analyse(o)
    s = o.overlap()
    assert np.allclose(npa.basis.T @ s @ npa.basis, np.eye(npa.basis.shape[1]), atol=1e-8)
    electrons = sum(x.occupation for x in o.orbitals)
    assert npa.occupancies.sum() == pytest.approx(electrons, abs=1e-6)
    assert sum(npa.charges) == pytest.approx(sum(o.charges) - electrons, abs=1e-6)
    analysis = natural_bonds.analyse(o, npa)
    for part in analysis.parts:
        total = sum(x.occupancy for x in part.orbitals.values())
        assert total == pytest.approx(electrons / len(analysis.parts), abs=1e-6)  # the NBOs a complete set


def test_symmetric_hybrids_and_ecp():
    ch4 = natural_bonds.analyse(orbitals('multiwfn/ch4_orca.molden.input'))
    bonds = [x for x in ch4.parts[0].orbitals.values() if x.kind == 'BD']
    assert len(bonds) == 4 and {x.centers[0].hybrid for x in bonds} == {'sp3.00'}
    assert len({round(x.occupancy, 6) for x in bonds}) == 1
    csf = natural.analyse(orbitals('multiwfn/csf_ecp/CsF_B3LYP_def2-SVP.molden.input'))  # Cs with an ECP of 46 e
    labels = [n.label for n in csf.naos if n.atom == 0]
    assert labels[:2] == ['Cor( 5s)', 'Cor( 5p)'] and 'Val( 6s)' in labels and 'Ryd( 5d)' in labels
    assert 0.8 < csf.charges[0] < 0.95  # an ionic bond


@pytest.mark.parametrize('z, shells', [(1, [(1, 0)]), (6, [(1, 0), (2, 0), (2, 1)]), (26, [(1, 0), (2, 0), (3, 0), (4, 0),
                                                                                           (2, 1), (3, 1), (3, 2)])])
def test_minimal_basis(z, shells):
    assert natural.minimal_shells(z) == shells


def test_no_three_centre_bonds_in_a_conjugated_ring():
    # three-centre bonds only when the two-centre structure leaves an empty valence orbital with a quarter of a pair:
    # benzaldehyde keeps its Kekulé ring and C=O (an earlier search put three allyls 3C in place of its π bonds)
    import gzip

    text = gzip.open(DATA / 'multiwfn' / 'benzaldehyde_cam-b3lyp_def2-svpd.molden.gz', 'rt').read()
    (part,) = natural_bonds.analyse(read_orbitals(text)).parts
    kinds = [x.kind for x in part.orbitals.values()]
    assert kinds.count('3C') == 0 and kinds.count('BD') == 18 and kinds.count('LP') == 2


def test_methylamine_as_the_manual_of_nbo():
    # a split-valence basis (3-21G): Rydberg NAOs — the numbers of the sample output of the manual of NBO (CH3NH2,
    # RHF/3-21G, the same geometry; here ORCA 6.0.1)
    o = orbitals('nbo/methylamine_rhf_321g.molden.input')
    npa = natural.analyse(o)
    assert npa.charges == pytest.approx((-0.44588, -0.89847, 0.18579, 0.21898, 0.21898, 0.36030, 0.36030), abs=2e-5)
    nitrogen = {n.label: n.occupancy for n in npa.naos if n.atom == 1}
    assert nitrogen['Val( 2s)'] == pytest.approx(1.43044, abs=1e-4)
    assert nitrogen['Ryd( 3p)'] == pytest.approx(0.00108 + 0.00186 + 0.00067, abs=1e-4)
    (part,) = natural_bonds.analyse(o, npa).parts
    by = {nbo.label(x, npa.symbols): x for x in part.orbitals.values()}
    assert by['LP(1) N2'].occupancy == pytest.approx(1.97846, abs=2e-5)
    bond = by['BD(1) C1–N2']
    assert bond.occupancy == pytest.approx(1.99839, abs=5e-5)
    assert [c.share for c in bond.centers] == pytest.approx([40.06, 59.94], abs=0.01)
    assert bond.centers[1].hybrid == 'sp2.26'
    e2 = {(nbo.label(part.orbitals[i.donor], npa.symbols), nbo.label(part.orbitals[i.acceptor], npa.symbols)): i.e2
          for i in part.interactions}
    assert e2[('LP(1) N2', 'BD*(1) C1–H3')] == pytest.approx(7.98, abs=0.05)
    assert e2[('LP(1) N2', 'BD*(1) C1–H4')] == pytest.approx(1.51, abs=0.02)


def test_the_wiberg_indices_as_the_manual_of_nbo():
    """0.374.0, natural.wiberg: the BNDIDX example of the manual of NBO (methylamine RHF/3-21G, its NAOs as NBO 3.1
    built them): «Wiberg bond index matrix in the NAO basis» and «Totals by atom», printed to 1e-4."""
    o = orbitals('nbo/methylamine_rhf_321g.molden.input')
    npa = natural.analyse(o, 'nbo3')
    w, totals = natural.wiberg(o, npa)
    assert npa.symbols == ('C', 'N', 'H', 'H', 'H', 'H', 'H')
    assert w[0] == pytest.approx([0, 0.9959, 0.9475, 0.9394, 0.9394, 0.0020, 0.0020], abs=1.5e-4)
    assert w[1] == pytest.approx([0.9959, 0, 0.0203, 0.0052, 0.0052, 0.8615, 0.8615], abs=1.5e-4)
    assert w[3][5] == pytest.approx(0.0079, abs=1.5e-4)
    assert totals == pytest.approx([3.8263, 2.7496, 0.9690, 0.9543, 0.9543, 0.8723, 0.8723], abs=1.5e-4)
    assert np.allclose(w, w.T) and np.all(np.diag(w) == 0)


def test_the_wiberg_indices_of_an_open_shell():
    """The cation of divinylbenzene: 2 Σ (Pα² + Pβ²) — symmetric, positive, the vinyl C=C still a double bond, the
    analysis carries them (natural_bonds.analyse → Analysis.wiberg)."""
    o = orbitals('nbo/dvb_sp_un.out')
    analysis = natural_bonds.analyse(o)
    w = np.asarray(analysis.wiberg)
    assert w.shape == (len(analysis.symbols),) * 2 and np.allclose(w, w.T) and w.min() >= 0
    assert 1.6 < w.max() < 2.0
