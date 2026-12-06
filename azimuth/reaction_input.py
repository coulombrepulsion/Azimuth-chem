"""«Проект → Реакция из уравнения…» (0.351.0): an equation typed as text becomes the molecules of the project with
their roles and coefficients — those it lacks are built (a molecule of the library, a SMILES, a name of PubChem),
the others found among the molecules of the project; then one protocol for all in the batch queue and
«Константа равновесия…» (modules/spectrum/analysis/reaction_constant.py) when their results are in.

§1 PURPOSE
    The owner, 2026-12-06: «Пишешь реакцию — программа делает соответствующее количество входных файлов для этих
    молекул и делает расчет, а по итогу расчета выдает lgK и deltaG». This is the first half: the molecules. Nothing
    here imports Qt.
§2 RULES
    1. The coefficients of the equation become whole numbers (project_reaction keeps 1…MAX_COEFF): ½ O2 is 1 O2 with
       every coefficient doubled — then K is the square of that of the equation written (said in the note).
    2. A species is the molecule of the project of its name (exactly, then without spaces and case, then by the
       formula of its structure when that is one molecule); else its source: the text of the equation, or what the
       user writes for it — tried as a molecule of «Библиотека молекул», a SMILES, a name of PubChem (with the
       network). A text that looks like a formula (NO2, CO, H3O+) goes to PubChem before SMILES: «CO» as a SMILES is
       methanol. The kind found is shown, so it can be corrected.
    3. The charge: the sum of the charges in [brackets] of a SMILES; else the charge written after the name in the
       equation (Sr2+, CH3COO-, H3O+); else advice.guess_state. The multiplicity: guess_state for neutral molecules
       built otherwise, the parity of the electrons with the charge found; O2 a triplet.
    4. One name on both sides is an error (a catalyst or a spectator does not enter K).
§3 INTERFACE
    Row(name, coefficient, role, ident, source, kind, note); rows(equation, project) -> ([Row], note);
    structure(text, name='', lookup=None) -> (Molecule, kind, charge, multiplicity); charge_of_name(name) -> int | None;
    assign(path, roles: {ident: (role, coeff)}) -> changed — the others lose their role.
§7 TESTS tests/projects/test_reaction_input.py.
"""

import math
import re
from dataclasses import dataclass, replace
from fractions import Fraction

from azimuth import projects
from azimuth import project_reaction as pr
from azimuth.i18n import tr

FORMULA = re.compile(r'^(?:[A-Z][a-z]?\d*)+(?:\d*[+-])?$')
CHARGE = re.compile(r'(?<=[A-Za-z\])])(\d*)([+-])$')
KINDS = {'project': 'в проекте', 'library': 'библиотека', 'smiles': 'SMILES', 'pubchem': 'PubChem', '': 'не найдено'}


@dataclass
class Row:
    name: str
    coefficient: int
    role: str  # 'reactant' | 'product'
    ident: str | None = None  # the molecule of the project
    source: str = ''  # what builds it when ident is None
    kind: str = ''  # KINDS
    note: str = ''


def _key(name):
    return ''.join(str(name).split()).lower()


def whole(equation):
    """(factor, [(ν as int, name, role)]) — every coefficient times factor (§2.1)."""
    terms = [(Fraction(str(t.coefficient)).limit_denominator(100), t.name, role)
             for role, side in (('reactant', equation.left), ('product', equation.right)) for t in side]
    factor = 1
    for nu, _, _ in terms:
        factor = factor * nu.denominator // math.gcd(factor, nu.denominator)
    out = [(int(nu * factor), name, role) for nu, name, role in terms]
    big = [name for nu, name, _ in out if nu > pr.MAX_COEFF]
    if big:
        raise ValueError(tr('Коэффициент больше {}: {}.').format(pr.MAX_COEFF, ', '.join(big)))
    return factor, out


def _formula_of(project, entry):
    try:
        molecule, _ = project.read_structure(entry['structure'])
    except (KeyError, ValueError):
        return ''
    return molecule.formula if molecule.atoms else ''


def rows(equation, project):
    """([Row], note) of the equation against the molecules of the project (§2.1–2.2, 2.4)."""
    factor, terms = whole(equation)
    seen = {}
    for nu, name, role in terms:
        if _key(name) in seen and seen[_key(name)] != role:
            raise ValueError(tr('«{}» — на обеих сторонах уравнения: катализатор или зритель в K не входит, '
                                'уберите его.').format(name))
        seen[_key(name)] = role
    merged = {}
    for nu, name, role in terms:
        if _key(name) in merged:
            merged[_key(name)].coefficient += nu
        else:
            merged[_key(name)] = Row(name, nu, role, source=name)
    molecules = [e for e in projects.queueable(project)]
    for row in merged.values():
        found = ([e for e in molecules if e['name'] == row.name] or
                 [e for e in molecules if _key(e['name']) == _key(row.name)])
        if not found and FORMULA.match(row.name.replace(' ', '')):
            plain = CHARGE.sub('', row.name.replace(' ', ''))
            found = [e for e in molecules if _formula_of(project, e) == plain]
        if len(found) == 1:
            row.ident, row.kind = found[0]['id'], 'project'
            row.note = tr('молекула проекта «{}»').format(found[0]['name'])
        elif len(found) > 1:
            row.note = tr('в проекте несколько молекул «{}» — будет добавлена новая').format(row.name)
    for row in merged.values():
        if row.coefficient > pr.MAX_COEFF:
            raise ValueError(tr('Коэффициент больше {}: {}.').format(pr.MAX_COEFF, row.name))
    note = ''
    if factor != 1:
        note = tr('Коэффициенты умножены на {}, чтобы стать целыми: K этой записи — K исходного уравнения в '
                  'степени {}.').format(factor, factor)
    return list(merged.values()), note


