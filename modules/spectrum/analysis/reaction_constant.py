"""The equilibrium constant of a reaction from calculation results: ΔG°, ΔH°, −TΔS° and lg K (0.350.0).

§1 THEORY
    For ν_A A + ν_B B ⇌ ν_C C + ν_D D the standard Gibbs energy of reaction is ΔG° = Σ ν_i G°_i (products +,
    reactants −) and K = exp(−ΔG°/RT), lg K = −ΔG°/(RT ln 10) — 1.364 kcal/mol per unit of lg K at 298.15 K.
    G°_i = E_i + G_corr,i: E — the electronic energy of the result (with its solvation model when the calculation had
    one), G_corr — the ideal gas, rigid rotor and harmonic oscillator at T (reaction.corrections, thermo.py; σ from the
    point group, 2S + 1 from the output; quasi-RRHO of Grimme for the low modes when asked, as here by default).
    The standard state. A calculation gives G of the ideal gas at P = 1 atm. In solution the constants are told in
    mol/L: every solute gets RT ln(RT c°/P) (1.894 kcal/mol at 298.15 K; reaction.molar_shift) — it matters when the
    number of particles changes (Δn ≠ 0). The solvent itself as a reactant or a product (the water of a hydrolysis or
    of the exchange of a ligand for water) is in its own standard state, the pure liquid: RT ln c more (water 55.34 M,
    +2.38 kcal/mol; reaction.solvent_shift), so it does not stand in K. In the gas the constant is K_p in atm^Δn.
    ΔH° = Σ ν H_i (no standard-state term for an ideal gas), ΔS° = (ΔH° − ΔG°)/T (with the concentration terms).
§2 ALGORITHM
    parse(text): the two sides split at the arrow (⇌, <=>, ⟶, →, ->, « = » with spaces — «=» of C=C is a bond), the terms at « + » with spaces around it (so
    «Sr2+», «[Co(NH3)6]3+» keep their charge), a coefficient — a number before the name separated by a space or «·»/«*»
    (2 NO2, 0.5 O2, 1/2 O2); a name that starts with digits (18-краун-6) is a name. The names are found among the
    species given: the label exactly, then without case and spaces, then by the formula when one species has it.
    evaluate(equation, species, …): the balance of the atoms and of the charge (refused when unbalanced, the
    difference told), the sums of E, E₀, H, G with the coefficients, the shifts of the standard state, lg K, K; the
    warnings — those of every species (reaction.suitability), different levels of theory (the solvent model is a part
    of it), species without frequencies (refused for G, named), a transition state among them.
§4 SPECIFICATION
    Term(coefficient, name); Equation(left, right) — .text, .terms (ν < 0 on the left), .delta_n (of the solutes);
    parse(text) -> Equation; match(equation, species) -> {name: Species}; evaluate(equation, species, temperature=
    298.15, standard='1M' | 'gas', qrrho=True, liquid=None, pressure=ATM) -> Result(temperature, standard, delta
    {'E', 'E0', 'H', 'G'} hartree, entropy (ΔS° hartree/K), lg_k, k, delta_n, unit of K, rows, liquid, warnings);
    liquid — {name: mol/L} of the species that are the solvent (None: water, by its formula H2O, in the 1 M state);
    table(equation, species, temperatures, …) -> [Result]; report(result, measured=None) -> text; csv_text(results).
§7 TESTS tests/spectrum/test_reaction_constant.py — the parser; a reaction typed by hand (every number computed in
    the test from the formulas of §1); the balance refused; water as the liquid; the gas and K_p; the table of T.
§8 ERROR ANALYSIS
    1 kcal/mol of ΔG° is 0.73 of lg K at 298 K. The error of a good DFT for a reaction energy is 1–3 kcal/mol, RRHO
    of flexible molecules 0.5–1 kcal/mol; a bare ion in a continuum is wrong by tens of kcal/mol — the exchange of
    ligands (M(H2O)n + L ⇌ ML + n H2O) cancels much of it. Absolute lg K: ±1–2 units; a series of alike reactions
    (one metal against another, one ligand against another) — much better.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from azimuth.i18n import tr
from modules.spectrum.analysis import reaction, thermo

ATM = 101325.0
KCAL = 627.5094740631  # kcal/mol per hartree
KJ = 2625.4996394799  # kJ/mol per hartree
ARROWS = ('⇌', '<=>', '⟶', '→', '->', ' = ')  # «=» with spaces: without them it is the bond of C=C
WATER = 55.34  # mol/L, the pure liquid at 25 °C (reaction.SOLVENTS)
TEMPERATURES = tuple(float(t) for t in range(250, 401, 25))


@dataclass(frozen=True)
class Term:
    coefficient: float
    name: str


@dataclass(frozen=True)
class Equation:
    left: tuple
    right: tuple

    @property
    def terms(self):
        """[(ν, name)] — the reactants with ν < 0."""
        return [(-t.coefficient, t.name) for t in self.left] + [(t.coefficient, t.name) for t in self.right]

    @property
    def text(self):
        def side(terms):
            return ' + '.join((_number(t.coefficient) + ' ' if t.coefficient != 1 else '') + t.name for t in terms)

        return side(self.left) + ' ⇌ ' + side(self.right)


@dataclass(frozen=True)
class Result:
    temperature: float
    standard: str
    delta: dict  # 'E', 'E0', 'H', 'G' in hartree; None where not known
    entropy: float | None  # ΔS°, hartree/K
    lg_k: float | None
    k: float | None
    delta_n: float
    unit: str  # of K
    rows: tuple  # (ν, label, formula, E, G° with its shifts — hartree, the shift of the standard state — hartree)
    liquid: tuple = ()  # the labels taken as the solvent
    warnings: tuple = field(default=())


def _number(x):
    return str(int(x)) if abs(x - round(x)) < 1e-9 else f'{x:g}'


def _coefficient(text):
    if '/' in text:
        a, b = text.split('/', 1)
        return float(a) / float(b)
    return float(text.replace(',', '.'))


def parse(text):
    """The equation of §2 -> Equation; ValueError with the reason."""
    text = ' '.join(str(text or '').split())
    arrow = next((a for a in ARROWS if a in text), None)
    if arrow is None:
        raise ValueError(tr('В уравнении нет стрелки: напишите, например, «2 NO2 ⇌ N2O4» (подходят ⇌, →, = и <=>).'))
    left, right = text.split(arrow, 1)
    if any(a in right for a in ARROWS):
        raise ValueError(tr('В уравнении должна быть одна стрелка.'))
    sides = []
    for part in (left, right):
        terms = []
        for raw in re.split(r'\s\+\s', ' ' + part.strip() + ' '):
            raw = raw.strip()
            if not raw:
                raise ValueError(tr('У реакции пустая сторона или лишний «+».'))
            found = re.match(r'^(\d+(?:[.,]\d+)?(?:/\d+)?)\s*(?:[·*]\s*|\s+)(\S.*)$', raw)
            coefficient, name = (_coefficient(found.group(1)), found.group(2).strip()) if found else (1.0, raw)
            if coefficient <= 0:
                raise ValueError(tr('Коэффициент должен быть больше нуля: {}').format(raw))
            terms.append(Term(coefficient, name))
        sides.append(tuple(terms))
    return Equation(*sides)


def _key(name):
    return ''.join(str(name).split()).lower()


def match(equation, species):
    """{name of the equation: Species} (§2); ValueError naming what is not found or found twice."""
    species = list(species.values()) if isinstance(species, dict) else list(species)
    out, missing = {}, []
    for _, name in equation.terms:
        found = [s for s in species if s.label == name] or [s for s in species if _key(s.label) == _key(name)]
        if not found:
            found = [s for s in species if s.counts and s.formula == name.replace(' ', '')]
        if len(found) != 1:
            missing.append(name if not found else tr('{} (их несколько)').format(name))
            continue
        out[name] = found[0]
    if missing:
        raise ValueError(tr('Не найдено среди результатов: {}.').format(', '.join(missing)))
    return out


def _total(terms, of):
    total = {}
    for nu, s in terms:
        for symbol, n in of(s):
            total[symbol] = total.get(symbol, 0.0) + nu * n
    return {k: v for k, v in total.items() if abs(v) > 1e-9}


def _balance(terms):
    """[problems] of the atoms and the charge (empty when balanced or unknown — then a warning elsewhere)."""
    problems = []
    if all(s.counts for _, s in terms):
        left = _total(terms, lambda s: s.counts)
        if left:
            text = ', '.join(f'{k} {v:+g}' for k, v in sorted(left.items()))
            problems.append(tr('атомы не сходятся: {}').format(text))
    if all(s.charge is not None for _, s in terms):
        charge = sum(nu * s.charge for nu, s in terms)
        if abs(charge) > 1e-9:
            problems.append(tr('заряд не сходится: {:+g}').format(charge))
    return problems


def evaluate(equation, species, temperature=298.15, standard='1M', qrrho=True, liquid=None, pressure=ATM):
    """Result of §1 at one temperature (ValueError: unbalanced, a species without G, T ≤ 0)."""
    if temperature <= 0:
        raise ValueError(tr('Температура должна быть больше 0 K.'))
    if standard not in ('1M', 'gas'):
        raise ValueError(standard)
    named = match(equation, species)
    terms = [(nu, named[name]) for nu, name in equation.terms]
    problems = _balance(terms)
    if problems:
        raise ValueError(tr('Реакция не уравнена: {}.').format('; '.join(problems)))
    molar = standard == '1M'
    if liquid is None:
        liquid = {name: WATER for name, s in named.items() if molar and s.formula == 'H2O'}
    liquid = {name: c for name, c in liquid.items() if c and molar}
    rows, sums, missing = [], {'E': 0.0, 'E0': 0.0, 'H': 0.0, 'G': 0.0}, {}
    shift_solute = reaction.molar_shift(temperature, pressure) if molar else 0.0
    for (nu, name), (_, s) in zip(equation.terms, terms):
        values = {q: reaction.value(s, q, temperature, pressure, qrrho) for q in ('E', 'E0', 'H', 'G')}
        shift = 0.0
        if molar:
            shift = shift_solute + (thermo.R * temperature * math.log(liquid[name]) / (thermo.HARTREE * thermo.NA)
                                    if name in liquid else 0.0)
        g = values['G'] + shift if values['G'] is not None else None
        for q in sums:
            v = g if q == 'G' else values[q]
            if v is None:
                missing.setdefault(q, []).append(s.label)
            elif sums[q] is not None:
                sums[q] += nu * v
        rows.append((nu, s.label, s.formula, s.energy, g, shift))
    delta = {q: (None if q in missing else v) for q, v in sums.items()}
    if delta['G'] is None:
        raise ValueError(tr('Нет частот (поправок к G) у: {} — нужен расчёт частот.').format(
            ', '.join(dict.fromkeys(missing['G']))))
    rt = thermo.R * temperature / (thermo.HARTREE * thermo.NA)  # hartree
    lg_k = -delta['G'] / (rt * math.log(10))
    k = 10 ** lg_k if abs(lg_k) < 300 else None
    entropy = (delta['H'] - delta['G']) / temperature if delta['H'] is not None else None
    delta_n = sum(nu for nu, name in equation.terms if name not in liquid)
    unit = '' if abs(delta_n) < 1e-9 else (('(моль/л)' if molar else 'атм') + (
        f'^{_number(delta_n)}' if abs(delta_n - 1) > 1e-9 else ''))
    return Result(temperature, standard, delta, entropy, lg_k, k, delta_n, unit, tuple(rows),
                  tuple(named[n].label for n in liquid), tuple(_warnings(terms, molar, liquid)))


def _warnings(terms, molar, liquid):
    every = list(dict.fromkeys(s for _, s in terms))
    out = list(dict.fromkeys(reaction.suitability(every, 'profile')))  # levels, imaginary modes, the facts of quality.py
    if any(not s.level and not s.typed for _, s in terms):
        out.append(tr('Уровень теории не прочитан у части результатов — проверьте, что он один.'))
    if any(s.charge is None for _, s in terms):
        out.append(tr('Заряд не прочитан у части результатов — баланс заряда не проверен.'))
    if any(not s.counts for _, s in terms):
        out.append(tr('Состав не известен у части веществ — баланс атомов не проверен.'))
    for s in every:
        if s.is_ts:
            out.append(tr('{}: переходное состояние (мнимая частота) — для равновесия нужны минимумы.').format(s.label))
    ions = [s for _, s in terms if s.charge and len(s.counts) == 1 and sum(n for _, n in s.counts) == 1]
    if molar and ions:
        out.append(tr('Голый ион в континууме ({}) — ошибка сольватации в десятки ккал/моль; надёжнее обмен '
                      'лигандов: M(H2O)n + L ⇌ ML + n H2O.').format(', '.join(s.label for s in ions)))
    if liquid:
        out.append(tr('Как растворитель (чистая жидкость, в K не входит): {}.').format(', '.join(liquid)))
    return out


def table(equation, species, temperatures=TEMPERATURES, **kw):
    return [evaluate(equation, species, t, **kw) for t in temperatures]


def _kcal(x):
    return '—' if x is None else f'{x * KCAL:+.2f}'


def corrected(result, reference):
    """lg K with the error of a reference reaction taken away (0.352.0): reference = (lg K calculated, lg K measured) of
    a similar reaction by the same method — its error is assumed the same here."""
    return result.lg_k - (reference[0] - reference[1])


def report(result, equation, measured=None, reference=None):
    """The text of the result (measured — lg K of experiment to compare; reference — (calculated, measured) lg K of a
    reference reaction, corrected())."""
    d = result.delta
    state = (tr('стандартное состояние 1 моль/л (газ 1 атм → 1 М: +{:.2f} ккал/моль на частицу)').format(
        reaction.molar_shift(result.temperature, ATM) * KCAL) if result.standard == '1M'
        else tr('идеальный газ, 1 атм'))
    lines = [equation.text, tr('T = {:.2f} K; {}.').format(result.temperature, state), '',
             tr('ΔE   = {} ккал/моль').format(_kcal(d['E'])),
             tr('ΔE₀  = {} ккал/моль (с ZPE)').format(_kcal(d['E0'])),
             tr('ΔH°  = {} ккал/моль').format(_kcal(d['H'])),
             tr('−TΔS° = {} ккал/моль').format(
                 _kcal(None if result.entropy is None else -result.temperature * result.entropy)),
             tr('ΔG°  = {} ккал/моль = {:+.2f} кДж/моль').format(_kcal(d['G']), d['G'] * KJ), '',
             tr('lg K = {:.2f}').format(result.lg_k) + (tr(';  K = {:.3g} {}').format(result.k, result.unit)
                                                         if result.k is not None else '')]
    best = result.lg_k
    if reference is not None:
        best = corrected(result, reference)
        lines.append(tr('С поправкой по опорной реакции (расчёт {:.2f}, опыт {:.2f}): lg K = {:.2f}.').format(
            reference[0], reference[1], best))
    if measured is not None:
        diff = best - measured
        lines.append(tr('Опыт: lg K = {:.2f}; расчёт − опыт = {:+.2f} (ΔΔG° = {:+.2f} ккал/моль).').format(
            measured, diff, -diff * math.log(10) * thermo.R * result.temperature / 4184.0))
    lines += ['', tr('Вещество          ν      E, Eh            G°, Eh (с поправкой состояния)')]
    for nu, label, formula, energy, g, _shift in result.rows:
        lines.append(f'{label[:16]:16s} {_number(nu):>4s}  {energy:16.8f}  ' + ('—' if g is None else f'{g:16.8f}'))
    if result.warnings:
        lines += ['', tr('Предупреждения:')] + ['• ' + w for w in result.warnings]
    lines += ['', tr('1 ккал/моль в ΔG° — это 0,73 единицы lg K при 298 K: абсолютный lg K надёжен до 1–2 единиц, '
                     'сравнение похожих реакций — заметно точнее.')]
    return '\n'.join(lines)


def csv_text(results):
    lines = ['T_K,dE_kcal,dE0_kcal,dH_kcal,minus_TdS_kcal,dG_kcal,lgK']
    for r in results:
        d = r.delta
        cells = [f'{r.temperature:.2f}'] + [('' if d[q] is None else f'{d[q] * KCAL:.4f}') for q in ('E', 'E0', 'H')]
        cells += ['' if r.entropy is None else f'{-r.temperature * r.entropy * KCAL:.4f}', f'{d["G"] * KCAL:.4f}',
                  f'{r.lg_k:.4f}']
        lines.append(','.join(cells))
    return '\n'.join(lines) + '\n'
