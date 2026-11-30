"""The dipole moment and the static polarizability by the finite-field method: a queue of single points of ORCA in a
homogeneous electric field.

§1 THEORY
    The energy of a molecule in a weak homogeneous field F (atomic units) along an axis i:
    E(F) = E(0) − μᵢF − ½αᵢᵢF² − …  Central differences give
        μᵢ ≈ −[E(+F) − E(−F)] / 2F,        αᵢᵢ ≈ −[E(+F) + E(−F) − 2E(0)] / F²,
    the mean polarizability ᾱ = (αxx + αyy + αzz)/3. Their error has two sources: a large step brings in the
    hyperpolarizabilities (the next terms, ∝ F²), a small one divides the noise of the SCF by F² — so a series of steps
    is compared with the analytic tensor (coupled-perturbed SCF, ORCA %elprop Polar 1) of the same method and basis.
    ORCA adds the field with the sign that makes μᵢ of the formula above equal to its printed dipole moment (water
    B3LYP/def2-SVPD: −[E(+0.002) − E(−0.002)]/0.004 = −0.74245, printed −0.74256 a.u.).
§2 ALGORITHM
    plan(molecule, calc, steps): the item at F = 0 with the analytic polarizability, then for every step F and axis x,
    y, z the items at +F and −F (the field written into the input by block(field): «%scf EField fx, fy, fz end»).
    The SCF of every item is VeryTight (the differences of energies are small). table(energies, analytic) -> the rows
    per step; best(rows, analytic) -> the step whose ᾱ is nearest the analytic one.
§3 APPLICATIONS
    The task TASK of Sextant (ORCA): BatchTool.start_field → a queue of purpose 'field' (batch_item_input adds the
    field), at its end the table «finite_field_steps.csv» and a message with the best step.
§4 SPECIFICATION
    TASK; STEPS (a.u.); AXES; block(field) -> str; plan(molecule, calc, steps=STEPS) -> [BatchItem];
    energies(queue) -> {(step, axis, sign) | 0: E}; analytic(queue) -> (tensor, mean, dipole) | None;
    rows(found, steps) -> [dict(step, mu (x,y,z) | None, alpha (xx,yy,zz) | None, mean | None)];
    table(queue) -> (header, rows of text); best(rows, mean) -> dict | None; note() -> str.
    ValueError: a step outside (0, MAX_STEP], fewer than one step.
§6 NOTES
    ORCA only (EField). The steps 0.0005–0.02 a.u. are those of practicum 5 of the course; 0.02 a.u. ≈ 1 V/Å is already
    strong — its α shows the hyperpolarizability.
§7 TEST CASES
    tests/sextant/test_finite_field.py — water B3LYP/def2-SVPD, ORCA 6.0.1 (tests/data/orca_finite_field): αxx, αzz
    from ±0.002 a.u. against the analytic tensor 9.2306, 9.5439 a.u.; μz against the printed dipole.
"""

from __future__ import annotations

from math import isfinite

from azimuth.i18n import tr

TASK = 'Конечное поле: диполь и поляризуемость'
STEPS = (0.0005, 0.001, 0.002, 0.005, 0.02)  # a.u.
MAX_STEP = 0.05  # a.u.: beyond it the series of the energy is no longer a small correction
AXES = ('x', 'y', 'z')
BOHR3_A3 = 0.529177210903 ** 3  # α: bohr³ (a.u.) → Å³
AU_DEBYE = 2.541746473


def block(field):
    """The ORCA block of the homogeneous field (fx, fy, fz), a.u."""
    fx, fy, fz = (float(v) for v in field)
    if not all(isfinite(v) and abs(v) <= MAX_STEP for v in (fx, fy, fz)):
        raise ValueError(tr('Поле должно быть конечным и не больше {} а. е.').format(MAX_STEP))
    return f'%scf\n  EField {fx:.6f}, {fy:.6f}, {fz:.6f}\nend'


def _check_steps(steps):
    steps = tuple(float(s) for s in steps)
    if not steps or not all(isfinite(s) and 0 < s <= MAX_STEP for s in steps):
        raise ValueError(tr('Шаги поля — от 0 до {} а. е., хотя бы один.').format(MAX_STEP))
    return steps


