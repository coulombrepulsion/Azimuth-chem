"""NBO analysis read from outputs: modules/spectrum/analysis/nbo.py.

Oracles: real outputs of NBO 7.0.10 linked to ORCA 5.0 (cclib test data, tests/data/nbo/README.md) — the numbers
below are copied from those files by eye (water MP2/STO-3G: natural charges −0.39652, +0.19826; BD(1) O1–H2 59.93% on O,
sp5.01; E(2) 1.20 kcal/mol for BD(1) O1–H2 → BD*(1) O1–H3; divinylbenzene: π → π* 23.46 kcal/mol, the largest);
the sum of the natural charges equals the charge of the molecule; a short excerpt typed in the layout of NBO 3.1 of
Gaussian 16 (the spacing «BD (   1) O   1 - H   2», «/» between donor and acceptor).
"""

from pathlib import Path

import pytest

from modules.spectrum.analysis import nbo

DATA = Path(__file__).parents[1] / 'data' / 'nbo'

GAUSSIAN = """\
 ******************************Gaussian NBO Version 3.1******************************
             N A T U R A L   A T O M I C   O R B I T A L   A N D
          N A T U R A L   B O N D   O R B I T A L   A N A L Y S I S
 ******************************Gaussian NBO Version 3.1******************************

 Summary of Natural Population Analysis:

                                       Natural Population
                Natural  -----------------------------------------------
    Atom  No    Charge         Core      Valence    Rydberg      Total
 -----------------------------------------------------------------------
      O    1   -0.36599      2.00000     6.36599    0.00000     8.36599
      H    2    0.18300      0.00000     0.81700    0.00000     0.81700
      H    3    0.18300      0.00000     0.81700    0.00000     0.81700
 =======================================================================
   * Total *    0.00000      2.00000     8.00000    0.00000    10.00000

       (Occupancy)   Bond orbital/ Coefficients/ Hybrids
 ---------------------------------------------------------------------------------
     1. (1.99933) BD ( 1) O   1 - H   2
                ( 59.16%)   0.7692* O   1 s( 14.56%)p 5.87( 85.44%)
                                            0.0000  0.3816  0.0000  0.7071 -0.5951
                ( 40.84%)   0.6391* H   2 s(100.00%)
                                            1.0000
     4. (2.00000) LP ( 1) O   1           s( 70.94%)p 0.41( 29.06%)
                                            0.0000  0.8423  0.0000  0.0000  0.5391
     7. (0.00067) BD*( 1) O   1 - H   3
                ( 40.84%)   0.6391* O   1 s( 14.56%)p 5.87( 85.44%)
                                           -0.0000  0.3816 -0.0000 -0.7071 -0.5951
                ( 59.16%)  -0.7692* H   3 s(100.00%)
                                            1.0000

 Second Order Perturbation Theory Analysis of Fock Matrix in NBO Basis

     Threshold for printing:   0.50 kcal/mol
                                                                              E(2)  E(j)-E(i) F(i,j)
         Donor NBO (i)                     Acceptor NBO (j)                 kcal/mol   a.u.    a.u.
 ===================================================================================================

 within unit  1
   1. BD (   1) O   1 - H   2        /  7. BD*(   1) O   1 - H   3            0.59    1.41    0.026


 Natural Bond Orbitals (Summary):

                                                            Principal Delocalizations
           NBO                        Occupancy    Energy   (geminal,vicinal,remote)
 ====================================================================================
 Molecular unit  1  (H2O)
     1. BD (   1) O   1 - H   2          1.99933    -0.77653  7(g)
     4. LP (   1) O   1                  2.00000    -0.86319
     7. BD*(   1) O   1 - H   3          0.00067     0.65042
"""


def test_water_of_nbo7():
    analysis = nbo.read((DATA / 'water_mp2.out').read_text(encoding='utf-8'))
    assert analysis.version == '7.0' and analysis.symbols == ('O', 'H', 'H')
    assert analysis.charges == pytest.approx((-0.39652, 0.19826, 0.19826))
    assert analysis.configurations[0] == '[core]2s( 1.75)2p( 4.65)'
    (part,) = analysis.parts
    assert [o.kind for o in part.orbitals.values()] == ['CR', 'LP', 'LP', 'BD', 'BD', 'BD*', 'BD*']
    bond = part.orbitals[4]
    assert bond.atoms == (0, 1) and bond.occupancy == pytest.approx(1.99870) and bond.energy == pytest.approx(-0.80079)
    oxygen, hydrogen = bond.centers
    assert (oxygen.symbol, oxygen.share, oxygen.hybrid) == ('O', 59.93, 'sp5.01')
    assert (hydrogen.symbol, hydrogen.share, hydrogen.hybrid) == ('H', 40.07, 's')
    assert part.orbitals[2].centers[0].hybrid == 'sp3.84'  # a lone pair: one centre, the hybrid on its label line
    first = part.interactions[0]
    assert (first.donor, first.acceptor, first.e2, first.gap, first.fock) == (4, 7, 1.20, 1.47, 0.037)
    assert first.units == 'within unit 1'
    assert nbo.label(part.orbitals[first.donor], analysis.symbols) == 'BD(1) O1–H2'
    assert nbo.lewis('LP') and not nbo.lewis('BD*') and not nbo.lewis('RY*') and not nbo.lewis('LV')


