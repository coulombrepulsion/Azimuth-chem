"""pKa from the thermodynamic cycle (modules/spectrum/analysis/pka.py).

Oracles by hand: RT ln(RT c°/P) at 298.15 K, 1 atm = 1.98720·298.15·ln(24.4654)/1000 = 1.8943 kcal/mol; RT ln 10 =
1.3642 kcal/mol; G of the gas proton −6.28 kcal/mol (Liptak and Shields, J. Am. Chem. Soc. 123 (2001) 7314: H = 5/2 RT
= 1.481, S = 26.04 cal/(mol K)); ΔG*_solv(H⁺) −265.9 (Tissandier et al. 1998).
"""

import pytest

from modules.spectrum.analysis import pka

KCAL = 627.5094740631


def test_the_constants_of_the_cycle():
    assert pka.to_molar() == pytest.approx(1.8943, abs=1e-4)
    assert pka.unit() == pytest.approx(1.3642, abs=1e-4)
    assert pka.proton() == pytest.approx(-6.28, abs=0.01)


def test_absolute_by_hand():
    # G_aq(A⁻) − G_aq(HA) = X (A⁻ 0.5 Eh above HA in the gas, 73 kcal/mol lower in solvation); pKa = (X + G_aq(H⁺)) / RT ln 10
    acid = pka.State(-229.0, -7.0)
    base = pka.State(-228.5, -80.0)
    x = (0.5 * KCAL - 73.0)  # the 1 atm → 1 M steps of HA and A⁻ cancel
    proton = pka.proton() + pka.to_molar() - 265.9
    assert pka.absolute(acid, base) == pytest.approx((x + proton) / pka.unit(), abs=1e-9)


def test_relative_cancels_the_proton():
    acid, base = pka.State(-229.0, -7.0), pka.State(-228.5, -80.0)
    # the same pair as the reference: exactly its pKa
    assert pka.relative(acid, base, acid, base, 4.756) == pytest.approx(4.756, abs=1e-12)
    # the base of HA 1.3642 kcal/mol higher in water than that of the reference: one unit more
    higher = pka.State(-228.5, -80.0 + pka.unit())
    assert pka.relative(acid, higher, acid, base, 4.756) == pytest.approx(5.756, abs=1e-9)
    assert set(pka.REFERENCES['уксусная кислота'][:1]) == {4.756}


def test_the_pair_is_checked():
    acid = pka.State(0, 0, 0, (('C', 2), ('H', 4), ('O', 2)))
    assert pka.check(acid, pka.State(0, 0, -1, (('C', 2), ('H', 3), ('O', 2)))) == []
    wrong = pka.check(acid, pka.State(0, 0, 0, (('C', 2), ('H', 4), ('O', 2))))
    assert len(wrong) == 2 and 'заряд' in wrong[0]


def test_acetic_acid_against_formic_acid():
    # A real case (the server, ORCA 6.1.1, 2026-12-04): «Final Gibbs free energy» of B3LYP-D3(BJ)/def2-TZVP Opt Freq in
    # the gas — acetic acid −229.04315134, acetate −228.48835379, formic acid −189.75273920, formate −189.20325223 Eh;
    # ΔG of solvation of ORCA's own openCOSMORS on those geometries — −5.904511, −82.203995, −6.082856, −81.149086
    # kcal/mol. Measured pKa: acetic 4.756, formic 3.75. Relative: 5.29 (0.5 too high); absolute: 1.14 (3.6 too low) —
    # what the relative scheme is for.
    acid, base = pka.State(-229.04315134, -5.904511), pka.State(-228.48835379, -82.203995)
    formic, formate = pka.State(-189.75273920, -6.082856), pka.State(-189.20325223, -81.149086)
    assert pka.relative(acid, base, formic, formate, 3.75) == pytest.approx(5.2887, abs=1e-3)
    assert pka.relative(formic, formate, acid, base, 4.756) == pytest.approx(3.2173, abs=1e-3)
    assert pka.absolute(acid, base) == pytest.approx(1.144, abs=0.01)