def plan(molecule, calc, steps=STEPS):
    """The items of the queue: F = 0 (with the analytic polarizability), then ±F along x, y, z for every step."""
    from modules.sextant.batch import BatchItem

    steps = _check_steps(steps)
    title = molecule.title or molecule.formula
    common = {'task': 'Энергия'}
    items = [BatchItem(tr('{} · F = 0 (и поляризуемость аналитически)').format(title), molecule, calc.charge,
                       calc.multiplicity, props={**common, 'role': 'zero', 'polar': True})]
    for step in steps:
        for k, axis in enumerate(AXES):
            for sign in (1, -1):
                field = [0.0, 0.0, 0.0]
                field[k] = sign * step
                items.append(BatchItem(f'{title} · F{axis} = {sign * step:+g}', molecule, calc.charge, calc.multiplicity,
                                       props={**common, 'role': 'field', 'field': field, 'step': step, 'axis': axis,
                                              'sign': sign}))
    return items


def energies(queue):
    found = {}
    for item in queue.items:
        if item.state != 'done' or item.energy is None:
            continue
        if item.props.get('role') == 'zero':
            found[0] = item.energy
        elif item.props.get('role') == 'field':
            found[(item.props['step'], item.props['axis'], item.props['sign'])] = item.energy
    return found


def rows(found, steps):
    """μ and the diagonal of α of every step from the energies (a.u.); None where an energy is missing."""
    out = []
    zero = found.get(0)
    for step in steps:
        mu, alpha = [], []
        for axis in AXES:
            plus, minus = found.get((step, axis, 1)), found.get((step, axis, -1))
            mu.append(None if plus is None or minus is None else -(plus - minus) / (2 * step))
            alpha.append(None if plus is None or minus is None or zero is None else
                         -(plus + minus - 2 * zero) / step ** 2)
        mean = sum(alpha) / 3 if None not in alpha else None
        out.append({'step': step, 'mu': tuple(mu), 'alpha': tuple(alpha), 'mean': mean})
    return out


def analytic(queue):
    """(the tensor, ᾱ, the dipole vector in a.u.) of the item at F = 0, or None."""
    from pathlib import Path

    from modules.spectrum.readers import orca

    item = next((i for i in queue.items if i.props.get('role') == 'zero' and i.state == 'done' and i.output), None)
    if item is None:
        return None
    try:
        text = Path(item.output).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    found = orca.read_polarizability(text)
    if found is None:
        return None
    import re

    printed = re.findall(r'Total Dipole Moment\s*:\s*(' + orca.NUMBER + r')\s+(' + orca.NUMBER + r')\s+(' + orca.NUMBER + ')',
                         text)
    dipole = tuple(float(v) for v in printed[-1]) if printed else None
    return found[0], found[2], dipole


def best(found_rows, mean):
    """The row whose ᾱ is nearest the analytic mean, or None."""
    usable = [r for r in found_rows if r['mean'] is not None]
    if mean is None or not usable:
        return None
    return min(usable, key=lambda r: abs(r['mean'] - mean))


def _steps_of(queue):
    return tuple(sorted({i.props['step'] for i in queue.items if i.props.get('role') == 'field'}))


def table(queue):
    """The table of the steps: F, μx, μy, μz, |μ| (D), αxx, αyy, αzz, ᾱ (a.u.), ᾱ − ᾱ(аналит.); the analytic row last."""
    found = rows(energies(queue), _steps_of(queue))
    exact = analytic(queue)

    def n(value, digits=4):
        return '' if value is None else f'{value:.{digits}f}'

    header = [tr('F, а. е.'), 'μx, а. е.', 'μy, а. е.', 'μz, а. е.', tr('|μ|, Д'), 'αxx, а. е.', 'αyy, а. е.',
              'αzz, а. е.', tr('ᾱ, а. е.'), tr('ᾱ − ᾱ(аналит.)')]
    out = []
    for r in found:
        size = None if None in r['mu'] else sum(v * v for v in r['mu']) ** 0.5 * AU_DEBYE
        diff = None if r['mean'] is None or exact is None else r['mean'] - exact[1]
        out.append([f'{r["step"]:g}', *(n(v, 5) for v in r['mu']), n(size, 3), *(n(v, 3) for v in r['alpha']),
                    n(r['mean'], 3), n(diff, 3)])
    if exact is not None:
        tensor, mean, dipole = exact
        size = None if dipole is None else sum(v * v for v in dipole) ** 0.5 * AU_DEBYE
        out.append([tr('аналитически'), *(n(v, 5) for v in (dipole or (None, None, None))), n(size, 3),
                    *(n(tensor[k][k], 3) for k in range(3)), n(mean, 3), ''])
    return header, out


def note():
    return tr('Энергии в однородном поле ±F по осям x, y, z для шагов {} а. е. и без поля — {} расчётов очередью '
              '(ORCA, VeryTightSCF); μ и α — центральными разностями, рядом — аналитический тензор поляризуемости '
              'того же метода и базиса. Таблица — finite_field_steps.csv в папке очереди.').format(
        ', '.join(f'{s:g}' for s in STEPS), 1 + 6 * len(STEPS))