def test_conjugation_of_divinylbenzene():
    analysis = nbo.read((DATA / 'dvb_sp.nbo.out').read_text(encoding='utf-8'))
    (part,) = analysis.parts
    assert sum(analysis.charges) == pytest.approx(0.0, abs=1e-4) and len(analysis.charges) == 20
    biggest = part.interactions[0]
    donor, acceptor = part.orbitals[biggest.donor], part.orbitals[biggest.acceptor]
    assert biggest.e2 == 23.46 and (donor.kind, donor.index, acceptor.kind, acceptor.index) == ('BD', 2, 'BD*', 2)
    assert [x.e2 for x in part.interactions] == sorted((x.e2 for x in part.interactions), reverse=True)
    assert all(x.e2 >= 0.5 for x in part.interactions)  # the threshold of the program
    pi = [o for o in part.orbitals.values() if o.kind == 'BD' and o.index == 2]
    assert len(pi) == 5  # three in the ring (Kekulé) and two vinyl C=C
    assert all(c.hybrid == 'p' for o in pi for c in o.centers)


def test_open_shell_parts():
    analysis = nbo.read((DATA / 'dvb_sp_un.nbo.out').read_text(encoding='utf-8'))
    assert [p.spin for p in analysis.parts] == ['alpha', 'beta']
    assert analysis.spins is not None and sum(analysis.spins) == pytest.approx(1.0, abs=1e-3)  # the cation, a doublet
    assert sum(analysis.charges) == pytest.approx(1.0, abs=1e-3)
    assert all(o.occupancy <= 1.0 + 1e-6 for p in analysis.parts for o in p.orbitals.values())
    assert all(p.interactions for p in analysis.parts)
    beta = analysis.parts[1]  # the three-centre orbitals and their rows of E(2) («57. 3Cn( 1)C1-C12-C16», no spaces)
    assert sorted(x.kind for x in beta.orbitals.values() if x.kind.startswith('3C')) == ['3C', '3C', '3C*', '3C*',
                                                                                        '3Cn', '3Cn']
    assert len(beta.interactions) == 152 and not nbo.lewis('3Cn') and nbo.lewis('3C')


def test_layout_of_gaussian():
    analysis = nbo.read(GAUSSIAN)
    assert analysis.version == '3.1' and analysis.charges == pytest.approx((-0.36599, 0.183, 0.183))
    (part,) = analysis.parts
    (x,) = part.interactions
    assert (x.donor, x.acceptor, x.e2, x.gap, x.fock) == (1, 7, 0.59, 1.41, 0.026)
    assert part.orbitals[1].centers[0].hybrid == 'sp5.87' and part.orbitals[4].centers[0].hybrid == 'sp0.41'
    assert part.orbitals[7].kind == 'BD*' and part.orbitals[7].energy == pytest.approx(0.65042)


def test_natural_charges_on_the_model():
    from modules.compass.view import result_overlay
    from modules.spectrum.readers.orca_properties import read_properties

    props = read_properties((DATA / 'water_mp2.out').read_text(encoding='utf-8'))
    assert props.charges['npa'] == pytest.approx((-0.39652, 0.19826, 0.19826))
    assert 'npa' in result_overlay.available(props)
    assert nbo.read('no analysis here') is None


@pytest.mark.parametrize('text, expected', [('s(100.00%)', 's'), ('s(  0.00%)p 1.00(100.00%)', 'p'),
                                            ('s( 33.33%)p 2.00( 66.67%)', 'sp2.00'),
                                            ('s( 20.00%)p 3.00( 60.00%)d 1.00( 20.00%)', 'sp3.00d1.00')])
def test_hybrids(text, expected):
    assert nbo.hybrid(text)[0] == expected