def charge_of_name(name):
    """The charge written after a name: Sr2+ → 2, CH3COO- → −1, H3O+ → 1; None without one."""
    found = CHARGE.search(str(name).strip())
    if not found:
        return None
    size = int(found.group(1)) if found.group(1) else 1
    return size if found.group(2) == '+' else -size


def _smiles_charge(text):
    """The sum of the charges of the atoms in [brackets]: [O-], [NH4+], [Fe+3], [Fe+++]."""
    total = 0
    for inside in re.findall(r'\[([^\]]+)\]', text):
        found = re.search(r'([+-])(\d+)$', inside)
        if found:
            total += int(found.group(2)) * (1 if found.group(1) == '+' else -1)
            continue
        found = re.search(r'(\++|-+)$', inside)
        if found:
            total += len(found.group(1)) * (1 if found.group(1)[0] == '+' else -1)
    return total


def _library(text):
    """A molecule of «Библиотека молекул» by its name (headless_structure) or by its formula (H2O → «Вода · H₂O»)."""
    from azimuth.headless_structure import _library_key
    from modules.compass.chemistry import library

    try:
        return library.molecule(_library_key(text))
    except ValueError:
        if not FORMULA.match(text.replace(' ', '')):
            raise
    low = text.replace(' ', '').translate(str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉'))
    found = list(dict.fromkeys(k for k in library.keys() if len(k.split(' · ')) > 1 and k.split(' · ')[1] == low))
    if not found:
        raise ValueError(tr('в библиотеке нет {}').format(text))
    return library.molecule(found[0])


def _smiles(text):
    from modules.compass.chemistry import formats

    made = formats.from_smiles(text)
    return made[0] if isinstance(made, tuple) else made


def _pubchem(text, lookup):
    from modules.compass.chemistry import formats, pubchem

    try:
        found = (lookup or pubchem.by_name)(text)
    except OSError as exc:
        raise ValueError(tr('PubChem недоступен: {}').format(exc)) from None
    if found is None:
        raise ValueError(tr('PubChem не знает «{}»').format(text))
    kind, body = found
    made = formats.read_sdf_records(body)[0] if kind == 'sdf' else formats.from_smiles(body)
    return made[0] if isinstance(made, tuple) else made


def structure(text, name='', lookup=None):
    """(Molecule titled name, kind, charge, multiplicity) of the source text (§2.2–2.3); ValueError when none of the
    ways builds it. lookup: the search of PubChem by name (pubchem.by_name; a stand-in in the tests)."""
    from modules.sextant.advice import guess_state

    text = str(text or '').strip()
    if not text:
        raise ValueError(tr('Пустой источник структуры.'))
    plain = CHARGE.sub('', text.replace(' ', '')) if FORMULA.match(text.replace(' ', '')) else text
    looks_formula = FORMULA.match(text.replace(' ', '')) is not None
    tries = [('library', lambda: _library(text))]
    if looks_formula:
        tries += [('pubchem', lambda: _pubchem(plain, lookup)), ('smiles', lambda: _smiles(text))]
    else:
        tries += [('smiles', lambda: _smiles(text)), ('pubchem', lambda: _pubchem(text, lookup))]
    reasons = []
    for kind, make in tries:
        try:
            molecule = make()
        except (ValueError, KeyError, IndexError) as exc:
            reasons.append(str(exc))
            continue
        if not molecule.atoms:
            continue
        written = charge_of_name(name or text)
        if kind == 'smiles' and '[' in text:
            charge = _smiles_charge(text)
        elif written is not None:
            charge = written
        else:
            charge = guess_state(molecule)[0]
        guessed = guess_state(molecule)
        if guessed[0] == charge:
            multiplicity = guessed[1]
        else:
            multiplicity = 1 if molecule.electrons(charge) % 2 == 0 else 2
        return replace(molecule, title=name or text), kind, charge, multiplicity
    raise ValueError(tr('Не удалось построить «{}»: не молекула библиотеки, не SMILES и не название PubChem.').format(
        text))


def assign(path, roles):
    """Roles {ident: (role, coeff)} of the reaction; every other molecule of the project loses its role."""
    project = projects.Project.view(path)
    others = [e['id'] for e in project.molecules if e['id'] not in roles and e.get('reaction')]
    changed = pr.set_role(path, others, None) if others else 0
    for ident, (role, coeff) in roles.items():
        changed += pr.set_role(path, [ident], role, coeff)
    return changed
