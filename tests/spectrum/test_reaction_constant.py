"""The equilibrium constant of a reaction (modules/spectrum/analysis/reaction_constant.py, 0.350.0).

Oracles: every number computed here from the formulas of §1 — R = 8.314462618 J/(mol K), 1 hartree =
627.5094740631 kcal/mol, the 1 M shift RT ln(RT·1000/101325) (1.894 kcal/mol at 298.15 K), water RT ln 55.34;
species typed in by hand (E and G − E in hartree, so nothing else enters).
"""

import math

import pytest

from modules.spectrum.analysis import reaction
from modules.spectrum.analysis import reaction_constant as rc

R = 8.314462618
KCAL = 627.5094740631


def species(label, energy, gibbs, formula, charge=0, enthalpy=None):
    return reaction.typed_species(label, energy, None, enthalpy, gibbs, formula, charge)


def shift(t=298.15):
    return R * t * math.log(R * t * 1000 / 101325.0) / 4184.0  # kcal/mol


@pytest.mark.parametrize('text,left,right', [
    ('2 NO2 ⇌ N2O4', [(2, 'NO2')], [(1, 'N2O4')]),
    ('Sr2+ + 18-краун-6 = [Sr(18-краун-6)]2+', [(1, 'Sr2+'), (1, '18-краун-6')], [(1, '[Sr(18-краун-6)]2+')]),
    ('1/2 O2 + H2 -> H2O', [(0.5, 'O2'), (1, 'H2')], [(1, 'H2O')]),
    ('[Sr(H2O)8]2+ + L  →  [SrL]2+ + 8·H2O', [(1, '[Sr(H2O)8]2+'), (1, 'L')], [(1, '[SrL]2+'), (8, 'H2O')]),
    ('0,5 A <=> B', [(0.5, 'A')], [(1, 'B')]),
    ('C=C + H2 = CC', [(1, 'C=C'), (1, 'H2')], [(1, 'CC')]),  # «=» of a bond is not the arrow
])
def test_the_equation_is_read(text, left, right):
    e = rc.parse(text)
    assert [(t.coefficient, t.name) for t in e.left] == left and [(t.coefficient, t.name) for t in e.right] == right


@pytest.mark.parametrize('text', ['A + B', 'A ⇌ B ⇌ C', ' ⇌ B', 'A + ⇌ B', '0 A ⇌ B'])
def test_bad_equations_are_refused(text):
    with pytest.raises(ValueError):
        rc.parse(text)


def test_a_dimerisation_typed_by_hand():
    # 2 NO2 ⇌ N2O4: ΔG° = G(N2O4) − 2 G(NO2) (+ the 1 M shifts: Δn = −1)
    a = species('NO2', -205.0, 0.0100, 'NO2', enthalpy=0.0140)
    b = species('N2O4', -410.0130, 0.0310, 'N2O4', enthalpy=0.0360)
    e = rc.parse('2 NO2 ⇌ N2O4')
    gas = rc.evaluate(e, [a, b], standard='gas')
    dg = ((-410.0130 + 0.0310) - 2 * (-205.0 + 0.0100)) * KCAL
    assert gas.delta['G'] * KCAL == pytest.approx(dg, abs=1e-6)
    assert gas.lg_k == pytest.approx(-dg * 4184.0 / (R * 298.15 * math.log(10)), abs=1e-6)
    assert gas.unit == 'атм^-1' and gas.delta_n == -1
    dh = ((-410.0130 + 0.0360) - 2 * (-205.0 + 0.0140)) * KCAL
    assert gas.delta['H'] * KCAL == pytest.approx(dh, abs=1e-6)
    assert -gas.temperature * gas.entropy * KCAL == pytest.approx(dg - dh, abs=1e-6)
    solution = rc.evaluate(e, [a, b])  # 1 M: one shift fewer on the right
    assert solution.delta['G'] * KCAL == pytest.approx(dg - shift(), abs=1e-6)
    assert solution.unit == '(моль/л)^-1'
    assert shift() == pytest.approx(1.894, abs=1e-3)
    text = rc.report(solution, e, measured=0.5)
    assert 'lg K' in text and 'Опыт: lg K = 0.50' in text and rc.csv_text([solution]).count('\n') == 2


