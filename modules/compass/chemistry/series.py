"""The table of a series of compounds (as DataWarrior): the molecules of a project as rows — their formula, mass, charge,
the data items of their SDF file, the energies of their current results, the descriptors of RDKit, a substructure
found, the similarity to one of them — sorted, filtered by conditions, as CSV.

§1 THEORY
    The descriptors — descriptors.py (Crippen logP, TPSA of Ertl, donors and acceptors of Lipinski, rotatable bonds);
    the substructure — a SMARTS pattern (Daylight; a SMILES is a SMARTS) matched by RDKit; the similarity — the Tanimoto
    coefficient T = c / (a + b − c) of the Morgan fingerprints of radius 2 (ECFP4, 2048 bits; Rogers, Hahn, J. Chem.
    Inf. Model. 50, 742 (2010)): 1 — the same fingerprint, above about 0.4 — a close analogue. ΔE — the energy above
    the lowest of the molecules of the same formula (isomers, conformers), kcal/mol.
§2 ALGORITHM
    rows(project): every molecule of the project but the auxiliary ones of a binding queue (projects.is_auxiliary);
    its structure as stored, its current attempt (energy, G, H). Columns: fixed (COLUMNS), then the data items of the
    rows (in the order met), then those computed (descriptors, «Подструктура», «Сходство»). filter(rows, text):
    conditions «столбец оператор значение» (< <= > >= = !=; ~ — contains) joined by «и» / «and» / «;»; a column by its
    title or a short name (ALIASES), case not minded; a row without the value does not pass; numbers with a comma too.
§4 SPECIFICATION
    Row(ident, name, molecule, charge, values {column: value}); rows(project) -> [Row]; columns(rows) -> [title];
    add_descriptors(rows, found), add_search(rows, found) — the results of descriptors.search; add_surface(rows,
    step=None) — SASA; carry(old, new) — the computed values kept by a refresh; select(rows, text) -> [Row] (ValueError: a condition not understood); csv_text(rows, columns) -> text; number(value) -> float | None.
§7 TESTS tests/compass/test_series.py.
"""

import math
import re
from dataclasses import dataclass, field

from azimuth.i18n import tr

HARTREE_KCAL = 627.5095
NAME, FORMULA, MASS, ATOMS, CHARGE = 'Название', 'Формула', 'M, г/моль', 'Атомов', 'Заряд'
ENERGY, GIBBS, DELTA, METHOD = 'E, Eh', 'G, Eh', 'ΔE, ккал/моль', 'Метод'
LOGP, TPSA, DONORS, ACCEPTORS, ROTATABLE, LIPINSKI = 'logP', 'TPSA, Å²', 'Доноры H', 'Акцепторы H', 'Вращ. связи', \
    'Нарушений Липинского'
MATCHES, SIMILARITY, SMILES, SASA = 'Подструктура', 'Сходство', 'SMILES', 'SASA, Å²'
COLUMNS = (NAME, FORMULA, MASS, ATOMS, CHARGE, ENERGY, GIBBS, DELTA, METHOD)
COMPUTED = (LOGP, TPSA, DONORS, ACCEPTORS, ROTATABLE, LIPINSKI, SASA, MATCHES, SIMILARITY, SMILES)
ALIASES = {'name': NAME, 'название': NAME, 'formula': FORMULA, 'формула': FORMULA, 'm': MASS, 'mw': MASS,
           'масса': MASS, 'атомов': ATOMS, 'atoms': ATOMS, 'charge': CHARGE, 'заряд': CHARGE, 'e': ENERGY,
           'energy': ENERGY, 'энергия': ENERGY, 'g': GIBBS, 'de': DELTA, 'δe': DELTA, 'dE': DELTA, 'method': METHOD,
           'метод': METHOD, 'logp': LOGP, 'tpsa': TPSA, 'sasa': SASA, 'hbd': DONORS, 'доноры': DONORS, 'hba': ACCEPTORS,
           'акцепторы': ACCEPTORS, 'rotb': ROTATABLE, 'вращ': ROTATABLE, 'lipinski': LIPINSKI, 'липинский': LIPINSKI,
           'substructure': MATCHES, 'подструктура': MATCHES, 'similarity': SIMILARITY, 'сходство': SIMILARITY,
           'tanimoto': SIMILARITY, 'smiles': SMILES}


@dataclass
class Row:
    ident: str
    name: str
    molecule: object
    charge: int = 0
    values: dict = field(default_factory=dict)


def number(value):
    """A value as a number, or None (text that is not one, an empty cell)."""
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return None if math.isnan(value) else float(value)
    try:
        return float(str(value).strip().replace(',', '.').replace('−', '-'))
    except ValueError:
        return None


def _method(calc):
    method = getattr(calc, 'method', '') or ''
    basis = getattr(calc, 'basis', '') or ''
    return f'{method}/{basis}' if method and basis and basis.lower() not in method.lower() else method


def rows(project):
    from azimuth.projects import is_auxiliary
    from modules.compass.chemistry.structure_tools import masses

    out = []
    for entry in project.molecules:
        if is_auxiliary(entry):
            continue
        molecule, calc = project.read_structure(entry['structure'])
        values = {NAME: entry['name'], FORMULA: molecule.formula, MASS: round(masses(molecule)['average'], 3),
                  ATOMS: len(molecule.atoms), CHARGE: calc.charge}
        attempt = project.current(entry)
        if attempt is not None and attempt.get('state') == 'done':
            if attempt.get('energy') is not None:
                values[ENERGY] = float(attempt['energy'])
            if attempt.get('gibbs') is not None:
                values[GIBBS] = float(attempt['gibbs'])
            try:
                values[METHOD] = _method(project.read_structure(attempt['input'])[1])
            except (KeyError, ValueError):
                pass
        for key, value in (entry.get('props') or {}).items():
            if key not in values and key != 'role' and str(value).strip():
                values[str(key)] = value
        out.append(Row(entry['id'], entry['name'], molecule, calc.charge, values))
    lowest = {}
    for row in out:
        e = row.values.get(ENERGY)
        if e is not None:
            lowest[row.values[FORMULA]] = min(lowest.get(row.values[FORMULA], e), e)
    for row in out:
        e = row.values.get(ENERGY)
        if e is not None:
            row.values[DELTA] = round((e - lowest[row.values[FORMULA]]) * HARTREE_KCAL, 2)
    return out


def columns(rows_):
    """The fixed columns that have a value, the data items, the computed ones that have one."""
    seen = []
    for row in rows_:
        for key in row.values:
            if key not in seen:
                seen.append(key)
    fixed = [c for c in COLUMNS if c in seen or c in (NAME, FORMULA, MASS)]
    items = [c for c in seen if c not in COLUMNS and c not in COMPUTED]
    return fixed + items + [c for c in COMPUTED if c in seen]


def add_descriptors(rows_, found):
    """found — descriptors.run of the molecules of the rows: Descriptors or the text why not."""
    from modules.compass.chemistry.descriptors import lipinski

    for row, d in zip(rows_, found):
        if isinstance(d, str):
            continue
        row.values.update({LOGP: round(d.logp, 2), TPSA: round(d.tpsa, 1), DONORS: d.donors,
                           ACCEPTORS: d.acceptors, ROTATABLE: d.rotatable, LIPINSKI: len(lipinski(d))})


def add_surface(rows_, step=None):
    """SASA (molecular_size.py, the probe of water) of the structure of every row; step(done, total) -> False stops
    (InterruptedError, nothing written). -> the elements without a radius of their own."""
    from modules.compass.chemistry import molecular_size

    found, unknown = [], []
    for k, row in enumerate(rows_):
        if step is not None and not step(k, len(rows_)):
            raise InterruptedError('cancelled')
        if any(a.symbol != 'X' for a in row.molecule.atoms):
            found.append((row, round(molecular_size.area(row.molecule, molecular_size.WATER), 1)))
            unknown += [s for s in molecular_size.missing(row.molecule) if s not in unknown]
    for row, value in found:
        row.values[SASA] = value
    return unknown


def carry(old, new):
    """The computed values of the rows before (old) for the same molecules read again; SASA — only of the same
    geometry: an optimization adopted since then changed it."""
    before = {r.ident: r for r in old}
    for row in new:
        known = before.get(row.ident)
        if known is None:
            continue
        same = known.molecule.atoms == row.molecule.atoms
        row.values.update({k: v for k, v in known.values.items() if k in COMPUTED and (k != SASA or same)})


def add_search(rows_, found):
    """found — descriptors.search: per row {'matches': [[atoms]] | None, 'similarity': T | None, 'smiles': …}."""
    for row, item in zip(rows_, found):
        for key in (MATCHES, SIMILARITY):
            row.values.pop(key, None)
        if not isinstance(item, dict):
            continue
        if item.get('matches') is not None:
            row.values[MATCHES] = len(item['matches'])
        if item.get('similarity') is not None:
            row.values[SIMILARITY] = round(float(item['similarity']), 3)
        if item.get('smiles'):
            row.values[SMILES] = item['smiles']


_CONDITION = re.compile(r'^\s*(?P<column>.+?)\s*(?P<op><=|>=|!=|<>|≤|≥|≠|=|<|>|~)\s*(?P<value>.+?)\s*$')


def _column(name, known):
    lowered = {c.lower(): c for c in known}
    key = name.strip().lower()
    if key in lowered:
        return lowered[key]
    if key in ALIASES and ALIASES[key] in known:
        return ALIASES[key]
    if name.strip() in ALIASES and ALIASES[name.strip()] in known:
        return ALIASES[name.strip()]
    starts = [c for c in known if c.lower().startswith(key)]
    if len(starts) == 1:
        return starts[0]
    raise ValueError(tr('нет столбца «{}»').format(name.strip()))


def select(rows_, text):
    """The rows that pass every condition of text («logP < 3 и M < 500; TPSA ≤ 140»)."""
    text = (text or '').strip()
    if not text:
        return list(rows_)
    known = columns(rows_)
    tests = []
    for part in re.split(r'\s+(?:и|and)\s+|;|&&', text, flags=re.I):
        if not part.strip():
            continue
        found = _CONDITION.match(part)
        if not found:
            raise ValueError(tr('не понятно условие «{}»').format(part.strip()))
        column = _column(found['column'], known)
        op = {'≤': '<=', '≥': '>=', '≠': '!=', '<>': '!='}.get(found['op'], found['op'])
        tests.append((column, op, found['value'].strip().strip('«»"\'')))

    def passes(row, column, op, wanted):
        have = row.values.get(column)
        if have is None or str(have).strip() == '':
            return False
        if op == '~':
            return wanted.lower() in str(have).lower()
        a, b = number(have), number(wanted)
        if a is None or b is None:
            if op in ('=', '!='):
                return (str(have).strip().lower() == wanted.lower()) == (op == '=')
            return False
        return {'<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b, '=': abs(a - b) <= 1e-9 * max(1.0, abs(b)),
                '!=': abs(a - b) > 1e-9 * max(1.0, abs(b))}[op]

    return [row for row in rows_ if all(passes(row, *t) for t in tests)]


def csv_text(rows_, columns_):
    import csv
    import io

    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(columns_)
    for row in rows_:
        writer.writerow(['' if row.values.get(c) is None else row.values.get(c) for c in columns_])
    return out.getvalue()