def test_water_is_the_liquid_and_not_in_k():
    # [M(H2O)2]2+ + L ⇌ [ML]2+ + 2 H2O: every species from the gas at 1 atm to 1 M (Δn = −2 + 1 + 2 = +1 shift), the
    # water further to its pure liquid (+2·RT ln 55.34); in K only the solutes: K = [ML]/([M(H2O)2][L]), (mol/L)^−1
    m = species('[M(H2O)2]2+', -100.0, 0.02, 'H4MgO2', charge=2)
    lig = species('L', -50.0, 0.03, 'C2H4O')
    ml = species('[ML]2+', -149.82, 0.04, 'C2H4MgO', charge=2)
    w = species('H2O', -76.40, 0.003, 'H2O')
    e = rc.parse('[M(H2O)2]2+ + L ⇌ [ML]2+ + 2 H2O')
    r = rc.evaluate(e, [m, lig, ml, w])
    base = ((-149.82 + 0.04) + 2 * (-76.40 + 0.003) - (-100.0 + 0.02) - (-50.0 + 0.03)) * KCAL
    water = R * 298.15 * math.log(55.34) / 4184.0
    assert r.delta['G'] * KCAL == pytest.approx(base + shift() + 2 * water, abs=1e-6)
    assert r.liquid == ('H2O',) and r.delta_n == -1 and r.unit == '(моль/л)^-1'
    plain = rc.evaluate(e, [m, lig, ml, w], liquid={})  # water as a solute at 1 M: in K, Δn = +1
    assert plain.delta['G'] * KCAL == pytest.approx(base + shift(), abs=1e-6) and plain.unit == '(моль/л)'


def test_unbalanced_and_missing_are_said():
    a = species('A', -1.0, 0.01, 'CH4')
    b = species('B', -2.0, 0.01, 'C2H6')
    with pytest.raises(ValueError, match='атомы не сходятся: H -2'):
        rc.evaluate(rc.parse('2 A ⇌ B'), [a, b])
    with pytest.raises(ValueError, match='Не найдено среди результатов: C'):
        rc.evaluate(rc.parse('A ⇌ C'), [a, b])
    ion = species('Na+', -162.0, 0.0, 'Na', charge=1)
    with pytest.raises(ValueError, match='заряд не сходится'):
        rc.evaluate(rc.parse('Na+ ⇌ Na+ + Na+'), [ion])
    nog = reaction.typed_species('D', -1.0, None, None, None, 'CH4', 0)
    with pytest.raises(ValueError, match='Нет частот'):
        rc.evaluate(rc.parse('D ⇌ A'), [nog, a])


def test_names_match_loosely_and_by_formula():
    a = species('уксусная кислота', -229.0, 0.04, 'C2H4O2')
    found = rc.match(rc.parse('Уксусная  Кислота ⇌ C2H4O2'), [a])  # spaces and case do not matter
    assert set(found) == {'Уксусная Кислота', 'C2H4O2'} and all(s is a for s in found.values())


def test_the_constant_along_temperature():
    a = species('A', -1.0, 0.010, 'C2H4')
    b = species('B', -1.0005, 0.011, 'C2H4')
    rows = rc.table(rc.parse('A ⇌ B'), [a, b], temperatures=(250.0, 300.0))
    assert [r.temperature for r in rows] == [250.0, 300.0]
    assert all(r.lg_k == pytest.approx(-r.delta['G'] * KCAL * 4184.0 / (R * r.temperature * math.log(10)))
               for r in rows)
    with pytest.raises(ValueError):
        rc.evaluate(rc.parse('A ⇌ B'), [a, b], temperature=0)


def test_two_no2_to_n2o4_from_orca():
    """Real outputs (tests/data/equilibrium/README.md): ΔG° equals that of the G printed by ORCA, and is within
    the error of B3LYP of the measured one; σ of N2O4 is 4 though Compass does not draw its long N–N bond."""
    import re
    from pathlib import Path

    data = Path(__file__).resolve().parents[1] / 'data' / 'equilibrium'
    no2 = reaction.read_species(str(data / 'NO2.out'), 'NO2')
    n2o4 = reaction.read_species(str(data / 'N2O4.out'), 'N2O4')
    assert (no2.sigma, n2o4.sigma) == (2, 4) and no2.multiplicity == 2

    def printed(name):
        text = (data / name).read_text(encoding='utf-8', errors='replace')
        return float(re.findall(r'Final Gibbs free energy\s+\.\.\.\s+(-?\d+\.\d+)', text)[-1])

    equation = rc.parse('2 NO2 ⇌ N2O4')
    gas = rc.evaluate(equation, [no2, n2o4], standard='gas', qrrho=True)
    assert gas.warnings == ()
    assert gas.delta['G'] == pytest.approx(printed('N2O4.out') - 2 * printed('NO2.out'), abs=2e-6)
    assert gas.delta['H'] * rc.KJ == pytest.approx(-57.2, abs=6.0)  # NIST ΔrH° −57.2 kJ/mol
    assert gas.lg_k == pytest.approx(0.82, abs=1.0)  # NIST lg Kp 0.82 (1 bar; 1 atm differs by 0.006)
    solution = rc.evaluate(equation, [no2, n2o4], standard='1M')  # Δn = −1: + RT ln(24.46) to ΔG°
    shift = 8.314462618 * 298.15 * math.log(0.082057366 * 298.15) / 4184.0
    assert solution.delta['G'] * rc.KCAL == pytest.approx(gas.delta['G'] * rc.KCAL - shift, abs=1e-3)
    assert solution.unit == '(моль/л)^-1'


def test_the_error_of_a_reference_reaction_is_taken_away():
    """0.352.0: lg K − (lg K calculated − lg K measured of a similar reaction)."""
    from modules.spectrum.analysis import reaction

    a = reaction.typed_species('A', -100.0, gibbs=0.01, formula='C', charge=0)
    b = reaction.typed_species('B', -100.005, gibbs=0.01, formula='C', charge=0)
    equation = rc.parse('A ⇌ B')
    result = rc.evaluate(equation, [a, b], standard='gas')
    assert rc.corrected(result, (5.0, 3.5)) == pytest.approx(result.lg_k - 1.5)
    text = rc.report(result, equation, measured=2.0, reference=(5.0, 3.5))
    assert f'lg K = {result.lg_k - 1.5:.2f}' in text and 'опорной' in text
    assert f'расчёт − опыт = {result.lg_k - 1.5 - 2.0:+.2f}' in text


# 0.352.0: reference equilibria in the gas, B3LYP-D3BJ/def2-TZVP (tests/data/equilibrium/README.md) against ΔrG°
# of the NIST-JANAF tables (kJ/mol, 298.15 K, 1 bar); the bound is the error of the method, the table of the manual
JANAF = {  # ΔfG°, kJ/mol
    'H2': 0.0, 'N2': 0.0, 'O2': 0.0, 'NH3': -16.367, 'CO': -137.163, 'CO2': -394.389, 'H2O': -228.582,
    'CH4': -50.768, 'SO2': -300.125, 'SO3': -371.016, 'NO2': 51.258, 'N2O4': 97.787}
REFERENCE = ('N2 + 3 H2 ⇌ 2 NH3', 'CO + H2O ⇌ CO2 + H2', 'CH4 + H2O ⇌ CO + 3 H2', '2 SO2 + O2 ⇌ 2 SO3',
             '2 H2 + O2 ⇌ 2 H2O', '2 NO2 ⇌ N2O4')


def reference_errors():
    """{equation: (lg K calculated at 1 bar, lg K of JANAF)}."""
    from pathlib import Path

    from modules.spectrum.analysis import reaction

    data = Path(__file__).resolve().parents[1] / 'data' / 'equilibrium'
    out = {}
    for text in REFERENCE:
        equation = rc.parse(text)
        species = [reaction.read_species(str(data / f'{name}.out'), name) for _, name in equation.terms]
        result = rc.evaluate(equation, species, standard='gas')
        rt10 = 8.314462618e-3 * 298.15 * math.log(10)
        delta_n = sum(nu for nu, _ in equation.terms)
        bar = result.lg_k + delta_n * math.log10(rc.ATM / 1e5)  # K in atm^Δn → bar^Δn
        measured = -sum(nu * JANAF[name] for nu, name in equation.terms) / rt10
        out[text] = (bar, measured)
    return out


# lg K (1 bar) calculated and of JANAF — the table «Насколько точен lg K» of the manual (docs/manual/ru.md)
TABLE = {'N2 + 3 H2 ⇌ 2 NH3': (4.76, 5.73), 'CO + H2O ⇌ CO2 + H2': (11.18, 5.02),
         'CH4 + H2O ⇌ CO + 3 H2': (-23.25, -24.91), '2 SO2 + O2 ⇌ 2 SO3': (19.19, 24.84),
         '2 H2 + O2 ⇌ 2 H2O': (69.20, 80.09), '2 NO2 ⇌ N2O4': (0.01, 0.83)}


def test_reference_equilibria_against_janaf():
    """The numbers of the manual, read again from the outputs; the errors of B3LYP are those known for it: the
    bonds of O2 and CO2 (tens of kJ/mol), so lg K of reactions with them is off by 5–11 units."""
    errors = reference_errors()
    assert set(errors) == set(TABLE)
    for text, (calc, exp) in errors.items():
        assert (calc, exp) == (pytest.approx(TABLE[text][0], abs=0.006), pytest.approx(TABLE[text][1], abs=0.006))
    small = [abs(c - e) for t, (c, e) in errors.items() if 'O2' not in t.replace('NO2', '')]
    assert max(small) < 2.0  # without O2 and CO2: within 2 units
